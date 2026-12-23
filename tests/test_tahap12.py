"""Tahap 12: daftar lot tetap cepat dan mudah dicari walau lotnya sudah banyak."""
from datetime import date

import pytest
from sqlalchemy import event

from app import services
from app.models import LotStatus, ProcessType

HARI = date(2026, 8, 3)


def masuk(client, username):
    client.post("/masuk", data={"username": username, "password": "rahasia"})


def buat_ceri(users, farm, jumlah, kg=10):
    return [services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI, "quantity_kg": kg}],
                                       HARI, users["kebun"]) for _ in range(jumlah)]


@pytest.fixture
def hitung_query(db):
    """Menghitung berapa query SELECT yang dikirim ke database."""
    jumlah = []

    def catat(conn, cursor, statement, *args):
        if statement.lstrip().upper().startswith("SELECT"):
            jumlah.append(statement)

    event.listen(db.engine, "before_cursor_execute", catat)
    yield jumlah
    event.remove(db.engine, "before_cursor_execute", catat)


# ---------- Stok dalam satu query ----------

def test_stok_banyak_lot_sama_dengan_hitung_satu_per_satu(users, farm, kemasan):
    # Satu ceri dipakai sebagian, lalu prosesnya dibatalkan: stoknya harus kembali.
    ceri, sisa = buat_ceri(users, farm, 2, kg=50)
    for lot in (ceri, sisa):
        services.verify_lot(lot, users["admin"], receipt_prices={lot.receipts[0].id: 1000})
    batal = services.record_process(ceri, ProcessType.PASCAPANEN, 30, 6, HARI, users["pasca"]).output_lot
    services.record_process(ceri, ProcessType.PASCAPANEN, 15, 3, HARI, users["pasca"])
    services.cancel_lot(batal, users["pasca"], "Salah timbang")

    semua = services.daftar_lot(per_halaman=100).items
    stok = services.available_kg_many(semua)
    assert stok == {lot.id: services.available_kg(lot) for lot in semua}
    assert stok[ceri.id] == 35  # 50 - 15, proses 30 kg yang batal tidak dihitung
    assert stok[sisa.id] == 50


def test_stok_banyak_lot_cuma_satu_query(users, farm, hitung_query):
    buat_ceri(users, farm, 10)
    lots = services.daftar_lot().items  # dimuat ulang seperti di halaman sungguhan
    hitung_query.clear()
    services.available_kg_many(lots)
    assert len(hitung_query) == 1


def test_stok_daftar_kosong_tanpa_query(hitung_query):
    assert services.available_kg_many([]) == {}
    assert hitung_query == []


# ---------- Halaman dan pencarian ----------

def test_daftar_lot_dibagi_per_halaman(users, farm):
    buat_ceri(users, farm, 30)
    hal1 = services.daftar_lot()
    hal2 = services.daftar_lot(halaman=2)
    assert hal1.total == 30 and hal1.pages == 2
    assert len(hal1.items) == services.LOT_PER_HALAMAN and len(hal2.items) == 5
    assert hal1.items[0].id > hal1.items[-1].id  # terbaru dulu
    assert not {lot.id for lot in hal1.items} & {lot.id for lot in hal2.items}


def test_halaman_kelewat_jauh_kembali_ke_halaman_terakhir(users, farm):
    buat_ceri(users, farm, 30)
    assert services.daftar_lot(halaman=99).page == 2
    assert services.daftar_lot(halaman=0).page == 1
    assert services.daftar_lot(halaman=-5).page == 1


def test_daftar_kosong_tidak_error(db):
    hasil = services.daftar_lot(halaman=3)
    assert hasil.total == 0 and hasil.items == []


def test_cari_kode_lot_tidak_peka_huruf_besar(users, farm):
    lots = buat_ceri(users, farm, 12)
    hasil = services.daftar_lot(kode=" pan-2026-012 ")
    assert [lot.code for lot in hasil.items] == [lots[-1].code] == ["PAN-2026-012"]
    assert services.daftar_lot(kode="pan-2026-01").total == 3  # 010, 011, 012


def test_tanda_persen_di_pencarian_bukan_wildcard(users, farm):
    buat_ceri(users, farm, 3)
    assert services.daftar_lot(kode="%").total == 0
    assert services.daftar_lot(kode="PAN_2026").total == 0


def test_saringan_jenis_status_dan_kode_bisa_digabung(users, farm, kemasan):
    assert services.daftar_lot(jenis="PACKAGED").total == 1
    assert services.daftar_lot(jenis="CHERRY", kode="PKG").total == 0
    buat_ceri(users, farm, 2)  # DRAFT
    assert services.daftar_lot(jenis="CHERRY", status="DRAFT").total == 2
    assert services.daftar_lot(jenis="NGAWUR", status="NGAWUR").total == 6  # saringan aneh diabaikan


# ---------- Tampilan ----------

def test_halaman_admin_punya_navigasi_dan_membawa_saringan(client, users, farm):
    buat_ceri(users, farm, 30)
    masuk(client, "admin")
    html = client.get("/admin/lot?status=DRAFT").get_data(as_text=True)
    assert "Menampilkan 1–25 dari 30 lot" in html
    assert "hal=2" in html and "status=DRAFT" in html
    html2 = client.get("/admin/lot?status=DRAFT&hal=2").get_data(as_text=True)
    assert "Menampilkan 26–30 dari 30 lot" in html2
    assert "PAN-2026-001" in html2 and "PAN-2026-030" not in html2


def test_halaman_staf_bisa_cari_kode(client, users, farm):
    buat_ceri(users, farm, 3)
    masuk(client, "pasca")
    html = client.get("/staf/lot?kode=pan-2026-002").get_data(as_text=True)
    assert "PAN-2026-002" in html and "PAN-2026-001" not in html
    assert "Hapus saringan" in html


def test_nomor_halaman_aneh_tidak_bikin_error_di_admin(client, users):
    masuk(client, "admin")
    assert client.get("/admin/lot?hal=abc").status_code == 200


def test_nomor_halaman_aneh_tidak_bikin_error_di_staf(client, users):
    masuk(client, "kebun")
    assert client.get("/staf/lot?hal=999").status_code == 200


def test_lot_siap_diproses_tetap_menyaring_stok_habis(client, users, farm):
    habis, ada = buat_ceri(users, farm, 2, kg=10)
    for lot in (habis, ada):
        services.verify_lot(lot, users["admin"], receipt_prices={lot.receipts[0].id: 1000})
    services.record_process(habis, ProcessType.PASCAPANEN, 10, 2, HARI, users["pasca"])
    masuk(client, "pasca")
    html = client.get("/staf/").get_data(as_text=True)
    assert ada.code in html and habis.code not in html
    assert habis.status == LotStatus.VERIFIED
