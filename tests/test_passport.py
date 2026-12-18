from datetime import date

import pytest

from app import services
from app.models import FlagSection, FlagStatus, ProcessType, VersionStatus
from app.services import ServiceError

HARI = date(2026, 8, 3)


def masuk(client, username):
    client.post("/masuk", data={"username": username, "password": "rahasia"})


@pytest.fixture
def kemasan(users, farm, product):
    """Rantai lengkap sampai lot kemasan VERIFIED."""
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100,
                                        "price_per_kg_idr": 12345, "varieties": "Abyssinia"}], HARI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI, users["pasca"], method="Natural").output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=777777)
    rst = services.record_process(grn, ProcessType.ROASTING, 10, 8, HARI, users["roast"]).output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=55555)
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, 8, 8, HARI, users["kemas"],
                                  product_id=product.id, package_count=32).output_lot
    services.verify_lot(pkg, users["admin"], process_cost_idr=66666)
    return pkg


def test_snapshot_tanpa_biaya_dan_nama_petani(kemasan, farm):
    s = services.build_snapshot(kemasan)
    teks = str(s)
    for rahasia in ("12345", "777777", "55555", "66666", "90000", farm.farmer_name):
        assert rahasia not in teks
    assert s["origin"]["farmer_count"] == 1
    assert [j["stage"] for j in s["journey"]] == ["CHERRY", "GREEN_BEAN", "ROASTED_BEAN", "PACKAGED"]


def test_cuma_lot_kemasan_verified_yang_bisa_terbit(users, farm):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 10,
                                        "price_per_kg_idr": 1}], HARI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    with pytest.raises(ServiceError, match="kemasan"):
        services.publish_passport(ceri, users["admin"])


def test_versi_baru_wajib_catatan_dan_cuma_satu_yang_terbit(kemasan, users):
    v1 = services.publish_passport(kemasan, users["admin"])
    with pytest.raises(ServiceError, match="catatan"):
        services.publish_passport(kemasan, users["admin"])
    v2 = services.publish_passport(kemasan, users["admin"], "Perbaiki ketinggian")
    assert v1.status == VersionStatus.ARCHIVED and v2.status == VersionStatus.PUBLISHED
    assert v2.version_no == 2


def test_penanda_open_menyembunyikan_bagian_lalu_selesai_di_versi_baru(kemasan, users, client):
    v1 = services.publish_passport(kemasan, users["admin"])
    flag = services.report_flag(v1.passport, users["pasca"], FlagSection.ASAL, "Ketinggian salah")
    services.decide_flag(flag, users["admin"], FlagStatus.OPEN, "Benar, dicek")
    halaman = client.get(f"/p/{v1.passport.slug}").get_data(as_text=True)
    assert "sedang diperiksa ulang" in halaman

    services.publish_passport(kemasan, users["admin"], "Ketinggian diperbaiki")
    assert flag.status == FlagStatus.RESOLVED
    assert "sedang diperiksa ulang" not in client.get(f"/p/{v1.passport.slug}").get_data(as_text=True)


def test_halaman_passport_publik_dua_bahasa_tanpa_biaya(kemasan, users, client):
    v = services.publish_passport(kemasan, users["admin"])
    id_ = client.get(f"/p/{v.passport.slug}").get_data(as_text=True)
    en = client.get(f"/p/{v.passport.slug}?lang=en").get_data(as_text=True)
    assert "Rekam batch terverifikasi" in id_ and "Verified batch record" in en
    for rahasia in ("12345", "777777", "Rp"):
        assert rahasia not in id_


def test_cari_kode_dan_qr(kemasan, users, client):
    services.publish_passport(kemasan, users["admin"])
    r = client.get(f"/cari?kode={kemasan.code}")
    assert r.status_code == 302 and f"/p/{kemasan.code.lower()}" in r.headers["Location"]
    qr = client.get(f"/p/{kemasan.code.lower()}/qr.png")
    assert qr.status_code == 200 and qr.mimetype == "image/png"


def test_passport_belum_terbit_404(kemasan, client):
    assert client.get(f"/p/{kemasan.code.lower()}").status_code == 404

def test_halaman_passport_admin_cuma_untuk_admin(kemasan, client):
    assert client.get("/admin/passport").status_code == 302  # belum masuk, diarahkan ke login
    masuk(client, "pasca")
    assert client.get("/admin/passport").status_code == 403
    assert client.get(f"/admin/passport/{kemasan.code}").status_code == 403


def test_passport_punya_meta_pratinjau_dan_bahasa(kemasan, users, client):
    v = services.publish_passport(kemasan, users["admin"])
    en = client.get(f"/p/{v.passport.slug}?lang=en").get_data(as_text=True)
    assert '<html lang="en">' in en
    assert 'property="og:title"' in en and kemasan.code in en
