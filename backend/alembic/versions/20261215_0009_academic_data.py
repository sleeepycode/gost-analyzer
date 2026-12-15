"""Add personal subjects and teachers."""

import sqlalchemy as sa
from alembic import op


revision = "20261215_0009"
down_revision = "20261215_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "teachers",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("full_name", sa.String(300), nullable=False),
        sa.Column("position", sa.String(150)),
        sa.Column("department", sa.String(255)),
    )
    op.create_index("ix_teachers_user_id", "teachers", ["user_id"])
    op.create_table(
        "subjects",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
    )
    op.create_index("ix_subjects_user_id", "subjects", ["user_id"])
    op.create_table(
        "subject_teachers",
        sa.Column("subject_id", sa.String(), sa.ForeignKey("subjects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("teacher_id", sa.String(), sa.ForeignKey("teachers.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("subject_teachers")
    op.drop_table("subjects")
    op.drop_table("teachers")
