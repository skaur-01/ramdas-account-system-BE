from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

EntryType = Literal["credit", "debit"]
PartyType = Literal["customer", "supplier", "expense", "other"]


class LedgerBase(BaseModel):
    entry_type: EntryType
    party_type: PartyType
    party_name: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0)
    description: str | None = Field(default=None, max_length=500)
    transaction_date: date
    payment_mode: str | None = Field(default=None, max_length=30)
    reference_number: str | None = Field(default=None, max_length=80)


class LedgerCreate(LedgerBase):
    pass


class LedgerUpdate(BaseModel):
    entry_type: EntryType | None = None
    party_type: PartyType | None = None
    party_name: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    description: str | None = None
    transaction_date: date | None = None
    payment_mode: str | None = None
    reference_number: str | None = None


class LedgerOut(LedgerBase):
    id: int
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}


class LedgerWithBalance(LedgerOut):
    running_balance: Decimal


class PartyBalance(BaseModel):
    party_name: str
    party_type: str
    total_credit: Decimal
    total_debit: Decimal
    balance: Decimal  # credit - debit
