from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app import services
from app.angka import tampil_kg
from app.decorators import division_required, role_required
from app.extensions import db
from app.models import Division, Farm, Lot, LotStatus, LotType, Process, ProcessType, Product, Role
from app.services import ServiceError
from . import bp
from .forms import METODE, BatalForm, CatatProsesForm, TerimaCeriForm

# Divisi -> jenis proses yang dicatatnya
PROSES_DIVISI = {
    Division.PASCAPANEN: ProcessType.PASCAPANEN,
    Division.ROASTING: ProcessType.ROASTING,
    Division.PENGEMASAN: ProcessType.PENGEMASAN,
}


def lot_siap_diproses(process_type):
    """Lot VERIFIED dengan jenis yang cocok dan stok masih ada."""
    jenis = services.PROCESS_FLOW[process_type][0]
    lots = db.session.execute(
        db.select(Lot).where(Lot.lot_type == jenis, Lot.status == LotStatus.VERIFIED).order_by(Lot.code)
    ).scalars().all()
    stok = services.available_kg_many(lots)  # satu query untuk semua lot, bukan satu per lot
    return [(lot, stok[lot.id]) for lot in lots if stok[lot.id] > 0]


@bp.route("/")
@role_required(Role.STAF)
def index():
    proses = PROSES_DIVISI.get(current_user.division)
    siap = lot_siap_diproses(proses) if proses else []
    draft_saya = db.session.execute(
        db.select(Lot).where(Lot.created_by == current_user.id, Lot.status == LotStatus.DRAFT).order_by(Lot.id.desc())
    ).scalars().all()
    return render_template("staf/index.html", siap=siap, total_siap=sum(kg for _, kg in siap),
                           draft_saya=draft_saya, proses=proses)


@bp.route("/terima-ceri", methods=["GET", "POST"])
@division_required(Division.PERKEBUNAN)
def terima_ceri():
    form = TerimaCeriForm()
    kebun = db.session.execute(db.select(Farm).order_by(Farm.name)).scalars().all()
    pilihan = [(0, "Pilih kebun")] + [(f.id, f"{f.name} · {f.group_name or f.farmer_name}") for f in kebun]
    for baris in form.setoran:
        baris.farm_id.choices = pilihan

    if form.validate_on_submit():
        # Baris yang kebun dan beratnya kosong dilewati saja
        receipts = []
        for baris in form.setoran:
            if not baris.farm_id.data and not baris.quantity_kg.data:
                continue
            if not baris.farm_id.data or not baris.quantity_kg.data:
                flash("Tiap baris setoran harus punya kebun dan berat.", "danger")
                return render_template("staf/terima_ceri.html", form=form, pilihan=pilihan)
            receipts.append({"farm_id": baris.farm_id.data, "receive_date": form.harvest_date.data,
                             "quantity_kg": baris.quantity_kg.data, "varieties": baris.varieties.data})
        try:
            lot = services.create_cherry_lot(receipts, form.harvest_date.data, current_user)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Lot {lot.code} ({tampil_kg(lot.quantity_kg)}) tersimpan sebagai DRAFT. Tunggu verifikasi Admin.", "success")
            return redirect(url_for("staf.lot_detail", code=lot.code))
    return render_template("staf/terima_ceri.html", form=form, pilihan=pilihan)


