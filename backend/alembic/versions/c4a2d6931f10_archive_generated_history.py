"""Allow users to archive generated content from their history."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4a2d6931f10"
down_revision: Union[str, Sequence[str], None] = "91f27b6b0c2a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generated_contents",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("generated_contents", "is_archived")
