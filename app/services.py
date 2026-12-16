"""Aturan bisnis Moela.

Route cuma memanggil fungsi di sini. Semua pemeriksaan (stok, status, peran)
ada di satu tempat, jadi halaman mana pun yang memakainya pasti mengikuti
aturan yang sama.

Kalau aturan dilanggar, fungsi melempar ServiceError berisi pesan untuk
pengguna. Route tinggal menangkapnya lalu menampilkan pesannya.
"""
from datetime import date
from decimal import Decimal

from sqlalchemy import func

from .extensions import db
from .models import (CherryReceipt, Lot, LotStatus, LotType, Process, ProcessStatus,
                     ProcessType, Role, now_wib)


class ServiceError(Exception):
    """Aturan bisnis dilanggar. Isi pesannya aman ditampilkan ke pengguna."""


PREFIX = {
    LotType.CHERRY: "PAN",
    LotType.GREEN_BEAN: "GRN",
    LotType.ROASTED_BEAN: "RST",
    LotType.PACKAGED: "PKG",
}

# Jenis proses -> (jenis lot sumber, jenis lot hasil)
PROCESS_FLOW = {
    ProcessType.PASCAPANEN: (LotType.CHERRY, LotType.GREEN_BEAN),
    ProcessType.ROASTING: (LotType.GREEN_BEAN, LotType.ROASTED_BEAN),
    ProcessType.PENGEMASAN: (LotType.ROASTED_BEAN, LotType.PACKAGED),
}

NOL = Decimal("0")


def _kg(nilai, nama):
    """Ubah input jadi Decimal 2 angka di belakang koma. Tolak yang bukan angka."""
    try:
        hasil = Decimal(str(nilai)).quantize(Decimal("0.01"))
    except Exception:
        raise ServiceError(f"{nama} harus berupa angka.")
    if hasil <= NOL:
        raise ServiceError(f"{nama} harus lebih dari 0 kg.")
    return hasil


# ---------- Kode otomatis ----------

def _next_code(prefix, model, year):
    """Cari nomor terbesar untuk prefix dan tahun ini, lalu tambah satu.
    Contoh: PAN-2026-007 sudah ada, berarti kode berikutnya PAN-2026-008."""
    awalan = f"{prefix}-{year}-"
    terakhir = db.session.execute(
        db.select(func.max(model.code)).where(model.code.like(awalan + "%"))
    ).scalar()
    nomor = int(terakhir.rsplit("-", 1)[1]) + 1 if terakhir else 1
    return f"{awalan}{nomor:03d}"


def next_lot_code(lot_type, year=None):
    return _next_code(PREFIX[lot_type], Lot, year or date.today().year)


def next_process_code(year=None):
    return _next_code("PRC", Process, year or date.today().year)


# ---------- Stok ----------

def available_kg(lot):
    """Stok tersedia = berat lot - jumlah input proses ACTIVE yang memakai lot ini.
    Dihitung tiap kali dibutuhkan, tidak disimpan di tabel."""
    terpakai = db.session.execute(
        db.select(func.coalesce(func.sum(Process.input_kg), 0))
        .where(Process.source_lot_id == lot.id, Process.status == ProcessStatus.ACTIVE)
    ).scalar()
    return Decimal(lot.quantity_kg) - Decimal(str(terpakai))


# ---------- Hak ubah ----------

def can_edit(lot, user):
    """Lot VERIFIED tidak bisa diubah. DRAFT cuma boleh diubah pembuatnya atau Admin."""
    if lot.status != LotStatus.DRAFT:
        return False
    return user.role == Role.ADMIN or lot.created_by == user.id


# ---------- Penerimaan ceri ----------

def create_cherry_lot(receipts, harvest_date, user):
    """Satu lot CHERRY dari satu atau beberapa setoran petani.
    receipts: list of dict {farm_id, receive_date, quantity_kg, price_per_kg_idr, varieties}"""
    if user.role != Role.STAF or user.division is None or user.division.value != "PERKEBUNAN":
        raise ServiceError("Cuma Staf Perkebunan yang boleh mencatat penerimaan ceri.")
    if not receipts:
        raise ServiceError("Isi minimal satu setoran.")

    try:
        lot = Lot(code=next_lot_code(LotType.CHERRY, harvest_date.year), lot_type=LotType.CHERRY,
                  status=LotStatus.DRAFT, quantity_kg=NOL, harvest_date=harvest_date, created_by=user.id)
        db.session.add(lot)
        total = NOL
        for r in receipts:
            kg = _kg(r["quantity_kg"], "Berat setoran")
            total += kg
            db.session.add(CherryReceipt(lot=lot, farm_id=r["farm_id"], receive_date=r["receive_date"],
                                         quantity_kg=kg, price_per_kg_idr=r.get("price_per_kg_idr"),
                                         varieties=r.get("varieties"), created_by=user.id))
        lot.quantity_kg = total  # berat lot = jumlah semua setoran
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return lot


