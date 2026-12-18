from flask_wtf import FlaskForm
from wtforms import (DateField, DecimalField, FieldList, Form, FormField, IntegerField, SelectField,
                     StringField, SubmitField, TextAreaField)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional

from app.models import hari_ini

METODE = {
    "PASCAPANEN": ["Natural", "Washed", "Honey", "Giling basah", "Anaerob"],
    "ROASTING": ["Light roast", "Medium roast", "Medium-dark roast", "Dark roast"],
    "PENGEMASAN": ["Kemasan valve 250 g"],
}


class SetoranForm(Form):
    """Satu baris setoran petani. Pakai Form biasa (bukan FlaskForm) karena dia
    ditaruh di dalam form lain, dan token CSRF cukup satu di form induknya."""
    farm_id = SelectField("Kebun", coerce=int, validators=[Optional()])
    quantity_kg = DecimalField("Berat (kg)", places=2, validators=[Optional(), NumberRange(min=0.01)])
    varieties = StringField("Varietas", validators=[Optional(), Length(max=200)])


class TerimaCeriForm(FlaskForm):
    harvest_date = DateField("Tanggal terima", default=hari_ini, validators=[DataRequired("Isi tanggal.")])
    setoran = FieldList(FormField(SetoranForm), min_entries=4)
    submit = SubmitField("Simpan sebagai DRAFT")


class CatatProsesForm(FlaskForm):
    source_lot_id = SelectField("Lot sumber", coerce=int, validators=[InputRequired("Pilih lot sumber.")])
    method = SelectField("Metode", validators=[DataRequired()])
    input_kg = DecimalField("Input (kg)", places=2, validators=[InputRequired("Isi berat input."), NumberRange(min=0.01)])
    output_kg = DecimalField("Output (kg)", places=2, validators=[InputRequired("Isi berat output."), NumberRange(min=0.01)])
    process_date = DateField("Tanggal proses", default=hari_ini, validators=[DataRequired()])
    product_id = SelectField("Produk", coerce=int, validators=[Optional()])  # cuma pengemasan
    package_count = IntegerField("Jumlah kemasan", validators=[Optional(), NumberRange(min=1)])  # cuma pengemasan
    notes = TextAreaField("Catatan", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Simpan sebagai DRAFT")


class BatalForm(FlaskForm):
    reason = StringField("Alasan", validators=[DataRequired("Tulis alasan pembatalan."), Length(max=300)])
    submit = SubmitField("Batalkan lot")




class PenandaForm(FlaskForm):
    passport_id = SelectField("Passport", coerce=int, validators=[InputRequired("Pilih Passport.")])
    section = SelectField("Bagian yang salah", choices=[("PROFIL", "Profil rasa dan produk"), ("ASAL", "Asal kebun"),
                                                        ("PERJALANAN", "Perjalanan dan tanggal")])
    report_note = TextAreaField("Apa yang salah?", validators=[DataRequired("Jelaskan apa yang salah."), Length(max=500)])
    submit = SubmitField("Kirim penanda")
