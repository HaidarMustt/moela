"""Model database Moela (9 tabel).

Aturan umum:
- Berat pakai Numeric(10, 2) dalam kg.
- Status pakai Enum, jadi isinya cuma boleh salah satu pilihan.
- Waktu disimpan dalam zona Asia/Jakarta (WIB, UTC+7).
"""
import enum
from datetime import datetime, timedelta, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

WIB = timezone(timedelta(hours=7), "WIB")


def now_wib():
    return datetime.now(WIB)


def hari_ini():
    """Tanggal hari ini menurut WIB, apa pun zona waktu server."""
    return now_wib().date()


# ---------- Pilihan status dan jenis ----------

class Role(enum.Enum):
    ADMIN = "ADMIN"
    STAF = "STAF"


class Division(enum.Enum):
    PERKEBUNAN = "PERKEBUNAN"
    PASCAPANEN = "PASCAPANEN"
    ROASTING = "ROASTING"
    PENGEMASAN = "PENGEMASAN"


class LotType(enum.Enum):
    CHERRY = "CHERRY"
    GREEN_BEAN = "GREEN_BEAN"
    ROASTED_BEAN = "ROASTED_BEAN"
    PACKAGED = "PACKAGED"


class LotStatus(enum.Enum):
    DRAFT = "DRAFT"
    VERIFIED = "VERIFIED"
    CANCELLED = "CANCELLED"


class ProcessType(enum.Enum):
    PASCAPANEN = "PASCAPANEN"
    ROASTING = "ROASTING"
    PENGEMASAN = "PENGEMASAN"


class ProcessStatus(enum.Enum):
    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"


class VersionStatus(enum.Enum):
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class FlagSection(enum.Enum):
    PROFIL = "PROFIL"
    ASAL = "ASAL"
    PERJALANAN = "PERJALANAN"


class FlagSource(enum.Enum):
    STAF = "STAF"  # dilaporkan Staf yang sudah masuk
    KONSUMEN = "KONSUMEN"  # dilaporkan pengunjung halaman Passport, tanpa akun


class FlagStatus(enum.Enum):
    REPORTED = "REPORTED"
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"


# ---------- Tabel ----------

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(Role), nullable=False)
    division = db.Column(db.Enum(Division))  # kosong untuk Admin
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Farm(db.Model):
    __tablename__ = "farms"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)  # nama kebun
    farmer_name = db.Column(db.String(100), nullable=False)
    group_name = db.Column(db.String(100))  # kelompok tani
    region = db.Column(db.String(100), nullable=False)
    altitude_min = db.Column(db.Integer)
    altitude_max = db.Column(db.Integer)
    varieties = db.Column(db.String(200))
    # Sengaja tidak ada kolom NIK atau nomor HP petani.


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    weight_g = db.Column(db.Integer, nullable=False)
    description_id = db.Column(db.Text)
    description_en = db.Column(db.Text)
    flavor_notes = db.Column(db.JSON, nullable=False, default=list)  # dicek pakai flavor.validate_notes()
    price_idr = db.Column(db.Integer)  # RAHASIA: cuma untuk Admin


class Lot(db.Model):
    __tablename__ = "lots"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)  # PAN-2026-001, GRN-..., RST-..., PKG-...
    lot_type = db.Column(db.Enum(LotType), nullable=False)
    status = db.Column(db.Enum(LotStatus), nullable=False, default=LotStatus.DRAFT)
    quantity_kg = db.Column(db.Numeric(10, 2), nullable=False)
    package_count = db.Column(db.Integer)  # cuma untuk lot PACKAGED
    harvest_date = db.Column(db.Date)  # cuma untuk lot CHERRY
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    verified_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)
    updated_at = db.Column(db.DateTime(timezone=True), onupdate=now_wib)
    verified_at = db.Column(db.DateTime(timezone=True))
    cancel_reason = db.Column(db.Text)

    product = db.relationship("Product")
    creator = db.relationship("User", foreign_keys=[created_by])
    verifier = db.relationship("User", foreign_keys=[verified_by])
    receipts = db.relationship("CherryReceipt", back_populates="lot")

    def __repr__(self):
        return f"<Lot {self.code}>"


