import pytest

from app import services
from app.models import Division, Product, Role, User
from app.services import ServiceError


def masuk(client, username):
    client.post("/masuk", data={"username": username, "password": "rahasia"})


def test_produk_dengan_catatan_rasa_valid(users, db):
    p = Product(name="Uji", weight_g=250)
    services.save_product(p, [{"slug": "lime", "pct": 60}, {"slug": "jasmine", "pct": 40}], users["admin"])
    assert p.id is not None


def test_produk_tolak_catatan_cacat_dan_total_salah(users, db):
    with pytest.raises(ServiceError):
        services.save_product(Product(name="Uji", weight_g=250), [{"slug": "burnt", "pct": 100}], users["admin"])
    with pytest.raises(ServiceError, match="100"):
        services.save_product(Product(name="Uji", weight_g=250), [{"slug": "lime", "pct": 50}], users["admin"])


def test_staf_wajib_punya_divisi_dan_username_unik(users, db):
    with pytest.raises(ServiceError, match="divisi"):
        services.save_user(User(username="baru", full_name="Baru", role=Role.STAF), users["admin"], password="rahasia123")
    with pytest.raises(ServiceError, match="dipakai"):
        services.save_user(User(username="kebun", full_name="Kembar", role=Role.STAF, division=Division.ROASTING),
                           users["admin"], password="rahasia123")


def test_tidak_bisa_nonaktifkan_diri_sendiri(users):
    with pytest.raises(ServiceError):
        services.set_user_active(users["admin"], users["admin"], False)


def test_akun_nonaktif_tidak_bisa_masuk(client, users):
    services.set_user_active(users["kebun"], users["admin"], False)
    r = client.post("/masuk", data={"username": "kebun", "password": "rahasia"})
    assert r.status_code == 200  # tetap di halaman Masuk, tidak dialihkan


def test_tambah_produk_lewat_form(client, users, db):
    masuk(client, "admin")
    client.post("/admin/produk/baru", data={
        "name": "Uji Form", "weight_g": "250", "price_idr": "90000",
        "notes-0-slug": "cherry", "notes-0-pct": "70", "notes-1-slug": "honey", "notes-1-pct": "30", "notes-2-slug": "",
    })
    p = db.session.execute(db.select(Product).filter_by(name="Uji Form")).scalar_one()
    assert p.flavor_notes == [{"slug": "cherry", "pct": 70}, {"slug": "honey", "pct": 30}]


def test_halaman_data_induk_cuma_admin(client, users):
    masuk(client, "kebun")
    for url in ("/admin/kebun", "/admin/produk", "/admin/pengguna"):
        assert client.get(url).status_code == 403
