from datetime import date

import pytest

from app import create_app, services
from app.extensions import db as _db, limiter
from app.models import Division, Farm, ProcessType, Product, Role, User
from config import Config


class UjiConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"  # database sementara di memori
    WTF_CSRF_ENABLED = False


@pytest.fixture
def app():
    app = create_app(UjiConfig)
    limiter.reset()  # hitungan batas permintaan tidak boleh terbawa dari tes sebelumnya
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def db(app):
    return _db


@pytest.fixture
def users(db):
    """Satu Admin dan satu Staf per divisi."""
    hasil = {}
    for nama, role, divisi in [("admin", Role.ADMIN, None), ("kebun", Role.STAF, Division.PERKEBUNAN),
                               ("pasca", Role.STAF, Division.PASCAPANEN), ("roast", Role.STAF, Division.ROASTING),
                               ("kemas", Role.STAF, Division.PENGEMASAN)]:
        u = User(username=nama, full_name=nama.title(), role=role, division=divisi)
        u.set_password("rahasia")
        db.session.add(u)
        hasil[nama] = u
    db.session.commit()
    return hasil


@pytest.fixture
def farm(db):
    f = Farm(name="Kebun Uji", farmer_name="Pak Uji", group_name="KT Uji", region="Bener Meriah, Aceh")
    db.session.add(f)
    db.session.commit()
    return f


@pytest.fixture
def product(db):
    p = Product(name="Uji 250 g", weight_g=250, flavor_notes=[{"slug": "cherry", "pct": 100}], price_idr=90000)
    db.session.add(p)
    db.session.commit()
    return p



@pytest.fixture
def client(app):
    return app.test_client()


HARI_UJI = date(2026, 8, 3)


@pytest.fixture
def kemasan(users, farm, product):
    """Rantai lengkap sampai lot kemasan VERIFIED."""
    ceri = services.create_cherry_lot([{"farm_id": farm.id, "receive_date": HARI_UJI, "quantity_kg": 100,
                                        "price_per_kg_idr": 12345, "varieties": "Abyssinia"}], HARI_UJI, users["kebun"])
    services.verify_lot(ceri, users["admin"])
    grn = services.record_process(ceri, ProcessType.PASCAPANEN, 100, 20, HARI_UJI, users["pasca"], method="Natural").output_lot
    services.verify_lot(grn, users["admin"], process_cost_idr=777777)
    rst = services.record_process(grn, ProcessType.ROASTING, 10, 8, HARI_UJI, users["roast"]).output_lot
    services.verify_lot(rst, users["admin"], process_cost_idr=55555)
    pkg = services.record_process(rst, ProcessType.PENGEMASAN, 8, 8, HARI_UJI, users["kemas"],
                                  product_id=product.id, package_count=32).output_lot
    services.verify_lot(pkg, users["admin"], process_cost_idr=66666)
    return pkg
