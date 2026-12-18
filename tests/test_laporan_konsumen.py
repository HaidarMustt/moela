"""Tahap 8: laporan data salah dari konsumen di halaman Passport."""
import pytest

from app import services
from app.models import FlagSection, FlagSource, FlagStatus, PassportFlag
from app.services import ServiceError
from tests.test_passport import masuk


@pytest.fixture
def terbit(kemasan, users):
    return services.publish_passport(kemasan, users["admin"]).passport


def lapor(client, passport, **data):
    isi = {"section": "ASAL", "report_note": "Ketinggiannya kelihatan salah", "lang": "id"} | data
    return client.post(f"/p/{passport.slug}/lapor", data=isi)


def semua_penanda(db):
    return db.session.execute(db.select(PassportFlag)).scalars().all()


def test_laporan_konsumen_tersimpan_tanpa_pelapor_dan_tidak_menyembunyikan(terbit, client, db):
    r = lapor(client, terbit)
    assert r.status_code == 302 and r.headers["Location"].endswith("#lapor")
    (flag,) = semua_penanda(db)
    assert flag.source == FlagSource.KONSUMEN and flag.reported_by is None
    assert flag.status == FlagStatus.REPORTED and flag.section == FlagSection.ASAL
    halaman = client.get(f"/p/{terbit.slug}").get_data(as_text=True)
    assert "Laporanmu akan diperiksa" in halaman
    assert "sedang diperiksa ulang" not in halaman


def test_jebakan_bot_tidak_menyimpan_apa_pun(terbit, client, db):
    r = lapor(client, terbit, website="http://spam.example")
    assert r.status_code == 302
    assert semua_penanda(db) == []


@pytest.mark.parametrize("catatan", ["", "   ", "x" * 501])
def test_catatan_kosong_atau_terlalu_panjang_ditolak(terbit, client, db, catatan):
    lapor(client, terbit, report_note=catatan)
    assert semua_penanda(db) == []


def test_bagian_tidak_dikenal_ditolak(terbit, client, db):
    lapor(client, terbit, section="BIAYA")
    assert semua_penanda(db) == []


def test_batas_lima_laporan_per_jam(terbit, client, db):
    for _ in range(5):
        assert lapor(client, terbit).status_code == 302
    assert lapor(client, terbit).status_code == 429
    assert len(semua_penanda(db)) == 5


def test_passport_belum_terbit_tidak_bisa_dilapor(kemasan, client, db):
    assert client.post(f"/p/{kemasan.code.lower()}/lapor", data={"section": "ASAL", "report_note": "x"}).status_code == 404
    assert semua_penanda(db) == []


def test_service_menolak_passport_belum_terbit(terbit, users, kemasan):
    from app.models import VersionStatus
    services.published_version(terbit).status = VersionStatus.ARCHIVED
    with pytest.raises(ServiceError, match="belum terbit"):
        services.report_public_flag(terbit, FlagSection.ASAL, "salah")


def test_pesan_terima_kasih_ikut_bahasa_inggris(terbit, client):
    r = lapor(client, terbit, lang="en")
    assert "lang=en" in r.headers["Location"]
    assert "Thank you" in client.get(r.headers["Location"]).get_data(as_text=True)


def test_admin_menyaring_dan_membuka_laporan_konsumen(terbit, users, client, db):
    lapor(client, terbit)
    services.report_flag(terbit, users["pasca"], FlagSection.PROFIL, "Catatan rasa tertukar")
    masuk(client, "admin")
    konsumen = client.get("/admin/penanda?asal=KONSUMEN").get_data(as_text=True)
    assert "oleh konsumen (tanpa akun)" in konsumen and "Catatan rasa tertukar" not in konsumen
    assert "Laporan penanda baru" in client.get("/admin/").get_data(as_text=True)

    flag = next(f for f in semua_penanda(db) if f.source == FlagSource.KONSUMEN)
    client.post(f"/admin/penanda/{flag.id}", data={"status": "OPEN", "note": "Benar, dicek ulang"})
    assert flag.status == FlagStatus.OPEN
    assert "sedang diperiksa ulang" in client.get(f"/p/{terbit.slug}").get_data(as_text=True)
