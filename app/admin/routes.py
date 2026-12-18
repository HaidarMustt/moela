from decimal import Decimal

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app import services
from app.angka import baca_bulat
from app.decorators import role_required
from app.extensions import db
from app.models import Lot, LotStatus, LotType, Process, Role
from app.services import ServiceError
from . import bp
from .forms import BatalForm, VerifikasiForm


def cari_lot(code):
    return db.session.execute(db.select(Lot).filter_by(code=code)).scalar_one_or_none() or abort(404)


def ringkasan_biaya(lot):
    """Angka biaya untuk halaman Admin. Semua masih Decimal, dibulatkan di template."""
    if lot.status == LotStatus.CANCELLED:
        return None
    try:
        total = services.lot_cost(lot)
    except Exception:
        return None  # rantai belum lengkap, misalnya biaya proses sebelumnya belum diisi
    hasil = {"total": total, "per_kg": total / Decimal(lot.quantity_kg)}
    if lot.lot_type == LotType.PACKAGED and lot.package_count:
        hasil["per_kemasan"] = total / lot.package_count
        if lot.product and lot.product.price_idr:
            hasil["harga_jual"] = lot.product.price_idr
            hasil["margin"] = lot.product.price_idr - hasil["per_kemasan"]
    return hasil


@bp.route("/")
@role_required(Role.ADMIN)
def index():
    def hitung(*syarat):
        return db.session.execute(db.select(db.func.count(Lot.id)).where(*syarat)).scalar()

    angka = {
        "draft": hitung(Lot.status == LotStatus.DRAFT),
        "verified": hitung(Lot.status == LotStatus.VERIFIED),
        "kemasan": hitung(Lot.status == LotStatus.VERIFIED, Lot.lot_type == LotType.PACKAGED),
        "penanda": db.session.execute(
            db.select(db.func.count(PassportFlag.id)).where(PassportFlag.status == FlagStatus.REPORTED)).scalar(),
    }
    terbaru = db.session.execute(
        db.select(Lot).where(Lot.status == LotStatus.DRAFT).order_by(Lot.id).limit(5)
    ).scalars().all()
    return render_template("admin/index.html", angka=angka, terbaru=terbaru)


@bp.route("/verifikasi")
@role_required(Role.ADMIN)
def verifikasi():
    daftar = db.session.execute(
        db.select(Lot).where(Lot.status == LotStatus.DRAFT).order_by(Lot.id)
    ).scalars().all()
    peringatan = {}
    for lot in daftar:
        p = services.process_of(lot)
        if p and (w := services.rendemen_warning(p.process_type, p.input_kg, p.output_kg)):
            peringatan[lot.id] = w
    return render_template("admin/verifikasi.html", daftar=daftar, peringatan=peringatan)


@bp.route("/lot")
@role_required(Role.ADMIN)
def lots():
    jenis = request.args.get("jenis")
    status = request.args.get("status")
    q = db.select(Lot).order_by(Lot.id.desc())
    if jenis in LotType.__members__:
        q = q.where(Lot.lot_type == LotType[jenis])
    if status in LotStatus.__members__:
        q = q.where(Lot.status == LotStatus[status])
    daftar = [(lot, services.available_kg(lot), ringkasan_biaya(lot)) for lot in db.session.execute(q).scalars()]
    return render_template("admin/lots.html", daftar=daftar, jenis=jenis, status=status,
                           LotType=LotType, LotStatus=LotStatus)


@bp.route("/lot/<code>")
@role_required(Role.ADMIN)
def lot_detail(code):
    lot = cari_lot(code)
    dipakai = db.session.execute(
        db.select(Process).where(Process.source_lot_id == lot.id).order_by(Process.id)
    ).scalars().all()
    proses = services.process_of(lot)
    peringatan = services.rendemen_warning(proses.process_type, proses.input_kg, proses.output_kg) if proses else None
    return render_template("admin/lot_detail.html", lot=lot, rantai=services.trace(lot),
                           proses=proses, dipakai=dipakai, peringatan=peringatan,
                           tersedia=services.available_kg(lot), biaya=ringkasan_biaya(lot),
                           form=VerifikasiForm(), batal=BatalForm())


