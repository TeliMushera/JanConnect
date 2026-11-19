"""Add encrypted push device registrations."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c4e7b1a2f6d"
down_revision: Union[str, Sequence[str], None] = "f38c9d0e7a12"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "push_devices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("encrypted_token", sa.Text(), nullable=False),
        sa.Column("audience_member_id", sa.Integer(), nullable=True),
        sa.Column("platform", sa.String(length=20), nullable=False, server_default="web"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["audience_member_id"], ["audience_members.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_push_devices_token_hash", "push_devices", ["token_hash"])
    op.create_index(
        "ix_push_devices_audience_member_id", "push_devices", ["audience_member_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_push_devices_audience_member_id", table_name="push_devices")
    op.drop_index("ix_push_devices_token_hash", table_name="push_devices")
    op.drop_table("push_devices")
