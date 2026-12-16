from flask import Flask

from config import Config
from  .extensions import csrf, db, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    from . import models  # noqa: F401  supaya Flask-Migrate tahu semua tabel

    from .public import bp as public_bp
    app.register_blueprint(public_bp)

    return app