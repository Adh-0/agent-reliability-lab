import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Payment(Base):
    __tablename__ = "payments"

    __table_args__ = (
        CheckConstraint(
            "amount_paise > 0",
            name="ck_payment_amount_positive",
        ),
        CheckConstraint(
            "status IN ('succeeded', 'failed')",
            name="ck_payment_status_valid",
        ),
        UniqueConstraint(
            "client_id",
            "idempotency_key",
            name="uq_payment_client_idempotency",
        ),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    client_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="legacy",
    )

    idempotency_key: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    request_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    amount_paise: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="succeeded",
    )