@bp.route("/lot/<code>/verifikasi", methods=["POST"])
@role_required(Role.ADMIN)
def verifikasi_lot(code):
    lot = cari_lot(code)
    form = VerifikasiForm()
    if not form.validate_on_submit():
        flash("Biaya proses harus angka 0 atau lebih.", "danger")
        return redirect(url_for("admin.lot_detail", code=code))

    harga = {}
    for r in lot.receipts:
        isian = request.form.get(f"harga-{r.id}", "").strip()
        if isian:
            try:
                nilai = baca_bulat(isian)
            except ValueError:
                nilai = None
            if nilai is None or nilai < 0:
                flash("Harga per kg harus angka bulat, contoh 12.000.", "danger")
                return redirect(url_for("admin.lot_detail", code=code))
            harga[r.id] = nilai
    try:
        services.verify_lot(lot, current_user, process_cost_idr=form.process_cost_idr.data, receipt_prices=harga)
    except ServiceError as e:
        flash(str(e), "danger")
    else:
        flash(f"Lot {lot.code} terverifikasi dan bisa dipakai tahap berikutnya.", "success")
    return redirect(url_for("admin.lot_detail", code=code))


@bp.route("/lot/<code>/batal", methods=["POST"])
@role_required(Role.ADMIN)
def batal_lot(code):
    lot = cari_lot(code)
    form = BatalForm()
    if form.validate_on_submit():
        try:
            services.cancel_lot(lot, current_user, form.reason.data)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Lot {lot.code} dibatalkan.", "success")
    else:
        flash("Tulis alasan pembatalan.", "danger")
    return redirect(url_for("admin.lot_detail", code=code))



# Data induk: kebun, produk, pengguna

from app import flavor  # noqa: E402
from app.models import Division, Farm, Product, User  # noqa: E402
from .forms import AktifForm, KebunForm, PenggunaForm, ProdukForm  # noqa: E402


# ---------- Kebun ----------

@bp.route("/kebun")
@role_required(Role.ADMIN)
def kebun():
    daftar = db.session.execute(db.select(Farm).order_by(Farm.region, Farm.name)).scalars().all()
    return render_template("admin/kebun.html", daftar=daftar)


@bp.route("/kebun/baru", methods=["GET", "POST"])
@bp.route("/kebun/<int:farm_id>", methods=["GET", "POST"])
@role_required(Role.ADMIN)
def kebun_form(farm_id=None):
    farm = db.session.get(Farm, farm_id) or abort(404) if farm_id else Farm()
    form = KebunForm(obj=farm)
    if form.validate_on_submit():
        form.populate_obj(farm)  # salin isi form ke objek
        db.session.add(farm)
        db.session.commit()
        flash(f"Kebun {farm.name} tersimpan.", "success")
        return redirect(url_for("admin.kebun"))
    return render_template("admin/form.html", form=form, judul="Ubah kebun" if farm_id else "Tambah kebun",
                           kembali=url_for("admin.kebun"),
                           catatan="Kita tidak menyimpan NIK atau nomor HP petani.")


# ---------- Produk ----------

@bp.route("/produk")
@role_required(Role.ADMIN)
def produk():
    daftar = db.session.execute(db.select(Product).order_by(Product.name)).scalars().all()
    return render_template("admin/produk.html", daftar=daftar, flavor=flavor)


@bp.route("/produk/baru", methods=["GET", "POST"])
@bp.route("/produk/<int:product_id>", methods=["GET", "POST"])
@role_required(Role.ADMIN)
def produk_form(product_id=None):
    product = db.session.get(Product, product_id) or abort(404) if product_id else Product()
    form = ProdukForm(obj=product)
    if request.method == "GET" and product.flavor_notes:
        for baris, n in zip(form.notes, product.flavor_notes):
            baris.slug.data, baris.pct.data = n["slug"], n["pct"]
    pilihan = [("", "Tidak dipakai")] + flavor.choices()
    for baris in form.notes:
        baris.slug.choices = pilihan

    if form.validate_on_submit():
        notes = [{"slug": b.slug.data, "pct": b.pct.data or 0} for b in form.notes if b.slug.data]
        for nama in ("name", "weight_g", "price_idr", "description_id", "description_en"):
            setattr(product, nama, getattr(form, nama).data)
        try:
            services.save_product(product, notes, current_user)
        except ServiceError as e:
            db.session.rollback()
            flash(str(e), "danger")
        else:
            flash(f"Produk {product.name} tersimpan.", "success")
            return redirect(url_for("admin.produk"))
    return render_template("admin/produk_form.html", form=form, judul="Ubah produk" if product_id else "Tambah produk")


# ---------- Pengguna ----------

@bp.route("/pengguna")
@role_required(Role.ADMIN)
def pengguna():
    daftar = db.session.execute(db.select(User).order_by(User.role, User.username)).scalars().all()
    return render_template("admin/pengguna.html", daftar=daftar, aktif_form=AktifForm())


