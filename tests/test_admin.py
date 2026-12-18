from datetime import date

from app import services
from app.models import LotStatus, ProcessType

HARI = date(2026, 8, 3)


def masuk(client, username):
    client.post("/masuk", data={"username": username, "password": "rahasia"})


def test_admin_isi_harga_lalu_verifikasi_ceri(client, users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100}], HARI, users["kebun"])
    masuk(client, "admin")
    r = client.post(f"/admin/lot/{lot.code}/verifikasi", data={f"harga-{lot.receipts[0].id}": "11000"}, follow_redirects=True)
    assert lot.status == LotStatus.VERIFIED
    assert "Rp1.100.000" in r.get_data(as_text=True)


def test_verifikasi_ceri_tanpa_harga_ditolak(client, users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100}], HARI, users["kebun"])
    masuk(client, "admin")
    r = client.post(f"/admin/lot/{lot.code}/verifikasi", data={}, follow_redirects=True)
    assert lot.status == LotStatus.DRAFT
    assert "harga per kg" in r.get_data(as_text=True)


def test_verifikasi_proses_dengan_biaya(client, users, farm):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100,
                                        "price_per_kg_idr": 10000}], HARI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI, users["pasca"]).output_lot
    masuk(client, "admin")
    client.post(f"/admin/lot/{grn.code}/verifikasi", data={"process_cost_idr": "200000"})
    assert grn.status == LotStatus.VERIFIED
    assert services.lot_cost(grn) == 1200000


def test_staf_tidak_bisa_buka_halaman_admin(client, users):
    masuk(client, "kebun")
    assert client.get("/admin/verifikasi").status_code == 403
    assert client.get("/admin/lot").status_code == 403
