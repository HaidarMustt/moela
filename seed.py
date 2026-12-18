"""Isi database dengan data contoh untuk dicoba di laptop.

Jalankan:  python seed.py
Semua data lama di tabel akan dihapus dulu, jadi jangan dipakai di server berisi data asli.
"""
from app import create_app
from app.demo import PASSWORD_DEMO, isi_data_demo
from app.models import CherryReceipt, Farm, Lot, Product, User

app = create_app()

with app.app_context():
    kode = isi_data_demo()
    print("Seed selesai.")
    print(f"  {User.query.count()} pengguna (password semua: {PASSWORD_DEMO})")
    print(f"  {Farm.query.count()} kebun, {Product.query.count()} produk, {Lot.query.count()} lot, {CherryReceipt.query.count()} setoran")
    print(f"  Passport contoh: /p/{kode.lower()}")
