"""Tahap 11: mode demo, reset data, dan akun contoh di halaman login."""
import pytest

from app import create_app
from app.demo import AKUN_DEMO, PASSWORD_DEMO
from app.models import Lot, LotStatus, Passport, PassportFlag, User
from tests.conftest import UjiConfig


@pytest.fixture
def app_demo():
    class Demo(UjiConfig):
        DEMO_MODE = True

    from app.extensions import db, limiter
    app = create_app(Demo)
    limiter.reset()
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_login_biasa_tidak_membocorkan_akun_demo(client):
    html = client.get("/masuk").get_data(as_text=True)
    assert "Akun demo" not in html and PASSWORD_DEMO not in html


def test_login_demo_menampilkan_akun(app_demo):
    html = app_demo.test_client().get("/masuk").get_data(as_text=True)
    assert "Akun demo" in html and PASSWORD_DEMO in html
    assert all(f"<code>{username}</code>" in html for username, _, _ in AKUN_DEMO)


def test_reset_demo_ditolak_di_luar_mode_demo(app):
    hasil = app.test_cli_runner().invoke(args=["reset-demo"])
    assert hasil.exit_code != 0 and "DEMO_MODE tidak aktif" in hasil.output
    from app.extensions import db
    assert db.session.query(User).count() == 0  # tidak ada yang disentuh


def test_reset_demo_mengisi_data_dan_aman_diulang(app_demo):
    from app.extensions import db
    runner = app_demo.test_cli_runner()
    for _ in range(2):
        hasil = runner.invoke(args=["reset-demo"])
        assert hasil.exit_code == 0, hasil.output
    assert db.session.query(User).count() == len(AKUN_DEMO)
    assert db.session.query(Passport).count() == 3
    assert db.session.query(PassportFlag).count() == 1
    drafts = db.session.execute(db.select(Lot).where(Lot.status == LotStatus.DRAFT)).scalars().all()
    assert len(drafts) == 2


def test_passport_demo_bisa_dibuka_dan_akun_demo_bisa_masuk(app_demo):
    app_demo.test_cli_runner().invoke(args=["reset-demo"])
    c = app_demo.test_client()
    for slug in ("pkg-2026-001", "pkg-2026-002", "pkg-2026-003"):
        r = c.get(f"/p/{slug}")
        assert r.status_code == 200
        for rahasia in ("150000", "128000", "Pak Hasan", "Rp"):
            assert rahasia not in r.get_data(as_text=True)
    assert c.post("/masuk", data={"username": "admin", "password": PASSWORD_DEMO}).status_code == 302
