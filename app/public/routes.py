from io import BytesIO

import qrcode
from flask import abort, flash, redirect, render_template, request, send_file, url_for

from app import services
from app.extensions import db, limiter
from app.i18n import teks
from app.models import FlagSection, Passport
from app.services import ServiceError
from . import bp
from .forms import LaporForm


def cari_passport(slug):
    passport = db.session.execute(db.select(Passport).filter_by(slug=slug.lower())).scalar_one_or_none()
    versi = services.published_version(passport) if passport else None
    if versi is None:
        abort(404)
    return passport, versi


@bp.route("/")
def index():
    # Passport terbaru yang sudah terbit, untuk kartu di halaman depan
    terbit = []
    for p in db.session.execute(db.select(Passport).order_by(Passport.id.desc()).limit(6)).scalars():
        v = services.published_version(p)
        if v:
            terbit.append((p, v.snapshot_json))
    return render_template("public/index.html", terbit=terbit)


@bp.route("/cari")
def cari():
    kode = request.args.get("kode", "").strip().lower()
    if not kode:
        return redirect(url_for("public.index"))
    passport = db.session.execute(db.select(Passport).filter_by(slug=kode)).scalar_one_or_none()
    if passport is None or services.published_version(passport) is None:
        flash(f"Passport untuk kode {kode.upper()} belum ada. Periksa lagi kode di kemasanmu.", "warning")
        return redirect(url_for("public.index"))
    return redirect(url_for("public.passport", slug=passport.slug))


@bp.route("/p/<slug>")
def passport(slug):
    passport, versi = cari_passport(slug)
    lang = "en" if request.args.get("lang") == "en" else "id"
    s = versi.snapshot_json
    return render_template("public/passport.html", s=s, versi=versi, passport=passport, lang=lang, t=teks(lang),
                           sembunyi=services.hidden_sections(passport), form=LaporForm())


@bp.route("/p/<slug>/lapor", methods=["POST"])
@limiter.limit("5 per hour")
def passport_lapor(slug):
    """Konsumen melaporkan data yang salah. Tidak menyembunyikan apa pun sampai Admin memutuskan."""
    passport, _ = cari_passport(slug)
    lang = "en" if request.form.get("lang") == "en" else "id"
    t = teks(lang)
    kembali = url_for("public.passport", slug=passport.slug, lang=lang if lang == "en" else None) + "#lapor"
    form = LaporForm()
    if form.website.data:
        # Bot terjebak. Jawab seolah berhasil supaya tidak mencoba cara lain, tapi jangan simpan apa-apa.
        flash(t["report_thanks"], "success")
        return redirect(kembali)
    if not form.validate_on_submit():
        flash(t["report_error"], "danger")
        return redirect(kembali)
    try:
        services.report_public_flag(passport, FlagSection[form.section.data], form.report_note.data)
    except ServiceError:
        flash(t["report_error"], "danger")
    else:
        flash(t["report_thanks"], "success")
    return redirect(kembali)


@bp.route("/p/<slug>/qr.png")
def passport_qr(slug):
    passport, _ = cari_passport(slug)
    alamat = url_for("public.passport", slug=passport.slug, _external=True)
    gambar = qrcode.make(alamat, border=2)
    buffer = BytesIO()
    gambar.save(buffer, format="PNG")
    buffer.seek(0)
    return send_file(buffer, mimetype="image/png", download_name=f"qr-{passport.slug}.png")
