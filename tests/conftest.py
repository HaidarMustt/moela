import pytest

from app import create_app
from app.extensions import db as _db
from app.models import Division, Farm, Product, Role, User
from config import Config


class UjiConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"  # database sementara di memori
    WTF_CSRF_ENABLED = False


@pytest.fixture
def app():
    app = create_app(UjiConfig)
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