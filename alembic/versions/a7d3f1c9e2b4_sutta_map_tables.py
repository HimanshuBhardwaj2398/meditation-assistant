"""Sutta map tables: sources, needs, need->sutta guidance, cards, links

A rebuildable cache of data/suttamap/*.yaml plus derived cards and links
(docs/plans/2026-12-17-sutta-map-design.md). `python -m suttamap.build` fills them.

Revision ID: a7d3f1c9e2b4
Revises: a9d3c7e15b20
Create Date: 2026-12-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a7d3f1c9e2b4"
down_revision: Union[str, Sequence[str], None] = "a9d3c7e15b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "suttamap_sources",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.Column("author", sa.Text(), nullable=True),
        sa.Column("tradition", sa.Text(), nullable=True),
        sa.Column(
            "side", sa.Text(), nullable=False, comment="map | eval: eval sources never feed the map"
        ),
        sa.Column("storage", sa.Text(), nullable=False, comment="text_ok | refs_only"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "suttamap_needs",
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("parent", sa.Text(), nullable=True),
        sa.Column("example_phrasings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("canonical_terms", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("slug"),
    )
    op.create_table(
        "suttamap_need_suttas",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("need_slug", sa.Text(), nullable=False),
        sa.Column("sutta_uid", sa.Text(), nullable=False),
        sa.Column(
            "role", sa.Text(), nullable=False, comment="core | supporting | advanced | caution"
        ),
        sa.Column("source_id", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "position", sa.Integer(), nullable=False, comment="Order in guidance.yaml; a tie-break"
        ),
        sa.ForeignKeyConstraint(["need_slug"], ["suttamap_needs.slug"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["suttamap_sources.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("need_slug", "sutta_uid", "source_id", name="uq_suttamap_need_suttas"),
    )
    op.create_index("ix_suttamap_need_suttas_need_slug", "suttamap_need_suttas", ["need_slug"])
    op.create_index("ix_suttamap_need_suttas_sutta_uid", "suttamap_need_suttas", ["sutta_uid"])
    op.create_table(
        "suttamap_cards",
        sa.Column("uid", sa.Text(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("pali_title", sa.Text(), nullable=True),
        sa.Column("blurb", sa.Text(), nullable=True),
        sa.Column(
            "level",
            sa.Text(),
            nullable=True,
            comment="SuttaCentral difficulty; set for DN and MN only",
        ),
        sa.Column("card_text", sa.Text(), nullable=False),
        sa.Column(
            "card_text_tsv",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('english', card_text)", persisted=True),
            nullable=True,
            comment="Generated tsvector for keyword search over cards",
        ),
        sa.Column("card_level", sa.Text(), nullable=False, comment="v0: SuttaCentral; v1: deep"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("uid"),
    )
    op.create_index("ix_suttamap_cards_document_id", "suttamap_cards", ["document_id"])
    op.create_index(
        "ix_suttamap_cards_card_text_tsv",
        "suttamap_cards",
        ["card_text_tsv"],
        postgresql_using="gin",
    )
    op.create_table(
        "suttamap_links",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("src_uid", sa.Text(), nullable=False),
        sa.Column("dst_uid", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False, comment="parallel | same_formula | next_step"),
        sa.Column("source_id", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["suttamap_sources.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("src_uid", "dst_uid", "kind", name="uq_suttamap_links"),
    )
    op.create_index("ix_suttamap_links_src_uid", "suttamap_links", ["src_uid"])
    op.create_index("ix_suttamap_links_dst_uid", "suttamap_links", ["dst_uid"])


def downgrade() -> None:
    op.drop_table("suttamap_links")
    op.drop_table("suttamap_cards")
    op.drop_table("suttamap_need_suttas")
    op.drop_table("suttamap_needs")
    op.drop_table("suttamap_sources")