# ---------- Proses ----------

def record_process(source_lot, process_type, input_kg, output_kg, process_date, user,
                   method=None, notes=None, product_id=None, package_count=None):
    """Catat satu proses. Lot hasil (DRAFT) dan proses disimpan dalam SATU commit."""
    sumber_seharusnya, jenis_hasil = PROCESS_FLOW[process_type]

    if user.role != Role.STAF or user.division is None or user.division.value != process_type.value:
        raise ServiceError(f"Proses {process_type.value.lower()} cuma boleh dicatat Staf divisi itu.")
    if source_lot.status != LotStatus.VERIFIED:
        raise ServiceError(f"Lot sumber {source_lot.code} belum diverifikasi Admin.")
    if source_lot.lot_type != sumber_seharusnya:
        raise ServiceError(f"Proses ini butuh lot {sumber_seharusnya.value}, bukan {source_lot.lot_type.value}.")

    masuk = _kg(input_kg, "Input")
    keluar = _kg(output_kg, "Output")
    tersedia = available_kg(source_lot)
    if masuk > tersedia:
        raise ServiceError(f"Input {masuk} kg melebihi stok tersedia {tersedia} kg.")
    if keluar > masuk:
        raise ServiceError("Output tidak boleh lebih besar dari input.")

    if process_type == ProcessType.PENGEMASAN:
        if not product_id or not package_count or int(package_count) <= 0:
            raise ServiceError("Pengemasan butuh produk dan jumlah kemasan.")

    try:
        hasil = Lot(code=next_lot_code(jenis_hasil, process_date.year), lot_type=jenis_hasil,
                    status=LotStatus.DRAFT, quantity_kg=keluar, created_by=user.id,
                    product_id=product_id, package_count=int(package_count) if package_count else None)
        db.session.add(hasil)
        db.session.flush()  # supaya hasil.id sudah ada
        proses = Process(code=next_process_code(process_date.year), process_type=process_type, method=method,
                         source_lot_id=source_lot.id, output_lot_id=hasil.id, input_kg=masuk, output_kg=keluar,
                         process_date=process_date, notes=notes, created_by=user.id)
        db.session.add(proses)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return proses


def process_of(lot):
    """Proses ACTIVE yang menghasilkan lot ini (None untuk lot CHERRY)."""
    return db.session.execute(
        db.select(Process).where(Process.output_lot_id == lot.id)
    ).scalar_one_or_none()


# ---------- Verifikasi dan pembatalan ----------

def verify_lot(lot, admin, process_cost_idr=None, receipt_prices=None):
    """Admin memverifikasi lot DRAFT.
    - Lot CHERRY: tiap setoran wajib punya harga per kg. Harga bisa dikirim
      lewat receipt_prices = {id_setoran: harga}.
    - Lot hasil proses: biaya proses wajib diisi (boleh 0)."""
    if admin.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh memverifikasi lot.")
    if lot.status != LotStatus.DRAFT:
        raise ServiceError(f"Lot {lot.code} tidak berstatus DRAFT.")

    if lot.lot_type == LotType.CHERRY:
        receipt_prices = receipt_prices or {}
        for r in lot.receipts:
            harga = receipt_prices.get(r.id, r.price_per_kg_idr)
            if harga is None or int(harga) < 0:
                db.session.rollback()
                raise ServiceError("Isi harga per kg untuk semua setoran sebelum memverifikasi.")
            r.price_per_kg_idr = int(harga)

    proses = process_of(lot)
    if proses is not None:
        if process_cost_idr is None or int(process_cost_idr) < 0:
            raise ServiceError("Isi biaya proses (boleh 0) sebelum memverifikasi.")
        proses.process_cost_idr = int(process_cost_idr)

    lot.status = LotStatus.VERIFIED
    lot.verified_by = admin.id
    lot.verified_at = now_wib()
    db.session.commit()
    return lot


