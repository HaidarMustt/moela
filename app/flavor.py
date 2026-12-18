"""Kamus tasting notes Moela.

Sumber: docs/tasting_notes_kopi_110_wcr_lexicon.xlsx, sudah diubah jadi
app/data/tasting_notes.json. Tiap catatan punya kolom "pakai":
  passport = boleh tampil ke konsumen
  cacat    = rasa cacat, cuma untuk catatan internal
  atribut  = bukan catatan rasa (rasa dasar, body, aftertaste)

Catatan rasa lot disimpan sebagai list, misalnya:
  [{"slug": "cherry", "pct": 40}, {"slug": "chocolate", "pct": 30}, {"slug": "brown_sugar", "pct": 30}]
"""
import json
from pathlib import Path

_FILE = Path(__file__).parent / "data" / "tasting_notes.json"

with open(_FILE, encoding="utf-8") as f:
    NOTES = {n["slug"]: n for n in json.load(f)}

PASSPORT_NOTES = {slug: n for slug, n in NOTES.items() if n["pakai"] == "passport"}


def choices():
    """Pilihan dropdown: (slug, label), diurutkan per kategori utama."""
    return [(slug, f'{n["tier1_id"]} · {n["id"]}') for slug, n in PASSPORT_NOTES.items()]


def validate_notes(notes):
    """Kembalikan list pesan galat. List kosong artinya catatan rasa valid."""
    errors = []
    if not 1 <= len(notes) <= 3:
        errors.append("Pilih 1 sampai 3 catatan rasa.")
    slugs = [n.get("slug") for n in notes]
    if len(slugs) != len(set(slugs)):
        errors.append("Catatan rasa tidak boleh dobel.")
    for slug in dict.fromkeys(slugs):  # dict.fromkeys membuang yang dobel
        if slug not in PASSPORT_NOTES:
            errors.append(f"Catatan rasa '{slug}' tidak ada di kamus atau tidak boleh tampil di Passport.")
    try:
        porsi = [int(n.get("pct", 0)) for n in notes]
    except (TypeError, ValueError):
        return errors + ["Porsi harus angka bulat."]
    if any(p <= 0 for p in porsi):
        errors.append("Porsi tiap catatan harus lebih dari 0.")
    if sum(porsi) != 100:
        errors.append(f"Total porsi harus 100, sekarang {sum(porsi)}.")
    return errors


def describe(notes):
    """Tambahkan label dan warna ke tiap catatan untuk ditampilkan."""
    hasil = []
    for n in notes:
        info = NOTES[n["slug"]]
        hasil.append({"slug": n["slug"], "pct": n["pct"], "id": info["id"], "en": info["en"], "hex": info["hex"]})
    return hasil


def lot_colors(notes):
    """Tiga warna foil dari catatan rasa, diurutkan dari porsi terbesar.
    Kalau catatannya kurang dari 3, warnanya diulang."""
    urut = sorted(notes, key=lambda n: n["pct"], reverse=True)
    warna = [NOTES[n["slug"]]["hex"] for n in urut]
    while len(warna) < 3:
        warna.append(warna[len(warna) % len(urut)])
    return warna[:3]
