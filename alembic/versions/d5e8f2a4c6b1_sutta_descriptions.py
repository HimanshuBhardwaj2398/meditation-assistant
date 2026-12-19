"""Sutta descriptions: what each sutta holds and what it is for (sutta map round 2)

A rebuildable cache of data/suttamap/descriptions/*.jsonl
(docs/plans/2026-12-17-sutta-map-design.md, Verdict). `python -m suttamap.build
descriptions` fills it.

Revision ID: d5e8f2a4c6b1
Revises: a7d3f1c9e2b4
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "d5e8f2a4c6b1"
down_revision: Union[str, Sequence[str], None] = "a7d3f1c9e2b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "suttamap_descriptions",
        sa.Column("uid", sa.Text(), nullable=False),
        sa.Column(
            "fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="The description as written, every field",
        ),
        sa.Column(
            "card_text",
            sa.Text(),
            nullable=False,
            comment="Names, blurb and description, for search",
        ),
        sa.Column(
            "card_text_tsv",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', card_text)", persisted=True),
            nullable=True,
            comment="Generated tsvector for keyword search over descriptions",
        ),
        sa.Column(
            "model_version",
            sa.Text(),
            nullable=False,
            comment="Which model and prompt wrote it",
        ),
        sa.Column("reviewed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["uid"], ["suttamap_cards.uid"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("uid"),
    )
    op.create_index(
        "ix_suttamap_descriptions_card_text_tsv",
        "suttamap_descriptions",
        ["card_text_tsv"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_suttamap_descriptions_card_text_tsv", table_name="suttamap_descriptions")
    op.drop_table("suttamap_descriptions")
