"""Packs for coins with chances (pity counter per player), the daily FACEOFF tournament, the
tokens of the event «Охота за элитой» and coins in trades (card ↔ coins).

Revision ID: 0029
Revises: 0027
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("pack_pity", sa.SmallInteger, nullable=False, server_default="0"),
    )
    op.add_column(
        "tournaments",
        sa.Column("kind", sa.String(12), nullable=False, server_default="creator"),
    )
    op.add_column("tournaments", sa.Column("reminded_at", sa.DateTime(timezone=True)))
    op.alter_column("tournaments", "creator_id", nullable=True)
    op.create_check_constraint("tournament_kind", "tournaments", "kind IN ('creator','daily')")
    op.create_check_constraint(
        "tournament_owner", "tournaments", "(kind = 'daily') = (creator_id IS NULL)"
    )
    # one daily tournament per start time, even if two bot instances create it at once
    op.create_index(
        "uq_tournaments_daily_start",
        "tournaments",
        ["starts_at"],
        unique=True,
        postgresql_where=sa.text("kind = 'daily'"),
    )


    for column in ("from_coins", "to_coins"):
        op.add_column(
            "trades", sa.Column(column, sa.Integer, nullable=False, server_default="0")
        )
    op.create_check_constraint(
        "trade_coins", "trades", "from_coins >= 0 AND to_coins >= 0"
    )
    op.create_table(
        "hunt_tokens",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column(
            "reached_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_hunt_tokens_rank", "hunt_tokens", ["tokens", "reached_at"])


def downgrade() -> None:
    op.drop_table("hunt_tokens")
    op.drop_constraint("trade_coins", "trades", type_="check")
    op.drop_column("trades", "to_coins")
    op.drop_column("trades", "from_coins")
    op.drop_index("uq_tournaments_daily_start", table_name="tournaments")
    op.execute("DELETE FROM tournaments WHERE kind = 'daily'")
    op.drop_constraint("tournament_owner", "tournaments", type_="check")
    op.drop_constraint("tournament_kind", "tournaments", type_="check")
    op.alter_column("tournaments", "creator_id", nullable=False)
    op.drop_column("tournaments", "reminded_at")
    op.drop_column("tournaments", "kind")
    op.drop_column("users", "pack_pity")