@bp.route("/pengguna/baru", methods=["GET", "POST"])
@bp.route("/pengguna/<int:user_id>", methods=["GET", "POST"])
@role_required(Role.ADMIN)
def pengguna_form(user_id=None):
    target = db.session.get(User, user_id) or abort(404) if user_id else User()
    form = PenggunaForm(obj=target)
    if request.method == "GET" and user_id:
        form.role.data = target.role.value
        form.division.data = target.division.value if target.division else ""

    if form.validate_on_submit():
        target.username = form.username.data.strip()
        target.full_name = form.full_name.data.strip()
        target.role = Role[form.role.data]
        target.division = Division[form.division.data] if form.division.data else None
        try:
            services.save_user(target, current_user, password=form.password.data or None)
        except ServiceError as e:
            db.session.rollback()
            flash(str(e), "danger")
        else:
            flash(f"Akun {target.username} tersimpan.", "success")
            return redirect(url_for("admin.pengguna"))
    catatan = ("Kosongkan kata sandi kalau tidak ingin mengubahnya." if user_id
               else "Berikan kata sandi awal ke orangnya langsung, jangan lewat grup.")
    return render_template("admin/form.html", form=form, judul="Ubah pengguna" if user_id else "Tambah pengguna",
                           kembali=url_for("admin.pengguna"), catatan=catatan)


@bp.route("/pengguna/<int:user_id>/status", methods=["POST"])
@role_required(Role.ADMIN)
def pengguna_status(user_id):
    target = db.session.get(User, user_id) or abort(404)
    if AktifForm().validate_on_submit():
        try:
            services.set_user_active(target, current_user, not target.is_active)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Akun {target.username} sekarang {'aktif' if target.is_active else 'nonaktif'}.", "success")
    return redirect(url_for("admin.pengguna"))



# Coffee Passport

from app.models import FlagSource, FlagStatus, Passport, PassportFlag  # noqa: E402
from .forms import KeputusanForm, TerbitForm  # noqa: E402


@bp.route("/passport")
@role_required(Role.ADMIN)
def passport():
    lots_kemasan = db.session.execute(
        db.select(Lot).where(Lot.lot_type == LotType.PACKAGED, Lot.status == LotStatus.VERIFIED).order_by(Lot.id.desc())
    ).scalars().all()
    daftar = []
    for lot in lots_kemasan:
        p = db.session.execute(db.select(Passport).filter_by(lot_id=lot.id)).scalar_one_or_none()
        daftar.append((lot, p, services.published_version(p) if p else None))
    return render_template("admin/passport.html", daftar=daftar)


@bp.route("/passport/<code>", methods=["GET", "POST"])
@role_required(Role.ADMIN)
def passport_detail(code):
    lot = cari_lot(code)
    p = db.session.execute(db.select(Passport).filter_by(lot_id=lot.id)).scalar_one_or_none()
    form = TerbitForm()
    if form.validate_on_submit():
        try:
            versi = services.publish_passport(lot, current_user, form.change_note.data)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Passport {lot.code} versi {versi.version_no} terbit.", "success")
        return redirect(url_for("admin.passport_detail", code=code))

    pratinjau, galat = None, None
    try:
        pratinjau = services.build_snapshot(lot)
    except ServiceError as e:
        galat = str(e)
    return render_template("admin/passport_detail.html", lot=lot, p=p, form=form, pratinjau=pratinjau, galat=galat,
                           terbit=services.published_version(p) if p else None, keputusan=KeputusanForm())


@bp.route("/penanda")
@role_required(Role.ADMIN)
def penanda():
    # Saring berdasarkan asal laporan (Staf atau konsumen) dan status
    asal = request.args.get("asal")
    status = request.args.get("status")
    q = db.select(PassportFlag).order_by(PassportFlag.id.desc())
    if asal in FlagSource.__members__:
        q = q.where(PassportFlag.source == FlagSource[asal])
    if status in FlagStatus.__members__:
        q = q.where(PassportFlag.status == FlagStatus[status])
    daftar = db.session.execute(q).scalars().all()
    return render_template("admin/penanda.html", daftar=daftar, keputusan=KeputusanForm(), asal=asal, status=status)


@bp.route("/penanda/<int:flag_id>", methods=["POST"])
@role_required(Role.ADMIN)
def penanda_putuskan(flag_id):
    flag = db.session.get(PassportFlag, flag_id) or abort(404)
    form = KeputusanForm()
    if form.validate_on_submit():
        try:
            services.decide_flag(flag, current_user, FlagStatus[form.status.data], form.note.data)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash("Keputusan penanda tersimpan.", "success")
    else:
        flash("Tulis catatan keputusan.", "danger")
    return redirect(url_for("admin.penanda"))
