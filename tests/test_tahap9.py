"""Tahap 9: perbaikan backend (kode lot, konfigurasi, error, batas login, validasi)."""
from datetime import timedelta
from decimal import Decimal

import pytest

import config as modul_config
from app import create_app, services
from app.models import Lot, LotType, ProcessType, hari_ini
from app.services import ServiceError
from config import Config, ProductionConfig
from tests.conftest import HARI_UJI, UjiConfig


# ---------- Kode lot ----------

def test_nomor_lot_dibandingkan_sebagai_angka(db, users):
    for nomor in (999, 1000):
        db.session.add(Lot(code=f"PAN-2026-{nomor}", lot_type=LotType.CHERRY, quantity_kg=Decimal("1"),
                           created_by=users["kebun"].id))
    db.session.commit()
    assert services.next_lot_code(LotType.CHERRY, 2026) == "PAN-2026-1001"


def test_kode_kembar_dicoba_ulang(users, farm, monkeypatch):
    kebun = users["kebun"]
    data = [{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 5, "price_per_kg_idr": 1}]
    services.create_cherry_lot(data, HARI_UJI, kebun)  # PAN-2026-001 sudah ada

    asli = services.next_lot_code
    panggilan = []

    def kode_basi(lot_type, year=None):
        panggilan.append(1)
        return "PAN-2026-001" if len(panggilan) == 1 else asli(lot_type, year)  # percobaan pertama bentrok

    monkeypatch.setattr(services, "next_lot_code", kode_basi)
    lot = services.create_cherry_lot(data, HARI_UJI, kebun)
    assert lot.code == "PAN-2026-002" and len(panggilan) == 2


def test_gagal_terus_jadi_pesan_ramah(users, farm, monkeypatch):
    kebun = users["kebun"]
    data = [{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 5, "price_per_kg_idr": 1}]
    services.create_cherry_lot(data, HARI_UJI, kebun)
    monkeypatch.setattr(services, "next_lot_code", lambda *a, **k: "PAN-2026-001")
    with pytest.raises(ServiceError, match="Coba simpan lagi"):
        services.create_cherry_lot(data, HARI_UJI, kebun)


# ---------- Tanggal ----------

def test_tanggal_masa_depan_ditolak(users, farm):
    besok = hari_ini() + timedelta(days=1)
    with pytest.raises(ServiceError, match="masa depan"):
        services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 5}], besok, users["kebun"])
    with pytest.raises(ServiceError, match="masa depan"):
        services.create_cherry_lot([{"farm_id": farm.id, "receive_date": besok, "quantity_kg": 5}], HARI_UJI, users["kebun"])


def test_proses_tidak_boleh_sebelum_lot_sumber(users, farm):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 50,
                                        "price_per_kg_idr": 1}], HARI_UJI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    with pytest.raises(ServiceError, match="sebelum lot sumber"):
        services.record_process(ceri, ProcessType.PASCAPANEN, 50, 10, HARI_UJI - timedelta(days=1), users["pasca"])
    with pytest.raises(ServiceError, match="masa depan"):
        services.record_process(ceri, ProcessType.PASCAPANEN, 50, 10, hari_ini() + timedelta(days=2), users["pasca"])


def test_hari_ini_mengikuti_wib():
    from app.models import now_wib
    assert hari_ini() == now_wib().date()


# ---------- Kemasan dan rendemen ----------

def test_jumlah_kemasan_harus_cocok_dengan_output(users, farm, product):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 100,
                                        "price_per_kg_idr": 1}], HARI_UJI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI_UJI, users["pasca"]).output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=0)
    rst = services.record_process(grn, ProcessType.ROASTING, 20, 16, HARI_UJI, users["roast"]).output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=0)
    # 1000 kemasan 250 g = 250 kg, padahal output 10 kg
    with pytest.raises(ServiceError, match="berat totalnya 250"):
        services.record_process(rst, ProcessType.PENGEMASAN, 10, 10, HARI_UJI, users["kemas"],
                                product_id=product.id, package_count=1000)
    # 40 kemasan = 10 kg tepat
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, 10, 10, HARI_UJI, users["kemas"],
                                  product_id=product.id, package_count=40)
    assert pkg.output_lot.package_count == 40


