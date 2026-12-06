
from pydantic import BaseModel, Field, StrictInt


class PaymentCreate(BaseModel):
    amount_paise: StrictInt = Field(..., gt=0)


class PaymentResponse(BaseModel):
    payment_id: str
    amount_paise: StrictInt = Field(..., gt=0)
    status: str


class RunCreate(BaseModel):
    scenario_name: str = Field(min_length=1, max_length=100)
    protection_enabled: bool


class RunResponse(BaseModel):
    run_id: str
    scenario_name: str
    protection_enabled: bool
    