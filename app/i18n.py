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
        "report_title": "Ada yang salah?",
        "report_intro": "Kalau ada data di Passport ini yang menurutmu keliru, beri tahu kami. Tim Moela memeriksanya dulu sebelum mengubah apa pun. Kami tidak meminta nama atau kontakmu.",
        "report_section": "Bagian yang salah",
        "sections": {"PROFIL": "Rasa dan produk", "ASAL": "Asal kebun", "PERJALANAN": "Perjalanan dan tanggal"},
        "report_note": "Apa yang salah?",
        "report_submit": "Kirim laporan",
        "report_thanks": "Terima kasih. Laporanmu akan diperiksa tim Moela.",
        "report_error": "Laporan belum terkirim. Tulis penjelasan singkat, maksimal 500 karakter.",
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
        "report_title": "Something wrong?",
        "report_intro": "If any data in this Passport looks wrong to you, let us know. The Moela team checks it before changing anything. We don't ask for your name or contact details.",
        "report_section": "Which section",
        "sections": {"PROFIL": "Taste and product", "ASAL": "Farm origin", "PERJALANAN": "Journey and dates"},
        "report_note": "What is wrong?",
        "report_submit": "Send report",
        "report_thanks": "Thank you. The Moela team will review your report.",
        "report_error": "Your report was not sent. Write a short explanation, at most 500 characters.",
    },
}


def teks(lang):
    return TEKS.get(lang, TEKS["id"])
