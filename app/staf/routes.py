from flask import render_template

from app.decorators import role_required
from app.models import Role
from . import bp


@bp.route("/")
@role_required(Role.STAF)
def index():
    return render_template("staf/index.html")