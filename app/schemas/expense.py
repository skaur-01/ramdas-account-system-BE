from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ExpenseBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=80)
    amount: Decimal = Field(gt=0)
    expense_date: date
    payment_mode: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=500)


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    expense_date: date | None = None
    payment_mode: str | None = None
    notes: str | None = None


class ExpenseOut(ExpenseBase):
    id: int
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}