class CherryReceipt(db.Model):
    __tablename__ = "cherry_receipts"
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey("lots.id"), nullable=False)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id"), nullable=False)
    receive_date = db.Column(db.Date, nullable=False)
    quantity_kg = db.Column(db.Numeric(10, 2), nullable=False)
    price_per_kg_idr = db.Column(db.Integer)  # RAHASIA: cuma untuk Admin
    varieties = db.Column(db.String(200))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)

    lot = db.relationship("Lot", back_populates="receipts")
    farm = db.relationship("Farm")


class Process(db.Model):
    __tablename__ = "processes"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)  # PRC-2026-001
    process_type = db.Column(db.Enum(ProcessType), nullable=False)
    method = db.Column(db.String(50))  # Natural, Washed, Honey, Medium roast, ...
    source_lot_id = db.Column(db.Integer, db.ForeignKey("lots.id"), nullable=False)
    output_lot_id = db.Column(db.Integer, db.ForeignKey("lots.id"), unique=True, nullable=False)
    input_kg = db.Column(db.Numeric(10, 2), nullable=False)
    output_kg = db.Column(db.Numeric(10, 2), nullable=False)
    process_date = db.Column(db.Date, nullable=False)
    notes = db.Column(db.Text)
    status = db.Column(db.Enum(ProcessStatus), nullable=False, default=ProcessStatus.ACTIVE)
    process_cost_idr = db.Column(db.Integer)  # RAHASIA: diisi Admin saat verifikasi
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    cancelled_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)
    cancelled_at = db.Column(db.DateTime(timezone=True))
    cancel_reason = db.Column(db.Text)

    source_lot = db.relationship("Lot", foreign_keys=[source_lot_id])
    output_lot = db.relationship("Lot", foreign_keys=[output_lot_id])


class Passport(db.Model):
    __tablename__ = "passports"
    id = db.Column(db.Integer, primary_key=True)
    lot_id = db.Column(db.Integer, db.ForeignKey("lots.id"), unique=True, nullable=False)
    slug = db.Column(db.String(40), unique=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)

    lot = db.relationship("Lot")
    versions = db.relationship("PassportVersion", back_populates="passport", order_by="PassportVersion.version_no")
    flags = db.relationship("PassportFlag", back_populates="passport")


class PassportVersion(db.Model):
    __tablename__ = "passport_versions"
    __table_args__ = (db.UniqueConstraint("passport_id", "version_no"),)
    id = db.Column(db.Integer, primary_key=True)
    passport_id = db.Column(db.Integer, db.ForeignKey("passports.id"), nullable=False)
    version_no = db.Column(db.Integer, nullable=False)
    status = db.Column(db.Enum(VersionStatus), nullable=False, default=VersionStatus.PUBLISHED)
    snapshot_json = db.Column(db.JSON, nullable=False)  # TIDAK BOLEH berisi data biaya
    change_note = db.Column(db.Text)
    published_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    published_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)

    passport = db.relationship("Passport", back_populates="versions")


class PassportFlag(db.Model):
    __tablename__ = "passport_flags"
    id = db.Column(db.Integer, primary_key=True)
    passport_id = db.Column(db.Integer, db.ForeignKey("passports.id"), nullable=False)
    section = db.Column(db.Enum(FlagSection), nullable=False)
    status = db.Column(db.Enum(FlagStatus), nullable=False, default=FlagStatus.REPORTED)
    report_note = db.Column(db.Text, nullable=False)
    source = db.Column(db.Enum(FlagSource), nullable=False, default=FlagSource.STAF)
    # Kosong untuk laporan konsumen. Data pribadi konsumen (nama, email, IP) tidak disimpan.
    reported_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reported_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now_wib)
    decided_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    decided_at = db.Column(db.DateTime(timezone=True))
    decision_note = db.Column(db.Text)

    passport = db.relationship("Passport", back_populates="flags")
    reporter = db.relationship("User", foreign_keys=[reported_by])
    