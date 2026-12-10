"""Track one-time announcement delivery without the legacy notices runner.

Revision ID: 0039
Revises: 0038
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0039"
down_revision: str | None = "0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "campaign_deliveries",
        sa.Column("campaign_key", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("attempted_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.String(120)),
    )
    op.create_index(
        "ix_campaign_deliveries_pending", "campaign_deliveries", ["campaign_key", "status"]
    )


def downgrade() -> None:
    op.drop_index("ix_campaign_deliveries_pending", table_name="campaign_deliveries")
    op.drop_table("campaign_deliveries")
