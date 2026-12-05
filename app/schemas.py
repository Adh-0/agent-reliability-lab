from pydantic import BaseModel, Field, StrictInt


class PaymentCreate(BaseModel):
    amount_paise: StrictInt = Field(...,gt = 0)

class PaymentResponse(BaseModel):
    payment_id: str
    amount_paise: StrictInt = Field(...,gt = 0)
    status: str
