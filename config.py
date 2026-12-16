import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Kunci rahasia untuk session dan CSRF. Isinya diambil dari file .env.
    SECRET_KEY = os.environ.get("SECRET_KEY", "kunci-sementara-untuk-lokal")
    # File database ada di folder instance/moela.db
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///moela.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False