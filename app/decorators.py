from functools import wraps

from flask import abort
from flask_login import current_user, login_required

from .models import Role


def role_required(role):
    """Halaman cuma boleh dibuka pengguna dengan peran tertentu.
    Pakai di bawah @bp.route, contoh: @role_required(Role.ADMIN)"""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def division_required(*divisions):
    """Halaman Staf yang cuma boleh dibuka divisi tertentu."""
    def decorator(view):
        @wraps(view)
        @role_required(Role.STAF)
        def wrapper(*args, **kwargs):
            if current_user.division not in divisions:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return decorator
