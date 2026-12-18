"""Isi database dengan data contoh untuk dicoba di laptop.

Jalankan:  python seed.py
Semua data lama di tabel akan dihapus dulu, jadi jangan dipakai di server.
"""
from datetime import date
from decimal import Decimal

from app import create_app, flavor, services
from app.extensions import db
from app.models import (CherryReceipt, Division, FlagSection, Farm, Lot, LotStatus, LotType,
                        Passport, PassportFlag, PassportVersion, Process, ProcessType, Product, Role, User, now_wib)

PASSWORD_CONTOH = "moela123"  # cuma untuk lokal

app = create_app()

with app.app_context():
    # Hapus dari tabel anak dulu, baru tabel induk, supaya foreign key tidak protes
    for model in (PassportFlag, PassportVersion, Passport, Process, CherryReceipt, Lot, Product, Farm, User):
        db.session.query(model).delete()

    # ---------- Pengguna ----------
    users = {}
    for username, nama, role, divisi in [
        ("admin", "Haidar Mustafid", Role.ADMIN, None),
        ("kebun", "Staf Perkebunan", Role.STAF, Division.PERKEBUNAN),
        ("pasca", "Staf Pascapanen", Role.STAF, Division.PASCAPANEN),
        ("roast", "Staf Roasting", Role.STAF, Division.ROASTING),
        ("kemas", "Staf Pengemasan", Role.STAF, Division.PENGEMASAN),
    ]:
        u = User(username=username, full_name=nama, role=role, division=divisi)
        u.set_password(PASSWORD_CONTOH)
        db.session.add(u)
        users[username] = u

    # ---------- Kebun petani mitra ----------
    gayo_a = Farm(name="Kebun Bale Atu", farmer_name="Pak Hasan", group_name="KT Gayo Mandiri",
                  region="Bener Meriah, Aceh", altitude_min=1400, altitude_max=1650, varieties="Abyssinia, Timtim")
    gayo_b = Farm(name="Kebun Wih Pesam", farmer_name="Bu Ani", group_name="KT Gayo Mandiri",
                  region="Bener Meriah, Aceh", altitude_min=1450, altitude_max=1700, varieties="Gayo 1, Timtim")
    kintamani = Farm(name="Kebun Catur", farmer_name="Pak Wayan", group_name="Subak Abian",
                     region="Bangli, Bali", altitude_min=1200, altitude_max=1500, varieties="Kopyol, S795")
    db.session.add_all([gayo_a, gayo_b, kintamani])

    # ---------- Produk ----------
    produk = [
        ("Gayo Natural 250 g", [{"slug": "cherry", "pct": 40}, {"slug": "chocolate", "pct": 30}, {"slug": "brown_sugar", "pct": 30}], 95000),
        ("Gayo Washed 250 g", [{"slug": "orange", "pct": 45}, {"slug": "jasmine", "pct": 30}, {"slug": "black_tea", "pct": 25}], 98000),
        ("Kintamani Honey 250 g", [{"slug": "caramelized", "pct": 40}, {"slug": "lime", "pct": 35}, {"slug": "rose", "pct": 25}], 92000),
    ]
    for nama, notes, harga in produk:
        errors = flavor.validate_notes(notes)
        assert not errors, f"Catatan rasa {nama} salah: {errors}"
        db.session.add(Product(name=nama, weight_g=250, flavor_notes=notes, price_idr=harga,
                               description_id=f"Kopi {nama.rsplit(' ', 2)[0]} dari petani mitra.",
                               description_en=f"{nama.rsplit(' ', 2)[0]} coffee from partner farmers."))

    db.session.flush()  # supaya id pengguna dan kebun sudah terisi

    # ---------- Lot ceri ----------
    # Lot 1 sudah diverifikasi Admin, lot 2 masih DRAFT.
    lot1 = Lot(code="PAN-2026-001", lot_type=LotType.CHERRY, status=LotStatus.VERIFIED,
               quantity_kg=Decimal("320.00"), harvest_date=date(2026, 8, 3),
               created_by=users["kebun"].id, verified_by=users["admin"].id, verified_at=now_wib())
    lot2 = Lot(code="PAN-2026-002", lot_type=LotType.CHERRY, status=LotStatus.DRAFT,
               quantity_kg=Decimal("297.60"), harvest_date=date(2026, 9, 20), created_by=users["kebun"].id)
    db.session.add_all([lot1, lot2])
    db.session.flush()

    # Berat lot = jumlah semua setoran di dalamnya
    db.session.add_all([
        CherryReceipt(lot_id=lot1.id, farm_id=gayo_a.id, receive_date=date(2026, 8, 3), quantity_kg=Decimal("180.00"),
                      price_per_kg_idr=12000, varieties="Abyssinia", created_by=users["kebun"].id),
        CherryReceipt(lot_id=lot1.id, farm_id=gayo_b.id, receive_date=date(2026, 8, 4), quantity_kg=Decimal("140.00"),
                      price_per_kg_idr=12500, varieties="Timtim", created_by=users["kebun"].id),
        CherryReceipt(lot_id=lot2.id, farm_id=kintamani.id, receive_date=date(2026, 9, 20), quantity_kg=Decimal("297.60"),
                      price_per_kg_idr=11000, varieties="Kopyol", created_by=users["kebun"].id),
    ])

    db.session.commit()

    # ---------- Satu rantai lengkap sampai Passport terbit ----------
    # Dibuat lewat services, jadi semua aturan ikut diperiksa.
    gayo_natural = Product.query.filter_by(name="Gayo Natural 250 g").first()
    grn = services.record_process(lot1, ProcessType.PASCAPANEN, 300, 60, date(2026, 9, 2), users["pasca"], method="Natural").output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=150000)
    rst = services.record_process(grn, ProcessType.ROASTING, 20, 16, date(2026, 10, 14), users["roast"], method="Medium roast").output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=50000)
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, 16, 16, date(2026, 10, 15), users["kemas"],
                                  method="Kemasan valve 250 g", product_id=gayo_natural.id, package_count=64).output_lot
    services.verify_lot(pkg, users["admin"], process_cost_idr=128000)
    services.publish_passport(pkg, users["admin"])
    # Contoh laporan konsumen yang menunggu keputusan Admin
    services.report_public_flag(Passport.query.filter_by(lot_id=pkg.id).one(), FlagSection.PERJALANAN,
                                "Di kemasan tertulis disangrai 15 Oktober, di sini 14 Oktober.")

    print("Seed selesai.")
    print(f"  {User.query.count()} pengguna (password semua: {PASSWORD_CONTOH})")
    print(f"  {Farm.query.count()} kebun, {Product.query.count()} produk, {Lot.query.count()} lot, {CherryReceipt.query.count()} setoran")
    print(f"  Passport contoh: /p/{pkg.code.lower()}")
