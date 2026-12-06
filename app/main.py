
import hashlib
import json
import uuid

from fastapi import FastAPI, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from app.db.dependencies import get_db
from app.db.models import Payment
from app.schemas import PaymentCreate, PaymentResponse
from app.proxy.router import router as proxy_router


app = FastAPI(title="Agent Reliability Lab")
app.include_router(proxy_router)


def create_request_hash(payload: PaymentCreate) -> str:
    canonical_payload = json.dumps(
        {"amount_paise": payload.amount_paise},
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_payload.encode("utf-8")
    ).hexdigest()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/mock/payments", response_model=PaymentResponse)
def create_payment(
    payload: PaymentCreate,
    client_id: str = Header(
        ...,
        alias="X-Client-ID",
        min_length=1,
        max_length=100,
    ),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
    run_id: uuid.UUID | None = Header(
        default=None,
        alias="X-Run-ID",
    ),
    logical_id: str | None = Header(
        default=None,
        alias="X-Logical-Request-ID",
    ),
    attempt_id: uuid.UUID | None = Header(
        default=None,
        alias="X-Attempt-ID",
    ),
    db: Session = Depends(get_db),
):
    if idempotency_key is not None and not idempotency_key.strip():
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key cannot be blank",
        )

    request_hash = create_request_hash(payload)

    statement = (
        insert(Payment)
        .values(
            payment_id=uuid.uuid4(),
            client_id=client_id,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            amount_paise=payload.amount_paise,
            status="succeeded",
            run_id=run_id,
            logical_id=logical_id,
            attempt_id=attempt_id,
        )
        .on_conflict_do_nothing(
            index_elements=["client_id", "idempotency_key"]
        )
        .returning(Payment.payment_id)
    )

    inserted_payment_id = db.execute(statement).scalar_one_or_none()

    if inserted_payment_id is not None:
        db.commit()

        return PaymentResponse(
            payment_id=str(inserted_payment_id),
            amount_paise=payload.amount_paise,
            status="succeeded",
        )

    existing_payment = db.execute(
        select(Payment).where(
            Payment.client_id == client_id,
            Payment.idempotency_key == idempotency_key,
        )
    ).scalar_one_or_none()

    if existing_payment is None:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not resolve idempotency conflict",
        )

    if existing_payment.request_hash != request_hash:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Idempotency key reused with a different payload",
        )

    db.commit()

    return PaymentResponse(
        payment_id=str(existing_payment.payment_id),
        amount_paise=existing_payment.amount_paise,
        status=existing_payment.status,
    )


@app.get(
    "/mock/payments/{payment_id}",
    response_model=PaymentResponse,
)
def get_payment(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Payment not found",
        )

    return PaymentResponse(
        payment_id=str(payment.payment_id),
        amount_paise=payment.amount_paise,
        status=payment.status,
    )
    