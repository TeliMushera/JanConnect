
"""add organization name to users

Revision ID: e54e6ed76a0a
Revises: 4efd4c465cde
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e54e6ed76a0a"
down_revision: Union[str, Sequence[str], None] = "4efd4c465cde"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "organization_name",
            sa.String(length=150),
            nullable=True,
        ),
    )

    op.alter_column(
        "users",
        "organization_name",
        existing_type=sa.String(length=150),
        nullable=False,
        server_default="Not provided",
    )

    op.alter_column(
        "users",
        "organization_name",
        existing_type=sa.String(length=150),
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column("users", "organization_name")
