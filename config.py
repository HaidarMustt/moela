import os
from dotenv import load_dotenv

load_dotenv()

# Kunci cadangan khusus lokal. ProductionConfig menolaknya.
KUNCI_LOKAL = "kunci-sementara-untuk-lokal"


class Config:
    """Pengaturan untuk laptop. Aman dipakai lokal, jangan dipakai di server."""
    # Kunci rahasia untuk session dan CSRF. Isinya diambil dari file .env.
    SECRET_KEY = os.environ.get("SECRET_KEY", KUNCI_LOKAL)
    # File database ada di folder instance/moela.db
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///moela.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Cookie tidak boleh dibaca JavaScript dan tidak ikut dikirim dari situs lain
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # lokal memakai http

    # Jumlah proxy di depan aplikasi (0 = tanpa proxy). Dipakai ProxyFix supaya
    # alamat IP pengunjung terbaca benar, yang penting untuk batas permintaan.
    JUMLAH_PROXY = 0

    # Server demo: tampilkan akun contoh di halaman login dan izinkan `flask reset-demo`.
    # JANGAN aktifkan di server berisi data asli.
    DEMO_MODE = os.environ.get("DEMO_MODE", "").lower() in ("1", "true", "ya")

    # Batas percobaan login yang gagal, per alamat IP
    BATAS_LOGIN = "5 per minute; 20 per hour"


class ProductionConfig(Config):
    """Pengaturan untuk server. SECRET_KEY wajib diisi lewat environment."""
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True  # cookie cuma dikirim lewat HTTPS
    REMEMBER_COOKIE_SECURE = True
    JUMLAH_PROXY = int(os.environ.get("JUMLAH_PROXY", "1"))

    def __init__(self):
        kunci = os.environ.get("SECRET_KEY", "")
        if not kunci or kunci == KUNCI_LOKAL or len(kunci) < 32:
            raise RuntimeError(
                "SECRET_KEY belum diatur untuk produksi. Buat dengan: "
                'python -c "import secrets; print(secrets.token_hex(32))" '
                "lalu isi di environment server."
            )
        self.SECRET_KEY = kunci


def pilih_config():
    """MOELA_ENV=production memakai ProductionConfig, selain itu Config lokal."""
    if os.environ.get("MOELA_ENV", "").lower() == "production":
        return ProductionConfig()
    return Config()
