"""create movie reviews table

Revision ID: e7a2c4f91b30
Revises: d4b7e91c2a60
Create Date: 2026-12-21
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7a2c4f91b30"
down_revision: Union[str, Sequence[str], None] = "d4b7e91c2a60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "movie_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("movie_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("ai_grade", sa.String(length=1), nullable=False),
        sa.Column("ai_score", sa.Float(), nullable=False),
        sa.Column("ai_notes", sa.Text(), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_movie_reviews_user_id_users",
            ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["movie_id"],
            ["movies.id"],
            name="fk_movie_reviews_movie_id_movies",
            ondelete="CASCADE"
        ),
        sa.UniqueConstraint(
            "user_id",
            "movie_id",
            name="uq_movie_review_user_movie"
        )
    )
    op.create_index("ix_movie_reviews_id", "movie_reviews", ["id"])
    op.create_index("ix_movie_reviews_user_id", "movie_reviews", ["user_id"])
    op.create_index("ix_movie_reviews_movie_id", "movie_reviews", ["movie_id"])


def downgrade() -> None:
    op.drop_index("ix_movie_reviews_movie_id", table_name="movie_reviews")
    op.drop_index("ix_movie_reviews_user_id", table_name="movie_reviews")
    op.drop_index("ix_movie_reviews_id", table_name="movie_reviews")
    op.drop_table("movie_reviews")
