"""Teks Passport untuk konsumen dalam bahasa Indonesia dan Inggris.
Template Passport mengambil semua teks dari sini, tidak ditulis langsung."""

BULAN = {
    "id": ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}

TEKS = {
    "id": {
        "verified": "Rekam batch terverifikasi",
        "colors": "Warna lot ini",
        "color_note": "Warna di kemasan dan halaman ini dibuat dari catatan rasa lot. Setiap lot tampil berbeda.",
        "rank": ["Paling terasa", "Rasa kedua", "Rasa ketiga"],
        "origin": "Asal",
        "groups": "Kelompok tani",
        "farmers": "petani mitra",
        "altitude": "Ketinggian",
        "varieties": "Varietas",
        "harvest": "Dipanen",
        "journey": "Perjalanan",
        "stages": {"CHERRY": "Panen dan terima ceri", "GREEN_BEAN": "Pascapanen", "ROASTED_BEAN": "Roasting", "PACKAGED": "Dikemas"},
        "packs": "kemasan",
        "codes": "Kode lot",
        "version": "Passport versi",
        "published": "terbit",
        "flag_title": "Bagian ini sedang diperiksa ulang",
        "flag_body": "Kami menemukan data yang perlu dicek. Detailnya disembunyikan sampai pemeriksaan selesai.",
        "search": "Cari Passport lain",
        "footer": "Data diperiksa sebelum terbit. Biaya dan data pribadi petani tidak ditampilkan.",
    },
    "en": {
        "verified": "Verified batch record",
        "colors": "This lot's colours",
        "color_note": "The colours on the bag and this page come from the lot's tasting notes. Every lot looks different.",
        "rank": ["Strongest", "Second note", "Third note"],
        "origin": "Origin",
        "groups": "Farmer groups",
        "farmers": "partner farmers",
        "altitude": "Altitude",
        "varieties": "Varieties",
        "harvest": "Harvested",
        "journey": "Journey",
        "stages": {"CHERRY": "Harvest and cherry intake", "GREEN_BEAN": "Post-harvest", "ROASTED_BEAN": "Roasting", "PACKAGED": "Packed"},
        "packs": "bags",
        "codes": "Lot codes",
        "version": "Passport version",
        "published": "published",
        "flag_title": "This section is being re-checked",
        "flag_body": "We found data that needs checking. The details are hidden until the check is done.",
        "search": "Find another Passport",
        "footer": "Data is checked before publishing. Costs and farmers' personal data are never shown.",
    },
}


def teks(lang):
    return TEKS.get(lang, TEKS["id"])
