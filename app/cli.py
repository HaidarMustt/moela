"""Perintah `flask ...` tambahan."""
import click
from flask import current_app
from flask.cli import with_appcontext

from .demo import isi_data_demo


@click.command("reset-demo")
@with_appcontext
def reset_demo():
    """Hapus semua data lalu isi ulang dengan data demo. Cuma jalan kalau DEMO_MODE aktif."""
    if not current_app.config.get("DEMO_MODE"):
        raise click.ClickException("DEMO_MODE tidak aktif, data tidak disentuh. "
                                   "Perintah ini cuma untuk server demo, bukan untuk data asli.")
    kode = isi_data_demo()
    click.echo(f"Data demo direset. Passport contoh: /p/{kode.lower()}")


def daftarkan(app):
    app.cli.add_command(reset_demo)
