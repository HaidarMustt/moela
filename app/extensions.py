from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()

@event.listens_for(Engine, "connect")
def _nyalakan_foreign_key(dbapi_connection, connection_record):
    # SQLite baru memeriksa foreign key kalau dinyalakan tiap kali tersambung.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
