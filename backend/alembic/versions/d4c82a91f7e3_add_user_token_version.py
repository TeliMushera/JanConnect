"""Add persistent per-user token revocation version."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4c82a91f7e3"
down_revision: Union[str, Sequence[str], None] = "b1f4a8d7c263"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "token_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "token_version")
