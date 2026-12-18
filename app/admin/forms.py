from flask_wtf import FlaskForm
from wtforms import IntegerField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from app.angka import BulatID


class VerifikasiForm(FlaskForm):
    # Harga tiap setoran dibuat dinamis di template (nama input: harga-<id setoran>)
    process_cost_idr = BulatID("Biaya proses (Rp)", validators=[Optional(), NumberRange(min=0)])
    submit = SubmitField("Verifikasi lot")


class BatalForm(FlaskForm):
    reason = StringField("Alasan", validators=[DataRequired("Tulis alasan pembatalan."), Length(max=300)])
    submit = SubmitField("Batalkan lot")




# ---------- Data induk ----------
from wtforms import FieldList, Form, FormField, PasswordField, SelectField, TextAreaField  # noqa: E402
from wtforms.validators import ValidationError  # noqa: E402


class KebunForm(FlaskForm):
    name = StringField("Nama kebun", validators=[DataRequired("Isi nama kebun."), Length(max=100)])
    farmer_name = StringField("Nama petani", validators=[DataRequired("Isi nama petani."), Length(max=100)])
    group_name = StringField("Kelompok tani", validators=[Optional(), Length(max=100)])
    region = StringField("Wilayah", validators=[DataRequired("Isi wilayah."), Length(max=100)])
    altitude_min = IntegerField("Ketinggian terendah (mdpl)", validators=[Optional(), NumberRange(min=0, max=4000)])
    altitude_max = IntegerField("Ketinggian tertinggi (mdpl)", validators=[Optional(), NumberRange(min=0, max=4000)])
    varieties = StringField("Varietas", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Simpan kebun")

    def validate_altitude_max(self, field):
        if field.data is not None and self.altitude_min.data is not None and field.data < self.altitude_min.data:
            raise ValidationError("Ketinggian tertinggi tidak boleh lebih rendah dari terendah.")


class CatatanRasaForm(Form):
    slug = SelectField("Catatan rasa", validators=[Optional()])
    pct = IntegerField("Porsi (%)", validators=[Optional(), NumberRange(min=1, max=100)])


class ProdukForm(FlaskForm):
    name = StringField("Nama produk", validators=[DataRequired("Isi nama produk."), Length(max=100)])
    weight_g = IntegerField("Berat per kemasan (gram)", validators=[DataRequired("Isi berat."), NumberRange(min=1)])
    price_idr = BulatID("Harga jual (Rp)", validators=[Optional(), NumberRange(min=0)])
    description_id = TextAreaField("Deskripsi (Indonesia)", validators=[Optional(), Length(max=1000)])
    description_en = TextAreaField("Deskripsi (English)", validators=[Optional(), Length(max=1000)])
    notes = FieldList(FormField(CatatanRasaForm), min_entries=3, max_entries=3)
    submit = SubmitField("Simpan produk")


class PenggunaForm(FlaskForm):
    username = StringField("Nama pengguna", validators=[DataRequired("Isi nama pengguna."), Length(max=40)])
    full_name = StringField("Nama lengkap", validators=[DataRequired("Isi nama lengkap."), Length(max=100)])
    role = SelectField("Peran", choices=[("STAF", "Staf"), ("ADMIN", "Admin")])
    division = SelectField("Divisi", choices=[("", "Tanpa divisi (Admin)"), ("PERKEBUNAN", "Perkebunan"),
                                             ("PASCAPANEN", "Pascapanen"), ("ROASTING", "Roasting"),
                                             ("PENGEMASAN", "Pengemasan")], validators=[Optional()])
    password = PasswordField("Kata sandi", validators=[Optional(), Length(min=8, message="Minimal 8 karakter.")])
    submit = SubmitField("Simpan pengguna")


class AktifForm(FlaskForm):
    submit = SubmitField("Ubah status")



# ---------- Passport ----------
class TerbitForm(FlaskForm):
    change_note = TextAreaField("Catatan perubahan", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Terbitkan")


class KeputusanForm(FlaskForm):
    status = SelectField("Keputusan", choices=[("OPEN", "Buka (sembunyikan bagian ini)"), ("REJECTED", "Tolak"),
                                               ("RESOLVED", "Selesaikan")])
    note = StringField("Catatan", validators=[DataRequired("Tulis catatan keputusan."), Length(max=300)])
    submit = SubmitField("Simpan keputusan")
