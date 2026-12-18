"""Tahap 10A: angka gaya Indonesia dan kerangka halaman internal."""
from decimal import Decimal

import pytest

from app import services
from app.angka import baca_bulat, baca_desimal, format_desimal, tampil_kg
from app.models import ProcessType
from tests.conftest import HARI_UJI


@pytest.mark.parametrize("teks,hasil", [
    ("297,6", "297.6"), ("297.6", "297.6"), ("1.250,5", "1250.5"), ("12.000", "12000"),
    ("1.250.000", "1250000"), ("0.500", "0.500"), ("0,5", "0.5"), ("Rp12.000", "12000"),
    ("Rp 12.000", "12000"), ("  40  ", "40"), ("100", "100"),
])
def test_baca_desimal(teks, hasil):
    assert baca_desimal(teks) == Decimal(hasil)


@pytest.mark.parametrize("teks", ["abc", "12,5kg", "1,2,3", "NaN", "Infinity", "--5"])
def test_baca_desimal_menolak_bukan_angka(teks):
    with pytest.raises(ValueError):
        baca_desimal(teks)


def test_kosong_jadi_none_dan_bulat_menolak_pecahan():
    assert baca_desimal("") is None and baca_bulat("  ") is None
    assert baca_bulat("12.000") == 12000
    with pytest.raises(ValueError):
        baca_bulat("12,5")


def test_tampilan_angka_gaya_indonesia():
    assert tampil_kg(Decimal("297.60")) == "297,6 kg"
    assert tampil_kg(Decimal("1400")) == "1.400 kg"
    assert tampil_kg(None) == "-"
    assert format_desimal(Decimal("320.50")) == "320,5" and format_desimal(Decimal("20.00")) == "20"


def masuk(client, nama):
    client.post("/masuk", data={"username": nama, "password": "rahasia"})


def test_form_terima_ceri_menerima_koma(users, farm, client, db):
    masuk(client, "kebun")
    r = client.post("/staf/terima-ceri", data={
        "harvest_date": HARI_UJI.isoformat(),
        "setoran-0-farm_id": farm.id, "setoran-0-quantity_kg": "297,6",
        "setoran-1-farm_id": farm.id, "setoran-1-quantity_kg": "1.250,4",
    })
    assert r.status_code == 302
    from app.models import Lot
    assert db.session.execute(db.select(Lot)).scalar_one().quantity_kg == Decimal("1548.00")


def test_input_berat_salah_ditolak_dengan_pesan(users, farm, client):
    masuk(client, "kebun")
    r = client.post("/staf/terima-ceri", data={
        "harvest_date": HARI_UJI.isoformat(), "setoran-0-farm_id": farm.id, "setoran-0-quantity_kg": "banyak"})
    assert r.status_code == 200 and "contoh 297,6" in r.get_data(as_text=True)


def test_admin_isi_harga_dengan_titik_ribuan(users, farm, client):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 10}],
                                      HARI_UJI, users["kebun"])
    masuk(client, "admin")
    r = client.post(f"/admin/lot/{ceri.code}/verifikasi", data={f"harga-{ceri.receipts[0].id}": "12.500"})
    assert r.status_code == 302 and ceri.receipts[0].price_per_kg_idr == 12500
    assert ceri.status.value == "VERIFIED"


def test_biaya_proses_menerima_format_rupiah(users, farm, client):
    from app.models import LotStatus
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 10,
                                        "price_per_kg_idr": 1}], HARI_UJI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 10, 2, HARI_UJI, users["pasca"]).output_lot
    masuk(client, "admin")
    r = client.post(f"/admin/lot/{grn.code}/verifikasi", data={"process_cost_idr": "Rp1.500.000"})
    assert r.status_code == 302 and grn.status == LotStatus.VERIFIED
    assert services.process_of(grn).process_cost_idr == 1500000


def test_halaman_internal_punya_menu_hp(users, client):
    masuk(client, "admin")
    html = client.get("/admin/").get_data(as_text=True)
    assert 'id="menu-utama"' in html and "offcanvas-lg" in html and 'data-bs-target="#menu-utama"' in html


# ---------- Tahap 10B ----------

def test_form_ceri_punya_baris_contoh_dan_total(users, farm, client):
    masuk(client, "kebun")
    html = client.get("/staf/terima-ceri").get_data(as_text=True)
    assert 'id="baris-baru"' in html and "setoran-__I__-quantity_kg" in html
    assert 'id="tambah-baris"' in html and 'id="total-berat"' in html
    assert html.count("data-hapus") >= 5  # 4 baris + contoh


def test_baris_setoran_boleh_loncat_nomor(users, farm, client, db):
    """Hapus baris di browser meninggalkan nomor yang tidak berurutan."""
    from app.models import Lot
    masuk(client, "kebun")
    r = client.post("/staf/terima-ceri", data={
        "harvest_date": HARI_UJI.isoformat(),
        "setoran-0-farm_id": farm.id, "setoran-0-quantity_kg": "10",
        "setoran-7-farm_id": farm.id, "setoran-7-quantity_kg": "5,5",
    })
    assert r.status_code == 302
    assert db.session.execute(db.select(Lot)).scalar_one().quantity_kg == Decimal("15.50")


def test_form_proses_membawa_data_untuk_hitung_langsung(kemasan, users, client):
    masuk(client, "roast")
    html = client.get("/staf/catat-proses").get_data(as_text=True)
    assert "data-proses" in html and 'id="hitung"' in html
    assert 'data-min="70"' in html and 'data-max="95"' in html


def lot_draft(users, farm):
    return services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 10,
                                        "price_per_kg_idr": 1}], HARI_UJI, users["kebun"])


def test_admin_detail_lot_punya_timeline_dan_zona_berbahaya(kemasan, client):
    masuk(client, "admin")
    html = client.get(f"/admin/lot/{kemasan.code}").get_data(as_text=True)
    assert 'aria-current="step"' in html and html.count("timeline-dot") >= 4
    assert "Zona berbahaya" in html and 'id="modal-batal"' in html
    assert "Ya, batalkan lot" in html


def test_batal_lewat_modal_admin_dan_lot_batal_tanpa_zona(users, farm, client):
    lot = lot_draft(users, farm)
    masuk(client, "admin")
    client.post(f"/admin/lot/{lot.code}/batal", data={"reason": "Salah catat"})
    assert lot.status.value == "CANCELLED"
    assert "Zona berbahaya" not in client.get(f"/admin/lot/{lot.code}").get_data(as_text=True)


def test_staf_alasan_kosong_membuka_lagi_modal(users, farm, client):
    lot = lot_draft(users, farm)
    masuk(client, "kebun")
    assert "Zona berbahaya" in client.get(f"/staf/lot/{lot.code}").get_data(as_text=True)
    r = client.post(f"/staf/lot/{lot.code}", data={"reason": ""})
    assert "data-tampil-awal" in r.get_data(as_text=True) and lot.status.value == "DRAFT"
    client.post(f"/staf/lot/{lot.code}", data={"reason": "Dobel catat"})
    assert lot.status.value == "CANCELLED"


def test_staf_lain_tidak_melihat_zona_berbahaya(users, farm, client):
    lot = lot_draft(users, farm)
    masuk(client, "pasca")
    assert "Zona berbahaya" not in client.get(f"/staf/lot/{lot.code}").get_data(as_text=True)