def test_peringatan_rendemen_cuma_di_luar_rentang_lazim():
    assert services.rendemen_warning(ProcessType.PASCAPANEN, 100, 20) is None
    assert services.rendemen_warning(ProcessType.ROASTING, 10, 8) is None
    teks = services.rendemen_warning(ProcessType.PASCAPANEN, 100, 90)
    assert "90,0%" in teks
    assert services.rendemen_warning(ProcessType.ROASTING, 10, 3) is not None


def test_peringatan_rendemen_tampil_di_admin(users, farm, client):
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 100,
                                        "price_per_kg_idr": 1}], HARI_UJI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 90, HARI_UJI, users["pasca"]).output_lot
    client.post("/masuk", data={"username": "admin", "password": "rahasia"})
    assert "Rendemen 90,0% tidak biasa" in client.get(f"/admin/lot/{grn.code}").get_data(as_text=True)
    assert "Cek rendemen" in client.get("/admin/verifikasi").get_data(as_text=True)


# ---------- Konfigurasi ----------

def test_production_config_wajib_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        ProductionConfig()
    monkeypatch.setenv("SECRET_KEY", modul_config.KUNCI_LOKAL)
    with pytest.raises(RuntimeError):
        ProductionConfig()
    monkeypatch.setenv("SECRET_KEY", "pendek")
    with pytest.raises(RuntimeError):
        ProductionConfig()


def test_production_config_cookie_aman(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "k" * 40)
    c = ProductionConfig()
    assert c.SECRET_KEY == "k" * 40 and not c.DEBUG
    assert c.SESSION_COOKIE_SECURE and c.REMEMBER_COOKIE_SECURE and c.SESSION_COOKIE_HTTPONLY
    assert c.SESSION_COOKIE_SAMESITE == "Lax"


def test_pilih_config_dari_environment(monkeypatch):
    monkeypatch.delenv("MOELA_ENV", raising=False)
    assert type(modul_config.pilih_config()) is Config
    monkeypatch.setenv("MOELA_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        modul_config.pilih_config()


def test_proxyfix_membaca_ip_asli():
    class DiBalikProxy(UjiConfig):
        JUMLAH_PROXY = 1

    app = create_app(DiBalikProxy)

    @app.route("/ip")
    def ip():
        from flask import request
        return request.remote_addr

    r = app.test_client().get("/ip", headers={"X-Forwarded-For": "203.0.113.9"})
    assert r.get_data(as_text=True) == "203.0.113.9"


# ---------- Error dan login ----------

def test_halaman_500_ramah_dan_database_dibersihkan():
    class TanpaPropagasi(UjiConfig):
        PROPAGATE_EXCEPTIONS = False

    app = create_app(TanpaPropagasi)

    @app.route("/rusak")
    def rusak():
        raise ValueError("sengaja")

    r = app.test_client().get("/rusak")
    assert r.status_code == 500 and "Ada yang tidak beres" in r.get_data(as_text=True)
    assert "sengaja" not in r.get_data(as_text=True)


def test_csrf_salah_menampilkan_halaman_ramah():
    class DenganCsrf(UjiConfig):
        WTF_CSRF_ENABLED = True

    r = create_app(DenganCsrf).test_client().post("/masuk", data={"username": "a", "password": "b"})
    assert r.status_code == 400 and "terlalu lama terbuka" in r.get_data(as_text=True)


def test_login_dibatasi_setelah_lima_kali_gagal(users, client):
    salah = {"username": "admin", "password": "salah"}
    for _ in range(5):
        assert client.post("/masuk", data=salah).status_code == 200
    assert client.post("/masuk", data=salah).status_code == 429
    # Orang yang sedang diblokir tidak bisa masuk walau sandinya benar
    assert client.post("/masuk", data={"username": "admin", "password": "rahasia"}).status_code == 429


def test_login_berhasil_tidak_menghabiskan_jatah(users, client):
    for _ in range(8):
        r = client.post("/masuk", data={"username": "admin", "password": "rahasia"})
        assert r.status_code == 302
        client.post("/keluar")
