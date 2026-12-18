"""penanda dari konsumen: kolom source, reported_by boleh kosong

Revision ID: 8a1c2d4e5f60
Revises: 3f729613ebda
Create Date: 2026-12-18

"""
from alembic import op
import sqlalchemy as sa


revision = '8a1c2d4e5f60'
down_revision = '3f729613ebda'
branch_labels = None
depends_on = None


def upgrade():
    # SQLite tidak bisa ALTER COLUMN, jadi Alembic menyalin tabelnya (batch mode).
    with op.batch_alter_table('passport_flags') as batch_op:
        batch_op.add_column(sa.Column('source', sa.Enum('STAF', 'KONSUMEN', name='flagsource'),
                                      nullable=False, server_default='STAF'))
        batch_op.alter_column('reported_by', existing_type=sa.Integer(), nullable=True)


def downgrade():
    # Laporan konsumen tidak punya pelapor, jadi harus dihapus sebelum kolomnya wajib lagi.
    op.execute("DELETE FROM passport_flags WHERE reported_by IS NULL")
    with op.batch_alter_table('passport_flags') as batch_op:
        batch_op.alter_column('reported_by', existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column('source')
