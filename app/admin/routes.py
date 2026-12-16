from decimal import Decimal

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app import services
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
    hitung = lambda *syarat: db.session.execute(db.select(db.func.count(Lot.id)).where(*syarat)).scalar()
    angka = {
        "draft": hitung(Lot.status == LotStatus.DRAFT),
        "verified": hitung(Lot.status == LotStatus.VERIFIED),
        "kemasan": hitung(Lot.status == LotStatus.VERIFIED, Lot.lot_type == LotType.PACKAGED),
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
    return render_template("admin/verifikasi.html", daftar=daftar)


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
    return render_template("admin/lot_detail.html", lot=lot, rantai=services.trace(lot),
                           proses=services.process_of(lot), dipakai=dipakai,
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
            if not isian.isdigit():
                flash("Harga per kg harus angka bulat tanpa titik.", "danger")
                return redirect(url_for("admin.lot_detail", code=code))
            harga[r.id] = int(isian)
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