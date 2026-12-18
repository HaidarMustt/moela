from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()
# Batas jumlah permintaan per alamat IP. Tidak ada batas bawaan, dipasang per route.
limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")
login_manager.login_view = "auth.login"
login_manager.login_message = "Masuk dulu untuk membuka halaman itu."
login_manager.login_message_category = "warning"


@event.listens_for(Engine, "connect")
def _nyalakan_foreign_key(dbapi_connection, connection_record):
    # SQLite baru memeriksa foreign key kalau dinyalakan tiap kali tersambung.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
