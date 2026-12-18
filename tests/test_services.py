from datetime import date
from decimal import Decimal

import pytest

from app import services
from app.models import LotStatus, LotType, ProcessStatus, ProcessType
from app.services import ServiceError

HARI = date(2026, 8, 3)


def lot_ceri(users, farm, *setoran):
    """Bantuan: buat lot ceri dari beberapa (kg, harga) lalu verifikasi."""
    receipts = [{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": kg, "price_per_kg_idr": harga}
                for kg, harga in setoran]
    lot = services.create_cherry_lot(receipts, HARI, users["kebun"])
    return services.verify_lot(lot, users["admin"])


# ---------- Kode dan berat ----------

def test_kode_lot_urut_per_jenis_dan_tahun(users, farm):
    a = lot_ceri(users, farm, (100, 10000))
    b = lot_ceri(users, farm, (50, 10000))
    assert (a.code, b.code) == ("PAN-2026-001", "PAN-2026-002")


def test_berat_lot_ceri_adalah_jumlah_setoran(users, farm):
    lot = lot_ceri(users, farm, (180, 12000), (140.5, 12500))
    assert lot.quantity_kg == Decimal("320.50")
    assert len(lot.receipts) == 2


def test_cuma_staf_perkebunan_yang_boleh_terima_ceri(users, farm):
    with pytest.raises(ServiceError):
        services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 10}], HARI, users["pasca"])


# ---------- Proses dan stok ----------

def test_lot_sumber_harus_verified(users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100}], HARI, users["kebun"])
    with pytest.raises(ServiceError, match="belum diverifikasi"):
        services.record_process(lot, ProcessType.PASCAPANEN, 50, 40, HARI, users["pasca"])


def test_jenis_lot_harus_cocok_dengan_proses(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    with pytest.raises(ServiceError):
        services.record_process(lot, ProcessType.ROASTING, 50, 40, HARI, users["roast"])


def test_divisi_staf_harus_cocok(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    with pytest.raises(ServiceError):
        services.record_process(lot, ProcessType.PASCAPANEN, 50, 40, HARI, users["roast"])


def test_stok_tersedia_berkurang_dan_tidak_bisa_lebih(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    services.record_process(lot, ProcessType.PASCAPANEN, 60, 20, HARI, users["pasca"])
    assert services.available_kg(lot) == Decimal("40.00")
    with pytest.raises(ServiceError, match="melebihi stok"):
        services.record_process(lot, ProcessType.PASCAPANEN, 41, 10, HARI, users["pasca"])


def test_output_tidak_boleh_lebih_dari_input(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    with pytest.raises(ServiceError, match="Output"):
        services.record_process(lot, ProcessType.PASCAPANEN, 50, 51, HARI, users["pasca"])


def test_proses_menghasilkan_lot_draft_dengan_kode_baru(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    p = services.record_process(lot, ProcessType.PASCAPANEN, 100, 18, HARI, users["pasca"], method="Natural")
    assert p.code == "PRC-2026-001"
    assert p.output_lot.code == "GRN-2026-001"
    assert p.output_lot.lot_type == LotType.GREEN_BEAN
    assert p.output_lot.status == LotStatus.DRAFT


# ---------- Verifikasi, ubah, batal ----------

def test_verifikasi_lot_proses_wajib_isi_biaya(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    hasil = services.record_process(lot, ProcessType.PASCAPANEN, 100, 18, HARI, users["pasca"]).output_lot
    with pytest.raises(ServiceError, match="biaya"):
        services.verify_lot(hasil, users["admin"])
    services.verify_lot(hasil, users["admin"], process_cost_idr=150000)
    assert hasil.status == LotStatus.VERIFIED


def test_staf_tidak_bisa_verifikasi(users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 10}], HARI, users["kebun"])
    with pytest.raises(ServiceError):
        services.verify_lot(lot, users["kebun"])


def test_lot_verified_tidak_bisa_diubah(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    assert services.can_edit(lot, users["admin"]) is False
    assert services.can_edit(lot, users["kebun"]) is False


def test_draft_cuma_bisa_diubah_pembuat_atau_admin(users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 10}], HARI, users["kebun"])
    assert services.can_edit(lot, users["kebun"]) is True
    assert services.can_edit(lot, users["admin"]) is True
    assert services.can_edit(lot, users["pasca"]) is False


def test_batal_lot_hasil_mengembalikan_stok_sumber(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    p = services.record_process(lot, ProcessType.PASCAPANEN, 70, 15, HARI, users["pasca"])
    services.cancel_lot(p.output_lot, users["pasca"], "Salah timbang")
    assert p.status == ProcessStatus.CANCELLED
    assert services.available_kg(lot) == Decimal("100.00")


def test_lot_verified_yang_sudah_dipakai_tidak_bisa_dibatalkan(users, farm):
    lot = lot_ceri(users, farm, (100, 10000))
    services.record_process(lot, ProcessType.PASCAPANEN, 10, 2, HARI, users["pasca"])
    with pytest.raises(ServiceError, match="dipakai"):
        services.cancel_lot(lot, users["admin"], "Coba batal")


# ---------- Telusur dan biaya ----------

def test_telusur_dan_biaya_sampai_kemasan(users, farm, product):
    ceri = lot_ceri(users, farm, (100, 10000))                       # biaya 1.000.000
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI, users["pasca"]).output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=200000)  # 1.200.000
    rst = services.record_process(grn, ProcessType.ROASTING, 10, 8, HARI, users["roast"]).output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=50000)   # 600.000 + 50.000
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, 8, 8, HARI, users["kemas"],
                                  product_id=product.id, package_count=32).output_lot
    services.verify_lot(pkg, users["admin"], process_cost_idr=64000)   # 650.000 + 64.000

    assert [x.lot_type for x in services.trace(pkg)] == [LotType.CHERRY, LotType.GREEN_BEAN, LotType.ROASTED_BEAN, LotType.PACKAGED]
    assert services.lot_cost(grn) == Decimal("1200000")
    assert services.lot_cost(rst) == Decimal("650000")
    assert services.lot_cost(pkg) == Decimal("714000")
    assert services.lot_cost(pkg) / pkg.package_count == Decimal("22312.5")  # HPP per kemasan


def test_pengemasan_butuh_produk_dan_jumlah_kemasan(users, farm):
    ceri = lot_ceri(users, farm, (100, 10000))
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI, users["pasca"]).output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=0)
    rst = services.record_process(grn, ProcessType.ROASTING, 10, 8, HARI, users["roast"]).output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=0)
    with pytest.raises(ServiceError, match="produk"):
        services.record_process(rst, ProcessType.PENGEMASAN, 8, 8, HARI, users["kemas"])




def test_verifikasi_ceri_wajib_ada_harga_setoran(users, farm):
    lot = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": 100}], HARI, users["kebun"])
    with pytest.raises(ServiceError, match="harga"):
        services.verify_lot(lot, users["admin"])
    assert lot.status == LotStatus.DRAFT
    services.verify_lot(lot, users["admin"], receipt_prices={lot.receipts[0].id: 11000})
    assert services.lot_cost(lot) == Decimal("1100000")
