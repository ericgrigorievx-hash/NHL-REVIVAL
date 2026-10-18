"""All★Star «Переезд из ICE»: claims of players and the moderators' log.

Revision ID: 0028
Revises: 0026

0027 is the daily top by matches (its own branch). Whichever of the two is merged second must
point its down_revision at the other one, so the history stays one line.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "allstar_claims",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("rarity", sa.String(16), nullable=False),
        sa.Column("ice_card", sa.String(64), nullable=False),
        sa.Column("ice_ovr", sa.SmallInteger, nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="pending"),
        sa.Column("reason", sa.String(200)),
        sa.Column("decided_by", sa.BigInteger),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("reward", sa.String(12), nullable=False, server_default="none"),
        sa.Column("granted_template_id", sa.String(96)),
        sa.Column("granted_coins", sa.Integer),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("rarity IN ('legendary','chromatic','top')", name="allstar_rarity"),
        sa.CheckConstraint(
            "status IN ('pending','accepted','rejected','expired')", name="allstar_status"
        ),
        sa.CheckConstraint(
            "reward IN ('none','waiting','offered','granted')", name="allstar_reward"
        ),
    )
    op.create_index("ix_allstar_claims_user", "allstar_claims", ["user_id", "status"])
    op.create_index("ix_allstar_claims_status", "allstar_claims", ["status", "created_at"])
    op.create_table(
        "allstar_log",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "claim_id",
            sa.BigInteger,
            sa.ForeignKey("allstar_claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor_tg", sa.BigInteger),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("note", sa.String(200)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_allstar_log_claim", "allstar_log", ["claim_id"])


def downgrade() -> None:
    op.drop_table("allstar_log")
    op.drop_table("allstar_claims")
