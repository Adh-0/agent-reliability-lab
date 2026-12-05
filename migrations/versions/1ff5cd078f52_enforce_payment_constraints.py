"""Enforce payment constraints."""

from alembic import op

revision = "1ff5cd078f52"
down_revision = "2a3806f89008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_payment_amount_positive",
        "payments",
        "amount_paise > 0",
    )

    op.create_check_constraint(
        "ck_payment_status_valid",
        "payments",
        "status IN ('succeeded', 'failed')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_payment_status_valid",
        "payments",
        type_="check",
    )

    op.drop_constraint(
        "ck_payment_amount_positive",
        "payments",
        type_="check",
    )