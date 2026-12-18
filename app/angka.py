"""Membaca dan menampilkan angka gaya Indonesia.

Pengguna boleh mengetik "297,6", "1.250,5", "12.000", atau "Rp12.000".
Koma dibaca sebagai desimal dan titik sebagai pemisah ribuan.
Titik tunggal tanpa pola ribuan ("297.6") tetap dibaca sebagai desimal.
"""
import re
from decimal import Decimal, InvalidOperation

from wtforms import DecimalField, IntegerField
from wtforms.widgets import TextInput

POLA_RIBUAN = re.compile(r"^[1-9]\d{0,2}(\.\d{3})+$")  # 12.000 dan 1.250.000, tapi bukan 0.500


def baca_desimal(teks):
    """Ubah teks jadi Decimal. Kosong jadi None. Teks yang bukan angka melempar ValueError."""
    bersih = re.sub(r"^\s*(rp\.?)?\s*", "", str(teks or ""), flags=re.I).strip().replace(" ", "")
    if not bersih:
        return None
    if "," in bersih:
        bersih = bersih.replace(".", "").replace(",", ".")
    elif POLA_RIBUAN.match(bersih):
        bersih = bersih.replace(".", "")
    try:
        nilai = Decimal(bersih)
    except InvalidOperation:
        raise ValueError("bukan angka")
    if not nilai.is_finite():
        raise ValueError("bukan angka")
    return nilai


def baca_bulat(teks):
    nilai = baca_desimal(teks)
    if nilai is not None and nilai != nilai.to_integral_value():
        raise ValueError("bukan bilangan bulat")
    return None if nilai is None else int(nilai)


def format_desimal(nilai):
    """Decimal('297.60') jadi '297,6'. Tanpa pemisah ribuan, supaya mudah diedit lagi."""
    teks = f"{Decimal(nilai):f}"
    if "." in teks:
        teks = teks.rstrip("0").rstrip(".")
    return teks.replace(".", ",")


def tampil_kg(nilai):
    """320.50 jadi '320,5 kg', 1400 jadi '1.400 kg'."""
    if nilai is None:
        return "-"
    teks = f"{Decimal(str(nilai)):,.2f}".rstrip("0").rstrip(".")
    return teks.replace(",", "_").replace(".", ",").replace("_", ".") + " kg"


class DesimalID(DecimalField):
    """Isian berat. Menerima koma desimal dan titik ribuan, tampil dengan koma."""
    widget = TextInput()

    def __init__(self, *args, **kw):
        kw.setdefault("render_kw", {}).setdefault("inputmode", "decimal")
        super().__init__(*args, **kw)

    def process_formdata(self, valuelist):
        if not valuelist:
            return
        try:
            self.data = baca_desimal(valuelist[0])
        except ValueError:
            self.data = None
            raise ValueError("Isi dengan angka, contoh 297,6.")

    def _value(self):
        if self.raw_data:
            return self.raw_data[0]
        return format_desimal(self.data) if self.data is not None else ""


class BulatID(IntegerField):
    """Isian rupiah atau jumlah. Menerima 12.000 dan Rp12.000, tampil sebagai angka polos."""
    widget = TextInput()

    def __init__(self, *args, **kw):
        kw.setdefault("render_kw", {}).setdefault("inputmode", "numeric")
        super().__init__(*args, **kw)

    def process_formdata(self, valuelist):
        if not valuelist:
            return
        try:
            self.data = baca_bulat(valuelist[0])
        except ValueError:
            self.data = None
            raise ValueError("Isi dengan angka bulat, contoh 12.000.")
