from datetime import date

from app import services


def masuk(client, username):
    client.post("/masuk", data={"username": username, "password": "rahasia"})


def test_terima_ceri_lewat_form(client, users, farm):
    masuk(client, "kebun")
    r = client.post("/staf/terima-ceri", data={
        "harvest_date": "2026-10-01",
        "setoran-0-farm_id": farm.id, "setoran-0-quantity_kg": "50.5",
        "setoran-1-farm_id": farm.id, "setoran-1-quantity_kg": "20",
        "setoran-2-farm_id": "0", "setoran-3-farm_id": "0",
    }, follow_redirects=True)
    halaman = r.get_data(as_text=True)
    assert "PAN-2026-001" in halaman
    assert "70,5 kg" in halaman


def test_staf_lain_tidak_bisa_buka_terima_ceri(client, users):
    masuk(client, "pasca")
    assert client.get("/staf/terima-ceri").status_code == 403


def test_admin_tidak_masuk_halaman_staf(client, users):
    masuk(client, "admin")
    assert client.get("/staf/").status_code == 403


def test_harga_setoran_tidak_tampil_ke_staf(client, users, farm):
    lot = services.create_cherry_lot(
        [{"farm_id": farm.id, "receive_date": date(2026, 8, 3), "quantity_kg": 100, "price_per_kg_idr": 12345}],
        date(2026, 8, 3), users["kebun"])
    masuk(client, "kebun")
    halaman = client.get(f"/staf/lot/{lot.code}").get_data(as_text=True)
    assert "12345" not in halaman and "12.345" not in halaman
