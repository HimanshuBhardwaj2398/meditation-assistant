"""query_embedding_cache: query vectors kept so a repeated question skips Voyage

One row per (model, input type, tidied text), looked up by a SHA-256 of the three.
The API reads it before every query embedding and writes it after a miss. No
foreign keys: a cached question belongs to no document, and the table can be
emptied at any time without losing anything but speed.

Revision ID: a9d3c7e15b20
Revises: e3b8a1f04c27
Create Date: 2026-12-17
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a9d3c7e15b20"
down_revision: Union[str, Sequence[str], None] = "e3b8a1f04c27"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "query_embedding_cache",
        sa.Column(
            "key",
            sa.Text(),
            nullable=False,
            comment="SHA-256 hex of model, input type and text: one fixed-size lookup key",
        ),
        sa.Column(
            "model", sa.Text(), nullable=False, comment="Embedding model that made the vector"
        ),
        sa.Column("input_type", sa.Text(), nullable=False, comment="'query' or 'document'"),
        sa.Column("text", sa.Text(), nullable=False, comment="The tidied text that was embedded"),
        sa.Column(
            "embedding",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="The vector, as a JSON array of floats",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("query_embedding_cache")
