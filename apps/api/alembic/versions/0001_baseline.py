"""Baseline sem tabelas de negócio.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-25
"""

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Marca o histórico do Alembic. Nenhuma tabela de produto é criada."""


def downgrade() -> None:
    """Remove apenas o registro desta revisão vazia."""