@bp.route("/catat-proses", methods=["GET", "POST"])
@division_required(Division.PASCAPANEN, Division.ROASTING, Division.PENGEMASAN)
def catat_proses():
    proses = PROSES_DIVISI[current_user.division]
    form = CatatProsesForm()
    siap = lot_siap_diproses(proses)
    form.source_lot_id.choices = [(lot.id, f"{lot.code} · tersedia {tampil_kg(kg)}") for lot, kg in siap]
    form.method.choices = [(m, m) for m in METODE[proses.value]]
    produk = db.session.execute(db.select(Product).order_by(Product.name)).scalars().all()
    form.product_id.choices = [(0, "Pilih produk")] + [(p.id, p.name) for p in produk]

    if request.method == "GET" and request.args.get("lot"):
        form.source_lot_id.data = request.args.get("lot", type=int)

    if form.validate_on_submit():
        sumber = db.session.get(Lot, form.source_lot_id.data)
        try:
            p = services.record_process(
                sumber, proses, form.input_kg.data, form.output_kg.data, form.process_date.data, current_user,
                method=form.method.data, notes=form.notes.data,
                product_id=form.product_id.data or None, package_count=form.package_count.data,
            )
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Proses {p.code} tercatat. Lot hasil {p.output_lot.code} menunggu verifikasi Admin.", "success")
            peringatan = services.rendemen_warning(p.process_type, p.input_kg, p.output_kg)
            if peringatan:
                flash(peringatan, "warning")
            return redirect(url_for("staf.lot_detail", code=p.output_lot.code))
    return render_template("staf/catat_proses.html", form=form, proses=proses, siap=siap,
                           stok={lot.id: str(kg) for lot, kg in siap},
                           bobot={p.id: p.weight_g for p in produk},
                           rentang=services.RENDEMEN_WAJAR[proses],
                           toleransi=str(services.TOLERANSI_KEMASAN))


@bp.route("/lot")
@role_required(Role.STAF)
def lots():
    jenis = request.args.get("jenis")
    status = request.args.get("status")
    kode = request.args.get("kode", "").strip()
    halaman = services.daftar_lot(jenis, status, kode, request.args.get("hal", 1, type=int))
    stok = services.available_kg_many(halaman.items)
    daftar = [(lot, stok[lot.id]) for lot in halaman.items]
    return render_template("staf/lots.html", daftar=daftar, halaman=halaman, jenis=jenis, status=status,
                           kode=kode, LotType=LotType, LotStatus=LotStatus)


@bp.route("/lot/<code>", methods=["GET", "POST"])
@role_required(Role.STAF)
def lot_detail(code):
    lot = db.session.execute(db.select(Lot).filter_by(code=code)).scalar_one_or_none() or abort(404)
    form = BatalForm()
    if form.validate_on_submit():
        try:
            services.cancel_lot(lot, current_user, form.reason.data)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash(f"Lot {lot.code} dibatalkan.", "success")
        return redirect(url_for("staf.lot_detail", code=lot.code))

    dipakai = db.session.execute(
        db.select(Process).where(Process.source_lot_id == lot.id).order_by(Process.id)
    ).scalars().all()
    return render_template("staf/lot_detail.html", lot=lot, rantai=services.trace(lot),
                           proses=services.process_of(lot), dipakai=dipakai,
                           tersedia=services.available_kg(lot), bisa_batal=services.can_edit(lot, current_user),
                           form=form)


# ---------- Penanda Passport ----------
from app.models import FlagSection, Passport, PassportFlag  # noqa: E402
from .forms import PenandaForm  # noqa: E402


@bp.route("/penanda", methods=["GET", "POST"])
@role_required(Role.STAF)
def penanda():
    form = PenandaForm()
    terbit = [p for p in db.session.execute(db.select(Passport).order_by(Passport.id.desc())).scalars()
              if services.published_version(p)]
    form.passport_id.choices = [(p.id, p.lot.code) for p in terbit]
    if request.method == "GET" and request.args.get("p"):
        form.passport_id.data = request.args.get("p", type=int)

    if form.validate_on_submit():
        passport = db.session.get(Passport, form.passport_id.data)
        try:
            services.report_flag(passport, current_user, FlagSection[form.section.data], form.report_note.data)
        except ServiceError as e:
            flash(str(e), "danger")
        else:
            flash("Penanda terkirim. Admin akan memeriksanya.", "success")
            return redirect(url_for("staf.penanda"))

    milik_saya = db.session.execute(
        db.select(PassportFlag).where(PassportFlag.reported_by == current_user.id).order_by(PassportFlag.id.desc())
    ).scalars().all()
    return render_template("staf/penanda.html", form=form, milik_saya=milik_saya, ada_passport=bool(terbit))
