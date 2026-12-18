from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db, limiter
from app.models import Role, User
from . import bp
from .forms import LoginForm


def halaman_awal(user):
    """Admin ke ruang Admin, Staf ke ruang Staf."""
    return url_for("admin.index") if user.role == Role.ADMIN else url_for("staf.index")


@bp.route("/masuk", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["BATAS_LOGIN"], methods=["POST"],
               deduct_when=lambda respons: respons.status_code == 200)  # cuma percobaan gagal yang dihitung
def login():
    if current_user.is_authenticated:
        return redirect(halaman_awal(current_user))

    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.execute(db.select(User).filter_by(username=form.username.data.strip())).scalar_one_or_none()
        # Pesan dibuat sama untuk username salah dan password salah, supaya orang
        # luar tidak bisa menebak username mana yang ada.
        if user is None or not user.check_password(form.password.data):
            flash("Nama pengguna atau kata sandi salah.", "danger")
        elif not user.is_active:
            flash("Akun ini sudah dinonaktifkan. Hubungi Admin.", "danger")
        else:
            login_user(user, remember=form.remember.data)
            tujuan = request.args.get("next")
            # Cuma ikuti "next" kalau alamatnya di dalam situs kita sendiri
            if not tujuan or not tujuan.startswith("/") or tujuan.startswith("//"):
                tujuan = halaman_awal(user)
            return redirect(tujuan)

    return render_template("auth/login.html", form=form)


@bp.route("/keluar", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Kamu sudah keluar.", "success")
    return redirect(url_for("auth.login"))
