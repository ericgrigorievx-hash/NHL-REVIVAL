"""«Топ дня по матчам»: counted matches per Moscow day, leader changes, notice settings.

Revision ID: 0027
Revises: 0026
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("now()")


def upgrade() -> None:
    op.create_table(
        "daily_matches",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("matches", sa.Integer, nullable=False, server_default="0"),
        sa.Column("reached_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
    )
    op.create_index("ix_daily_matches_rank", "daily_matches", ["day", "matches", "reached_at"])
    op.create_table(
        "race_events",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("leader_id", sa.BigInteger, nullable=False),
        sa.Column("prev_leader_id", sa.BigInteger, nullable=True),
        sa.Column("matches", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column("dm_done_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_race_events_pending", "race_events", ["dm_done_at", "id"])
    op.add_column(
        "users", sa.Column("race_notify", sa.Boolean, nullable=False, server_default="true")
    )
    op.add_column("users", sa.Column("race_notified_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "race_notified_at")
    op.drop_column("users", "race_notify")
    op.drop_table("race_events")
    op.drop_table("daily_matches")
