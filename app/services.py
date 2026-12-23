"""Aturan bisnis Moela.

Route cuma memanggil fungsi di sini. Semua pemeriksaan (stok, status, peran)
ada di satu tempat, jadi halaman mana pun yang memakainya pasti mengikuti
aturan yang sama.

Kalau aturan dilanggar, fungsi melempar ServiceError berisi pesan untuk
pengguna. Route tinggal menangkapnya lalu menampilkan pesannya.
"""
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from .extensions import db
from .models import (CherryReceipt, Lot, LotStatus, LotType, Process, ProcessStatus,
                     ProcessType, Role, hari_ini, now_wib)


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
    Contoh: PAN-2026-007 sudah ada, berarti kode berikutnya PAN-2026-008.

    Nomor dibandingkan sebagai ANGKA. Membandingkan teks salah setelah nomor
    mencapai 1000, karena "PAN-2026-999" dianggap lebih besar dari "PAN-2026-1000".
    Dengan urutan panjang dulu lalu isi, kode terpanjang pasti nomor terbesar."""
    awalan = f"{prefix}-{year}-"
    terakhir = db.session.execute(
        db.select(model.code).where(model.code.like(awalan + "%"))
        .order_by(func.length(model.code).desc(), model.code.desc()).limit(1)
    ).scalar()
    nomor = int(terakhir.rsplit("-", 1)[1]) + 1 if terakhir else 1
    return f"{awalan}{nomor:03d}"


def next_lot_code(lot_type, year=None):
    return _next_code(PREFIX[lot_type], Lot, year or hari_ini().year)


def next_process_code(year=None):
    return _next_code("PRC", Process, year or hari_ini().year)


PERCOBAAN_KODE = 5


def _simpan_dengan_kode_unik(buat):
    """Jalankan buat() lalu commit. Kalau dua orang menyimpan bersamaan dan kodenya
    kembar (IntegrityError), batalkan lalu ulangi supaya kode dihitung lagi.
    buat() harus menambahkan semua objek ke sesi dan mengembalikan hasilnya."""
    for percobaan in range(PERCOBAAN_KODE):
        try:
            hasil = buat()
            db.session.commit()
            return hasil
        except IntegrityError:
            db.session.rollback()
            if percobaan == PERCOBAAN_KODE - 1:
                raise ServiceError("Nomor lot sedang dipakai orang lain. Coba simpan lagi.")
        except Exception:
            db.session.rollback()
            raise


# ---------- Stok ----------

def available_kg(lot):
    """Stok tersedia = berat lot - jumlah input proses ACTIVE yang memakai lot ini.
    Dihitung tiap kali dibutuhkan, tidak disimpan di tabel."""
    terpakai = db.session.execute(
        db.select(func.coalesce(func.sum(Process.input_kg), 0))
        .where(Process.source_lot_id == lot.id, Process.status == ProcessStatus.ACTIVE)
    ).scalar()
    return Decimal(lot.quantity_kg) - Decimal(str(terpakai))


def available_kg_many(lots):
    """Stok tersedia untuk banyak lot sekaligus, dalam SATU query.

    Hasilnya sama dengan memanggil available_kg() per lot, tapi tidak perlu satu
    query per baris. Dipakai di daftar lot supaya halaman tetap cepat walau
    lotnya sudah ratusan. Hasil: {lot.id: Decimal}."""
    lots = list(lots)
    if not lots:
        return {}
    terpakai = dict(db.session.execute(
        db.select(Process.source_lot_id, func.sum(Process.input_kg))
        .where(Process.source_lot_id.in_([lot.id for lot in lots]), Process.status == ProcessStatus.ACTIVE)
        .group_by(Process.source_lot_id)
    ).all())
    return {lot.id: Decimal(lot.quantity_kg) - Decimal(str(terpakai.get(lot.id, 0))) for lot in lots}


# ---------- Daftar lot (saring, cari, halaman) ----------

LOT_PER_HALAMAN = 25


def daftar_lot(jenis=None, status=None, kode=None, halaman=1, per_halaman=LOT_PER_HALAMAN):
    """Daftar lot terbaru dulu, dengan saringan jenis, status, dan potongan kode lot.

    Nilai saringan yang tidak dikenal diabaikan, jadi aman dipakai langsung dari
    query string. Hasilnya objek Pagination dari Flask-SQLAlchemy (.items, .pages,
    .page, .total, .has_next, .has_prev). Halaman di luar jangkauan dikembalikan
    ke halaman terakhir, bukan error."""
    q = db.select(Lot).order_by(Lot.id.desc())
    if jenis in LotType.__members__:
        q = q.where(Lot.lot_type == LotType[jenis])
    if status in LotStatus.__members__:
        q = q.where(Lot.status == LotStatus[status])
    kode = (kode or "").strip().upper()
    if kode:
        # autoescape: tanda % dan _ dari pengguna dibaca sebagai huruf biasa, bukan wildcard
        q = q.where(Lot.code.contains(kode, autoescape=True))

    halaman = max(halaman or 1, 1)
    hasil = db.paginate(q, page=halaman, per_page=per_halaman, error_out=False)
    if hasil.pages and halaman > hasil.pages:
        hasil = db.paginate(q, page=hasil.pages, per_page=per_halaman, error_out=False)
    return hasil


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
    _cek_tidak_di_masa_depan(harvest_date, "Tanggal panen")
    for r in receipts:
        _cek_tidak_di_masa_depan(r["receive_date"], "Tanggal setoran")

    def buat():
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
        db.session.flush()  # kode kembar ketahuan di sini
        return lot

    return _simpan_dengan_kode_unik(buat)


# ---------- Validasi tanggal, kemasan, rendemen ----------

TOLERANSI_KEMASAN = Decimal("0.10")  # selisih berat kemasan dan output yang masih wajar

# Rentang rendemen (output / input) yang lazim per proses. Di luarnya cuma diberi peringatan.
RENDEMEN_WAJAR = {
    ProcessType.PASCAPANEN: (Decimal("10"), Decimal("35")),   # ceri ke green bean
    ProcessType.ROASTING: (Decimal("70"), Decimal("95")),     # green bean ke roasted
    ProcessType.PENGEMASAN: (Decimal("90"), Decimal("100")),  # roasted ke kemasan
}


def _cek_tidak_di_masa_depan(tanggal, nama):
    if tanggal > hari_ini():
        raise ServiceError(f"{nama} tidak boleh di masa depan.")


def tanggal_lot(lot):
    """Tanggal lot terbentuk: tanggal panen (ceri) atau tanggal proses yang menghasilkannya."""
    if lot.lot_type == LotType.CHERRY:
        return lot.harvest_date
    proses = process_of(lot)
    return proses.process_date if proses else None


def _cek_tanggal_proses(source_lot, process_date):
    _cek_tidak_di_masa_depan(process_date, "Tanggal proses")
    asal = tanggal_lot(source_lot)
    if asal and process_date < asal:
        raise ServiceError(f"Tanggal proses tidak boleh sebelum lot sumber {source_lot.code} "
                           f"terbentuk ({asal.strftime('%d-%m-%Y')}).")


def _cek_jumlah_kemasan(product_id, jumlah, output_kg):
    """Berat semua kemasan (jumlah x gram produk) harus mendekati output kg."""
    from .models import Product
    produk = db.session.get(Product, product_id)
    if produk is None:
        raise ServiceError("Produk tidak ditemukan.")
    total = Decimal(jumlah) * Decimal(produk.weight_g) / 1000
    if abs(total - output_kg) > output_kg * TOLERANSI_KEMASAN:
        raise ServiceError(f"{jumlah} kemasan {produk.weight_g} g berat totalnya {total.normalize():f} kg, "
                           f"sedangkan output {output_kg} kg. Periksa lagi jumlah kemasan atau outputnya.")


def rendemen_persen(input_kg, output_kg):
    if not input_kg:
        return None
    return (Decimal(output_kg) / Decimal(input_kg) * 100).quantize(Decimal("0.1"))


def rendemen_warning(process_type, input_kg, output_kg):
    """Teks peringatan kalau rendemen di luar rentang lazim, selain itu None.
    Cuma peringatan: data tetap tersimpan, Admin yang memeriksanya saat verifikasi."""
    persen = rendemen_persen(input_kg, output_kg)
    bawah, atas = RENDEMEN_WAJAR[process_type]
    if persen is None or bawah <= persen <= atas:
        return None
    teks = str(persen).replace(".", ",")
    return f"Rendemen {teks}% tidak biasa (lazimnya {bawah}-{atas}%). Pastikan angka input dan output sudah benar."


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

    _cek_tanggal_proses(source_lot, process_date)

    if process_type == ProcessType.PENGEMASAN:
        if not product_id or not package_count or int(package_count) <= 0:
            raise ServiceError("Pengemasan butuh produk dan jumlah kemasan.")
        _cek_jumlah_kemasan(product_id, int(package_count), keluar)

    def buat():
        hasil = Lot(code=next_lot_code(jenis_hasil, process_date.year), lot_type=jenis_hasil,
                    status=LotStatus.DRAFT, quantity_kg=keluar, created_by=user.id,
                    product_id=product_id, package_count=int(package_count) if package_count else None)
        db.session.add(hasil)
        db.session.flush()  # supaya hasil.id sudah ada
        proses = Process(code=next_process_code(process_date.year), process_type=process_type, method=method,
                         source_lot_id=source_lot.id, output_lot_id=hasil.id, input_kg=masuk, output_kg=keluar,
                         process_date=process_date, notes=notes, created_by=user.id)
        db.session.add(proses)
        db.session.flush()  # kode kembar ketahuan di sini
        return proses

    return _simpan_dengan_kode_unik(buat)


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




# ---------- Coffee Passport ----------

# Kunci yang TIDAK BOLEH ada di snapshot. Dicek setiap kali terbit.
KUNCI_RAHASIA = {"price_per_kg_idr", "process_cost_idr", "price_idr", "hpp", "margin", "cost", "farmer_name"}


def _cek_bersih(data):
    """Telusuri seluruh isi snapshot dan pastikan tidak ada data biaya atau nama petani."""
    if isinstance(data, dict):
        for k, v in data.items():
            if k in KUNCI_RAHASIA:
                raise ServiceError(f"Snapshot berisi data rahasia ({k}).")
            _cek_bersih(v)
    elif isinstance(data, list):
        for v in data:
            _cek_bersih(v)


def build_snapshot(lot):
    """Isi Passport yang akan dilihat konsumen. Cuma data yang boleh publik."""
    from . import flavor
    rantai = trace(lot)
    ceri = rantai[0]
    kebun = [r.farm for r in ceri.receipts]
    produk = lot.product
    notes = produk.flavor_notes if produk else []

    perjalanan = []
    for lot_rantai in rantai:
        p = process_of(lot_rantai)
        tanggal = (p.process_date if p else lot_rantai.harvest_date)
        perjalanan.append({"stage": lot_rantai.lot_type.value, "code": lot_rantai.code, "method": p.method if p else None,
                           "date": tanggal.isoformat() if tanggal else None, "kg": str(lot_rantai.quantity_kg)})

    tinggi = [k.altitude_min for k in kebun if k.altitude_min] + [k.altitude_max for k in kebun if k.altitude_max]
    varietas = sorted({v.strip() for r in ceri.receipts for v in (r.varieties or r.farm.varieties or "").split(",") if v.strip()})
    snapshot = {
        "lot_code": lot.code,
        "product": {"name": produk.name if produk else lot.code, "weight_g": produk.weight_g if produk else None,
                    "description": {"id": produk.description_id if produk else "", "en": produk.description_en if produk else ""}},
        "notes": flavor.describe(notes),
        "colors": flavor.lot_colors(notes) if notes else ["#9a73b8", "#e5b40e", "#95b338"],
        "origin": {
            "regions": sorted({k.region for k in kebun}),
            "groups": sorted({k.group_name for k in kebun if k.group_name}),
            "farmer_count": len({k.id for k in kebun}),
            "altitude": [min(tinggi), max(tinggi)] if tinggi else None,
            "varieties": varietas,
            "harvest_date": ceri.harvest_date.isoformat() if ceri.harvest_date else None,
        },
        "journey": perjalanan,
        "package_count": lot.package_count,
    }
    _cek_bersih(snapshot)
    return snapshot


def published_version(passport):
    from .models import VersionStatus
    return next((v for v in passport.versions if v.status == VersionStatus.PUBLISHED), None)


def publish_passport(lot, admin, change_note=None):
    """Terbitkan Passport (versi 1) atau versi baru.
    Versi baru wajib change_note, mengarsipkan versi lama, dan menyelesaikan penanda OPEN."""
    from .models import FlagStatus, Passport, PassportVersion, VersionStatus
    if admin.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh menerbitkan Passport.")
    if lot.lot_type != LotType.PACKAGED or lot.status != LotStatus.VERIFIED:
        raise ServiceError("Passport cuma untuk lot kemasan yang sudah diverifikasi.")

    passport = db.session.execute(db.select(Passport).filter_by(lot_id=lot.id)).scalar_one_or_none()
    lama = published_version(passport) if passport else None
    if lama and not (change_note and change_note.strip()):
        raise ServiceError("Tulis catatan perubahan untuk versi baru.")

    snapshot = build_snapshot(lot)
    try:
        if passport is None:
            passport = Passport(lot_id=lot.id, slug=lot.code.lower())
            db.session.add(passport)
            db.session.flush()
        if lama:
            lama.status = VersionStatus.ARCHIVED
        nomor = max((v.version_no for v in passport.versions), default=0) + 1
        versi = PassportVersion(passport_id=passport.id, version_no=nomor, status=VersionStatus.PUBLISHED,
                                snapshot_json=snapshot, change_note=(change_note or "Terbit pertama").strip(),
                                published_by=admin.id)
        db.session.add(versi)
        for f in passport.flags:
            if f.status == FlagStatus.OPEN:
                f.status = FlagStatus.RESOLVED
                f.decided_by = admin.id
                f.decided_at = now_wib()
                f.decision_note = f"Diperbaiki di versi {nomor}."
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return versi


BATAS_CATATAN = 500


def _simpan_penanda(passport, section, note, **kolom):
    from .models import PassportFlag
    if passport is None or not published_version(passport):
        raise ServiceError("Passport ini belum terbit.")
    note = (note or "").strip()
    if not note:
        raise ServiceError("Jelaskan apa yang salah.")
    if len(note) > BATAS_CATATAN:
        raise ServiceError(f"Penjelasan maksimal {BATAS_CATATAN} karakter.")
    flag = PassportFlag(passport_id=passport.id, section=section, report_note=note, **kolom)
    db.session.add(flag)
    db.session.commit()
    return flag


def report_flag(passport, user, section, note):
    """Staf melaporkan data Passport yang menurutnya salah."""
    from .models import FlagSource
    if user.role != Role.STAF:
        raise ServiceError("Penanda dilaporkan oleh Staf.")
    return _simpan_penanda(passport, section, note, source=FlagSource.STAF, reported_by=user.id)


def report_public_flag(passport, section, note):
    """Konsumen melaporkan data Passport dari halaman publik.
    Statusnya REPORTED, jadi tidak ada yang disembunyikan sampai Admin memutuskan.
    Tidak ada data pribadi yang disimpan."""
    from .models import FlagSource
    return _simpan_penanda(passport, section, note, source=FlagSource.KONSUMEN, reported_by=None)


def decide_flag(flag, admin, new_status, note):
    """Admin memutuskan penanda: REPORTED -> OPEN/REJECTED, OPEN -> RESOLVED.
    Selama OPEN, bagian Passport itu disembunyikan dari konsumen."""
    from .models import FlagStatus
    if admin.role != Role.ADMIN:
        raise ServiceError("Cuma Admin yang boleh memutuskan penanda.")
    boleh = {FlagStatus.REPORTED: {FlagStatus.OPEN, FlagStatus.REJECTED}, FlagStatus.OPEN: {FlagStatus.RESOLVED}}
    if new_status not in boleh.get(flag.status, set()):
        raise ServiceError(f"Penanda {flag.status.value} tidak bisa diubah jadi {new_status.value}.")
    if not note or not note.strip():
        raise ServiceError("Tulis catatan keputusan.")
    flag.status = new_status
    flag.decided_by = admin.id
    flag.decided_at = now_wib()
    flag.decision_note = note.strip()
    db.session.commit()
    return flag


def hidden_sections(passport):
    """Bagian Passport yang sedang disembunyikan karena penanda OPEN."""
    from .models import FlagStatus
    return {f.section.value for f in passport.flags if f.status == FlagStatus.OPEN}
