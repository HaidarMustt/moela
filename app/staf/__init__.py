
from flask import Blueprint

bp = Blueprint("staf", __name__)

from . import routes  # noqa: E402,F401
