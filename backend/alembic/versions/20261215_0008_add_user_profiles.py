"""Store academic profile and report preferences for each user."""

from alembic import op
import sqlalchemy as sa


revision = "20261215_0008"
down_revision = "20261111_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("first_name", sa.String(100)),
        sa.Column("last_name", sa.String(100)),
        sa.Column("middle_name", sa.String(100)),
        sa.Column("avatar_url", sa.String(2083)),
        sa.Column("university", sa.String(500)),
        sa.Column("faculty", sa.String(255)),
        sa.Column("department", sa.String(255)),
        sa.Column("study_program", sa.String(255)),
        sa.Column("course", sa.Integer()),
        sa.Column("student_group", sa.String(64)),
        sa.Column("city", sa.String(120)),
        sa.Column("report_settings", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_profiles")
