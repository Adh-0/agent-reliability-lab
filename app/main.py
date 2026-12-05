from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.db.models import Payment
from app.schemas import PaymentCreate, PaymentResponse

app = FastAPI(title="Agent Reliability Lab")


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/mock/payments", response_model=PaymentResponse)
def create_payment(
    payment: PaymentCreate,
    db: Session = Depends(get_db),
):
    new_payment = Payment(
        amount_paise=payment.amount_paise,
        status="succeeded",
    )

    db.add(new_payment)
    db.commit()
    db.refresh(new_payment)

    return PaymentResponse(
        payment_id=str(new_payment.payment_id),
        amount_paise=new_payment.amount_paise,
        status=new_payment.status,
    )


@app.get("/mock/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: UUID,
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)

    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")

    return PaymentResponse(
        payment_id=str(payment.payment_id),
        amount_paise=payment.amount_paise,
        status=payment.status,
    )