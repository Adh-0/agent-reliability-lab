from uuid import uuid4

from fastapi import FastAPI
from app.schemas import PaymentCreate, PaymentResponse

app = FastAPI(title="Agent Reliability Lab")

# Temporary in-memory storage
payments: dict[str, PaymentResponse] = {}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.post("/mock/payments", response_model=PaymentResponse)
def create_payment(payment: PaymentCreate):
    payment_id = str(uuid4())

    new_payment = PaymentResponse(
        payment_id=payment_id,
        amount_paise=payment.amount_paise,
        status="succeeded",
    )

    payments[payment_id] = new_payment

    return new_payment


@app.get("/mock/payments/{payment_id}", response_model=PaymentResponse)
def get_payment(payment_id: str):
    payment = payments.get(payment_id)

    if payment is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Payment not found")

    return payment