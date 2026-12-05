"""Add payment idempotency fields."""

from alembic import op
import sqlalchemy as sa

revision = "9cf4c9240e1a"
down_revision = "1ff5cd078f52"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add nullable columns first to preserve existing rows.
    op.add_column(
        "payments",
        sa.Column("client_id", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column("idempotency_key", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "payments",
        sa.Column("request_hash", sa.String(length=64), nullable=True),
    )

    # Backfill existing payments.
    op.execute(
        "UPDATE payments SET client_id = 'legacy' WHERE client_id IS NULL"
    )

    # Enforce client identity after backfill.
    op.alter_column(
        "payments",
        "client_id",
        existing_type=sa.String(length=100),
        nullable=False,
    )

    # NULL idempotency keys remain allowed for unprotected requests.
    op.create_unique_constraint(
        "uq_payment_client_idempotency",
        "payments",
        ["client_id", "idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_payment_client_idempotency",
        "payments",
        type_="unique",
    )
    op.drop_column("payments", "request_hash")
    op.drop_column("payments", "idempotency_key")
    op.drop_column("payments", "client_id")