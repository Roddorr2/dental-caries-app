"""add_metrics_indexes

Revision ID: a91c4e2d7b01
Revises: 8383afe80502
Create Date: 2026-12-09 13:50:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a91c4e2d7b01"
down_revision: Union[str, None] = "8383afe80502"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        op.f("ix_diagnosticos_modelo_ml_id"),
        "diagnosticos",
        ["modelo_ml_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inferencias_ia_modelo_ml_id"),
        "inferencias_ia",
        ["modelo_ml_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_inferencias_ia_modelo_ml_id"), table_name="inferencias_ia")
    op.drop_index(op.f("ix_diagnosticos_modelo_ml_id"), table_name="diagnosticos")
