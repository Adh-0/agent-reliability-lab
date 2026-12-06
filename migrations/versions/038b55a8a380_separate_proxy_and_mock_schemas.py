
"""Separate proxy and mock schemas."""

from alembic import op
import sqlalchemy as sa

revision = "038b55a8a380"
down_revision = "9cf4c9240e1a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create independent database schemas.
    op.execute("CREATE SCHEMA mock")
    op.execute("CREATE SCHEMA proxy")

    # Move existing payments table without losing records.
    op.execute("ALTER TABLE public.payments SET SCHEMA mock")
    op.rename_table("payments", "operations", schema="mock")

    # Add fields required for proxy-to-payment traceability.
    op.add_column(
        "operations",
        sa.Column("run_id", sa.UUID(), nullable=True),
        schema="mock",
    )
    op.add_column(
        "operations",
        sa.Column("logical_id", sa.String(100), nullable=True),
        schema="mock",
    )
    op.add_column(
        "operations",
        sa.Column("attempt_id", sa.UUID(), nullable=True),
        schema="mock",
    )

    # Test runs.
    op.create_table(
        "test_runs",
        sa.Column("run_id", sa.UUID(), primary_key=True),
        sa.Column("scenario_name", sa.String(100), nullable=False),
        sa.Column("scenario_hash", sa.String(64), nullable=False),
        sa.Column("protection_enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        schema="proxy",
    )

    # One logical request per run.
    op.create_table(
        "requests",
        sa.Column("request_id", sa.UUID(), primary_key=True),
        sa.Column(
            "run_id",
            sa.UUID(),
            sa.ForeignKey("proxy.test_runs.run_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("logical_request_id", sa.String(100), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "run_id",
            "logical_request_id",
            name="uq_proxy_request_run_logical",
        ),
        schema="proxy",
    )

    # Every network attempt is independently recorded.
    op.create_table(
        "attempts",
        sa.Column("attempt_id", sa.UUID(), primary_key=True),
        sa.Column(
            "request_id",
            sa.UUID(),
            sa.ForeignKey("proxy.requests.request_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "request_id",
            "attempt_no",
            name="uq_proxy_attempt_number",
        ),
        sa.CheckConstraint(
            "attempt_no > 0",
            name="ck_proxy_attempt_number_positive",
        ),
        schema="proxy",
    )


def downgrade() -> None:
    op.drop_table("attempts", schema="proxy")
    op.drop_table("requests", schema="proxy")
    op.drop_table("test_runs", schema="proxy")

    op.drop_column("operations", "attempt_id", schema="mock")
    op.drop_column("operations", "logical_id", schema="mock")
    op.drop_column("operations", "run_id", schema="mock")

    op.rename_table("operations", "payments", schema="mock")
    op.execute("ALTER TABLE mock.payments SET SCHEMA public")

    op.execute("DROP SCHEMA proxy")
    op.execute("DROP SCHEMA mock")
