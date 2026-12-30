from pydantic import BaseModel
from datetime import datetime


class LookupOrderRequest(BaseModel):
    order_id: str


class LookupOrderResponse(BaseModel):
    order_id: str
    status: str
    customer_id: int
    shipment_id: str
    amount: float
    is_sale: bool
    is_defective: bool
    tier: str
    regional_exceptions: str
    customer_notes: str
    created_at: datetime


class CheckEligibilityRequest(BaseModel):
    order_id: str
    customer_id: int | None = None


class CheckEligibilityResponse(BaseModel):
    order_id: str
    eligible: bool
    refund_amount: float
    reason: str
    citations: list[str]


class ExecuteRefundRequest(BaseModel):
    order_id: str
    refund_amount: float
    idempotency_key: str
    reason: str = "Approved via OpsLedger"


class ExecuteRefundResponse(BaseModel):
    approved: bool
    refund_id: int
    order_id: str
    refund_amount: float
    duplicate: bool = False
    error: str | None = None


class ChatRequest(BaseModel):
    session_id: str = "default"
    message: str


class ChatResponse(BaseModel):
    reply: str
    citations: list[str] = []
    pending_action: dict | None = None
