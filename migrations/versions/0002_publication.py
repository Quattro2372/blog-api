"""Store first publication date."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("articles", sa.Column("published_at", sa.DateTime(), nullable=True))
    op.execute("UPDATE articles SET published_at = created_at WHERE status = 'published'")
    op.create_index("ix_articles_published_at", "articles", ["published_at"])


def downgrade():
    op.drop_index("ix_articles_published_at", table_name="articles")
    op.drop_column("articles", "published_at")