def cancel_lot(lot, user, reason):
    """Batalkan lot. DRAFT: pembuatnya atau Admin. VERIFIED: cuma Admin, dan cuma
    kalau belum dipakai proses mana pun. Data tidak dihapus, cuma pindah status."""
    if not reason or not reason.strip():
        raise ServiceError("Tulis alasan pembatalan.")
    if lot.status == LotStatus.CANCELLED:
        raise ServiceError("Lot ini sudah dibatalkan.")
    if lot.status == LotStatus.DRAFT and not can_edit(lot, user):
        raise ServiceError("Cuma pembuat lot atau Admin yang boleh membatalkan DRAFT ini.")
    if lot.status == LotStatus.VERIFIED:
        if user.role != Role.ADMIN:
            raise ServiceError("Lot terverifikasi cuma bisa dibatalkan Admin.")
        if available_kg(lot) != Decimal(lot.quantity_kg):
            raise ServiceError("Lot ini sudah dipakai proses lain, jadi tidak bisa dibatalkan.")

    lot.status = LotStatus.CANCELLED
    lot.cancel_reason = reason.strip()
    lot.updated_by = user.id
    proses = process_of(lot)
    if proses is not None:  # stok lot sumber kembali karena prosesnya ikut batal
        proses.status = ProcessStatus.CANCELLED
        proses.cancelled_by = user.id
        proses.cancelled_at = now_wib()
        proses.cancel_reason = reason.strip()
    db.session.commit()
    return lot


# ---------- Telusur dan biaya ----------

def trace(lot):
    """Rantai lot dari yang paling awal (CHERRY) sampai lot ini."""
    rantai = [lot]
    proses = process_of(lot)
    while proses is not None:
        rantai.insert(0, proses.source_lot)
        proses = process_of(proses.source_lot)
    return rantai


def lot_cost(lot):
    """Total biaya lot dalam rupiah (Decimal, belum dibulatkan). RAHASIA, cuma untuk Admin.

    CHERRY : jumlah (berat setoran x harga per kg)
    lainnya: bagian biaya lot sumber yang terpakai + biaya proses
             bagian sumber = biaya sumber x (input / berat sumber)
    """
    if lot.lot_type == LotType.CHERRY:
        return sum((Decimal(r.quantity_kg) * Decimal(r.price_per_kg_idr or 0) for r in lot.receipts), NOL)

    proses = process_of(lot)
    sumber = proses.source_lot
    bagian = lot_cost(sumber) * Decimal(proses.input_kg) / Decimal(sumber.quantity_kg)
    return bagian + Decimal(proses.process_cost_idr or 0)



# ---------- Data induk ----------

def save_product(product, notes, user):
    """Simpan produk baru atau perubahan produk. Catatan rasa dicek pakai kamus."""
    from . import flavor
    if user.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh mengelola produk.")
    errors = flavor.validate_notes(notes)
    if errors:
        raise ServiceError(" ".join(errors))
    product.flavor_notes = notes
    db.session.add(product)
    db.session.commit()
    return product


def save_user(target, admin, password=None):
    """Simpan akun baru atau perubahan akun. Admin tidak punya divisi, Staf wajib punya."""
    from .models import User
    if admin.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh mengelola pengguna.")
    if target.role == Role.STAF and target.division is None:
        raise ServiceError("Staf harus punya divisi.")
    if target.role == Role.ADMIN:
        target.division = None
    kembar = db.session.execute(
        db.select(User).where(User.username == target.username, User.id != target.id)
    ).scalar_one_or_none()
    if kembar:
        raise ServiceError(f"Nama pengguna '{target.username}' sudah dipakai.")
    if target.id is None and not password:
        raise ServiceError("Akun baru butuh kata sandi.")
    if password:
        if len(password) < 8:
            raise ServiceError("Kata sandi minimal 8 karakter.")
        target.set_password(password)
    db.session.add(target)
    db.session.commit()
    return target


def set_user_active(target, admin, active):
    """Akun tidak dihapus, cuma dinonaktifkan supaya riwayat pencatatannya tetap ada."""
    if admin.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh mengubah status akun.")
    if target.id == admin.id and not active:
        raise ServiceError("Kamu tidak bisa menonaktifkan akunmu sendiri.")
    target.is_active = active
    db.session.commit()
    return target