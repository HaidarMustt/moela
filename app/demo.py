"""Data demo Moela, dipakai oleh seed.py (laptop) dan perintah `flask reset-demo` (server demo).

Semua data lama dihapus dulu, jadi JANGAN dijalankan di server berisi data asli.
Rantai lot dibuat lewat services, jadi semua aturan bisnis ikut diperiksa.
"""
from datetime import date
from decimal import Decimal

from . import flavor, services
from .extensions import db
from .models import (CherryReceipt, Division, FlagSection, Farm, Lot, LotStatus, LotType, Passport, PassportFlag,
                     PassportVersion, Process, ProcessType, Product, Role, User, now_wib)

PASSWORD_DEMO = "moela123"

# Ditampilkan di halaman login saat DEMO_MODE aktif: (username, nama, keterangan)
AKUN_DEMO = [
    ("admin", "Admin", "Verifikasi lot, lihat HPP dan margin, terbitkan Passport, putuskan laporan"),
    ("kebun", "Staf Perkebunan", "Terima ceri dari petani mitra"),
    ("pasca", "Staf Pascapanen", "Catat proses ceri menjadi green bean"),
    ("roast", "Staf Roasting", "Catat proses roasting"),
    ("kemas", "Staf Pengemasan", "Catat pengemasan dan jumlah kemasan"),
]


def _pengguna():
    daftar = {}
    for username, nama, role, divisi in [
        ("admin", "Haidar Mustafid", Role.ADMIN, None),
        ("kebun", "Staf Perkebunan", Role.STAF, Division.PERKEBUNAN),
        ("pasca", "Staf Pascapanen", Role.STAF, Division.PASCAPANEN),
        ("roast", "Staf Roasting", Role.STAF, Division.ROASTING),
        ("kemas", "Staf Pengemasan", Role.STAF, Division.PENGEMASAN),
    ]:
        u = User(username=username, full_name=nama, role=role, division=divisi)
        u.set_password(PASSWORD_DEMO)
        db.session.add(u)
        daftar[username] = u
    return daftar


def _rantai(pengguna, ceri, produk, kemasan, pasca, roasting, pengemasan):
    """Dari lot ceri terverifikasi sampai lot kemasan terverifikasi dengan Passport terbit.
    pasca dan roasting: (kg masuk, kg keluar, tanggal, metode, biaya). pengemasan: (tanggal, biaya)."""
    admin = pengguna["admin"]
    kg_in, kg_out, tgl, metode, biaya = pasca
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, kg_in, kg_out, tgl, pengguna["pasca"],
                                  method=metode).output_lot
    services.verify_lot(grn, admin, process_cost_idr=biaya)
    kg_in, kg_out, tgl, metode, biaya = roasting
    rst = services.record_process(grn, ProcessType.ROASTING, kg_in, kg_out, tgl, pengguna["roast"],
                                  method=metode).output_lot
    services.verify_lot(rst, admin, process_cost_idr=biaya)
    tgl, biaya = pengemasan
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, kg_out, kg_out, tgl, pengguna["kemas"],
                                  method="Kemasan valve 250 g", product_id=produk.id, package_count=kemasan).output_lot
    services.verify_lot(pkg, admin, process_cost_idr=biaya)
    services.publish_passport(pkg, admin)
    return pkg


