
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class Payment(Base):
    __tablename__ = "operations"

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
        {"schema": "mock"},
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    client_id: Mapped[str] = mapped_column(
        String(100), nullable=False, default="legacy"
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    request_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    amount_paise: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="succeeded"
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    logical_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )


class TestRun(Base):
    __tablename__ = "test_runs"
    __table_args__ = {"schema": "proxy"}

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    scenario_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )
    protection_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class ProxyRequest(Base):
    __tablename__ = "requests"

    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "logical_request_id",
            name="uq_proxy_request_run_logical",
        ),
        {"schema": "proxy"},
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("proxy.test_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    logical_request_id: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class ProxyAttempt(Base):
    __tablename__ = "attempts"

    __table_args__ = (
        UniqueConstraint(
            "request_id",
            "attempt_no",
            name="uq_proxy_attempt_number",
        ),
        CheckConstraint(
            "attempt_no > 0",
            name="ck_proxy_attempt_number_positive",
        ),
        {"schema": "proxy"},
    )

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("proxy.requests.request_id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt_no: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    state: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    status_code: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
