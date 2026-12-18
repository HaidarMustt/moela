from flask import Flask, render_template
from flask_wtf.csrf import CSRFError

from config import pilih_config
from .extensions import csrf, db, limiter, login_manager, migrate


def create_app(config_class=None):
    """config_class: kelas atau objek konfigurasi. Kalau kosong, dipilih dari MOELA_ENV."""
    app = Flask(__name__)
    app.config.from_object(config_class if config_class is not None else pilih_config())

    if app.config["JUMLAH_PROXY"]:
        # Di balik proxy (PythonAnywhere, nginx), alamat IP asli ada di header X-Forwarded-For
        from werkzeug.middleware.proxy_fix import ProxyFix
        n = app.config["JUMLAH_PROXY"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n, x_host=n)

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

    @app.errorhandler(CSRFError)
    def csrf_kedaluwarsa(e):
        return render_template("errors/csrf.html"), 400

    @app.errorhandler(500)
    def galat_server(e):
        db.session.rollback()  # jangan tinggalkan transaksi setengah jalan
        return render_template("errors/500.html"), 500

    @app.errorhandler(429)
    def terlalu_sering(e):
        return render_template("errors/429.html"), 429

    @app.errorhandler(404)
    def tidak_ada(e):
        return render_template("errors/404.html"), 404

    return app
