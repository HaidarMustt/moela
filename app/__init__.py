from flask import Flask, render_template

from config import Config
from .extensions import csrf, db, limiter, login_manager, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)

    from . import models  # noqa: F401  supaya Flask-Migrate tahu semua tabel

    @login_manager.user_loader
    def load_user(user_id):
        # Dipanggil Flask-Login tiap request untuk mengambil pengguna yang sedang masuk
        return db.session.get(models.User, int(user_id))

    from .public import bp as public_bp
    from .auth import bp as auth_bp
    from .admin import bp as admin_bp
    from .staf import bp as staf_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(staf_bp, url_prefix="/staf")

    # Label status penanda, dipakai di halaman Admin dan Staf
    app.jinja_env.globals["LABEL_PENANDA"] = {"REPORTED": "Dilaporkan", "OPEN": "Terbuka",
                                              "RESOLVED": "Selesai", "REJECTED": "Ditolak"}

    @app.template_filter("rupiah")
    def rupiah(nilai):
        """Rp1.234.567. Pembulatan cuma terjadi di sini, saat ditampilkan."""
        if nilai is None:
            return "-"
        return "Rp" + f"{round(nilai):,}".replace(",", ".")

    @app.template_filter("kg")
    def kg(nilai):
        """320.50 jadi "320,5 kg", 1400 jadi "1.400 kg". Gaya angka Indonesia."""
        if nilai is None:
            return "-"
        teks = f"{float(nilai):,.2f}".rstrip("0").rstrip(".")
        return teks.replace(",", "_").replace(".", ",").replace("_", ".") + " kg"

    @app.template_filter("tgl")
    def tgl(nilai, lang="id"):
        """Tanggal dengan nama bulan sesuai bahasa, contoh 3 Agu 2026."""
        if not nilai:
            return "-"
        if isinstance(nilai, str):
            from datetime import date
            nilai = date.fromisoformat(nilai[:10])
        from .i18n import BULAN
        return f"{nilai.day} {BULAN[lang][nilai.month - 1]} {nilai.year}"

    @app.errorhandler(403)
    def dilarang(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(429)
    def terlalu_sering(e):
        return render_template("errors/429.html"), 429

    @app.errorhandler(404)
    def tidak_ada(e):
        return render_template("errors/404.html"), 404

    return app
