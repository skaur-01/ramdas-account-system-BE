from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

PaymentType = Literal["cash", "credit", "upi", "bank", "cheque"]
PaymentStatus = Literal["paid", "partial", "unpaid"]


class LineItemIn(BaseModel):
    item_id: int
    quantity: Decimal = Field(gt=0)
    rate: Decimal = Field(ge=0)


class LineItemOut(BaseModel):
    id: int
    item_id: int
    item_name: str
    unit: str
    quantity: Decimal
    rate: Decimal
    total: Decimal

    model_config = {"from_attributes": True}


class TransactionBase(BaseModel):
    date: date
    invoice_number: str | None = None
    payment_type: PaymentType = "cash"
    paid_amount: Decimal = Field(default=Decimal("0"), ge=0)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0)
    discount: Decimal = Field(default=Decimal("0"), ge=0)
    notes: str | None = Field(default=None, max_length=500)


class SaleCreate(TransactionBase):
    customer_id: int | None = None
    items: list[LineItemIn]

    @field_validator("items")
    @classmethod
    def at_least_one_item(cls, v):
        if not v:
            raise ValueError("At least one line item is required")
        return v


class PurchaseCreate(TransactionBase):
    supplier_id: int | None = None
    items: list[LineItemIn]

    @field_validator("items")
    @classmethod
    def at_least_one_item(cls, v):
        if not v:
            raise ValueError("At least one line item is required")
        return v


class PartySnapshot(BaseModel):
    """Lightweight party info shipped with each invoice for display/print."""
    id: int | None = None
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    gst_number: str | None = None


class SaleOut(BaseModel):
    id: int
    invoice_number: str
    date: date
    customer_id: int | None
    customer_name: str | None
    customer: PartySnapshot | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    payment_type: str
    payment_status: str
    notes: str | None
    created_by: int
    created_at: datetime
    items: list[LineItemOut]


class PurchaseOut(BaseModel):
    id: int
    invoice_number: str
    date: date
    supplier_id: int | None
    supplier_name: str | None
    supplier: PartySnapshot | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    payment_type: str
    payment_status: str
    notes: str | None
    created_by: int
    created_at: datetime
    items: list[LineItemOut]
