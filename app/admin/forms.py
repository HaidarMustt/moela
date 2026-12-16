from flask_wtf import FlaskForm
from wtforms import IntegerField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class VerifikasiForm(FlaskForm):
    # Harga tiap setoran dibuat dinamis di template (nama input: harga-<id setoran>)
    process_cost_idr = IntegerField("Biaya proses (Rp)", validators=[Optional(), NumberRange(min=0)])
    submit = SubmitField("Verifikasi lot")


class BatalForm(FlaskForm):
    reason = StringField("Alasan", validators=[DataRequired("Tulis alasan pembatalan."), Length(max=300)])
    submit = SubmitField("Batalkan lot")