def isi_data_demo():
    """Hapus semua data lalu isi ulang. Mengembalikan kode lot kemasan yang Passport-nya terbit."""
    # Hapus dari tabel anak dulu, baru tabel induk, supaya foreign key tidak protes
    for model in (PassportFlag, PassportVersion, Passport, Process, CherryReceipt, Lot, Product, Farm, User):
        db.session.query(model).delete()
    db.session.commit()

    pengguna = _pengguna()

    gayo_a = Farm(name="Kebun Bale Atu", farmer_name="Pak Hasan", group_name="KT Gayo Mandiri",
                  region="Bener Meriah, Aceh", altitude_min=1400, altitude_max=1650, varieties="Abyssinia, Timtim")
    gayo_b = Farm(name="Kebun Wih Pesam", farmer_name="Bu Ani", group_name="KT Gayo Mandiri",
                  region="Bener Meriah, Aceh", altitude_min=1450, altitude_max=1700, varieties="Gayo 1, Timtim")
    kintamani = Farm(name="Kebun Catur", farmer_name="Pak Wayan", group_name="Subak Abian",
                     region="Bangli, Bali", altitude_min=1200, altitude_max=1500, varieties="Kopyol, S795")
    db.session.add_all([gayo_a, gayo_b, kintamani])

    katalog = {}
    for nama, notes, harga in [
        ("Gayo Natural 250 g", [{"slug": "cherry", "pct": 40}, {"slug": "chocolate", "pct": 30}, {"slug": "brown_sugar", "pct": 30}], 95000),
        ("Gayo Washed 250 g", [{"slug": "orange", "pct": 45}, {"slug": "jasmine", "pct": 30}, {"slug": "black_tea", "pct": 25}], 98000),
        ("Kintamani Honey 250 g", [{"slug": "caramelized", "pct": 40}, {"slug": "lime", "pct": 35}, {"slug": "rose", "pct": 25}], 92000),
    ]:
        errors = flavor.validate_notes(notes)
        assert not errors, f"Catatan rasa {nama} salah: {errors}"
        asal = nama.rsplit(" ", 2)[0]
        katalog[nama] = Product(name=nama, weight_g=250, flavor_notes=notes, price_idr=harga,
                                description_id=f"Kopi {asal} dari petani mitra.",
                                description_en=f"{asal} coffee from partner farmers.")
        db.session.add(katalog[nama])
    db.session.flush()  # supaya id pengguna, kebun, dan produk sudah terisi

    admin, kebun = pengguna["admin"], pengguna["kebun"]

    def ceri(kode, kg, panen, setoran, verified):
        lot = Lot(code=kode, lot_type=LotType.CHERRY, quantity_kg=Decimal(kg), harvest_date=panen, created_by=kebun.id,
                  status=LotStatus.VERIFIED if verified else LotStatus.DRAFT)
        if verified:
            lot.verified_by, lot.verified_at = admin.id, now_wib()
        db.session.add(lot)
        db.session.flush()
        for farm, jumlah, harga, varietas in setoran:
            db.session.add(CherryReceipt(lot_id=lot.id, farm_id=farm.id, receive_date=panen, quantity_kg=Decimal(jumlah),
                                         price_per_kg_idr=harga, varieties=varietas, created_by=kebun.id))
        return lot

    # Tiga lot ceri terverifikasi untuk tiga Passport, dua lagi DRAFT untuk antrian verifikasi
    lot1 = ceri("PAN-2026-001", "320.00", date(2026, 8, 3),
                [(gayo_a, "180.00", 12000, "Abyssinia"), (gayo_b, "140.00", 12500, "Timtim")], True)
    ceri("PAN-2026-002", "297.60", date(2026, 9, 20), [(kintamani, "297.60", 11000, "Kopyol")], False)
    lot3 = ceri("PAN-2026-003", "150.00", date(2026, 8, 10), [(gayo_b, "150.00", 13000, "Gayo 1")], True)
    lot4 = ceri("PAN-2026-004", "200.00", date(2026, 8, 20), [(kintamani, "200.00", 11500, "S795")], True)
    db.session.commit()

    pkg = _rantai(pengguna, lot1, katalog["Gayo Natural 250 g"], 64,
                  (300, 60, date(2026, 9, 2), "Natural", 150000), (20, 16, date(2026, 10, 14), "Medium roast", 50000),
                  (date(2026, 10, 15), 128000))
    _rantai(pengguna, lot3, katalog["Gayo Washed 250 g"], 80,
            (150, 30, date(2026, 9, 5), "Washed", 90000), (25, 20, date(2026, 10, 20), "Light roast", 40000),
            (date(2026, 10, 22), 96000))
    _rantai(pengguna, lot4, katalog["Kintamani Honey 250 g"], 96,
            (200, 40, date(2026, 9, 12), "Honey", 100000), (30, 24, date(2026, 10, 25), "Medium roast", 45000),
            (date(2026, 10, 27), 100000))

    # Sisa 20 kg ceri lot 1 diproses lagi dan belum diverifikasi, jadi antrian Admin tidak kosong
    services.record_process(lot1, ProcessType.PASCAPANEN, 20, 4, date(2026, 12, 10), pengguna["pasca"], method="Washed")

    # Contoh laporan konsumen yang menunggu keputusan Admin
    services.report_public_flag(Passport.query.filter_by(lot_id=pkg.id).one(), FlagSection.PERJALANAN,
                                "Di kemasan tertulis disangrai 15 Oktober, di sini 14 Oktober.")
    return pkg.code
