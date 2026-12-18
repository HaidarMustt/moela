from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import AnyOf, DataRequired, Length

from app.services import BATAS_CATATAN


class LaporForm(FlaskForm):
    """Laporan konsumen dari halaman Passport. Sengaja tanpa nama, email, atau nomor HP."""
    # Pilihan ditulis di template supaya labelnya ikut bahasa halaman (ID/EN)
    section = StringField(validators=[AnyOf(["PROFIL", "ASAL", "PERJALANAN"])])
    report_note = TextAreaField(validators=[DataRequired(), Length(max=BATAS_CATATAN)])
    # Jebakan bot: disembunyikan dari manusia, jadi kalau terisi berarti yang mengisi program.
    website = StringField()
