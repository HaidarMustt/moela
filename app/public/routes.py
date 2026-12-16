from flask import render_template

from app import flavor
from . import bp


@bp.route("/")
def index():
    # Contoh catatan rasa untuk mencoba tema. Nanti diganti data lot dari database.
    notes = [{"slug": "cherry", "pct": 40}, {"slug": "chocolate", "pct": 30}, {"slug": "brown_sugar", "pct": 30}]
    return render_template(
        "public/index.html",
        notes=flavor.describe(notes),
        colors=flavor.lot_colors(notes),
    )