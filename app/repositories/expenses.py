from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models.expense import Expense


class ExpenseRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, expense_id: int) -> Expense | None:
        return self.db.get(Expense, expense_id)

    def add(self, expense: Expense) -> Expense:
        self.db.add(expense)
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def update(self, expense: Expense, data: dict) -> Expense:
        for k, v in data.items():
            setattr(expense, k, v)
        self.db.commit()
        self.db.refresh(expense)
        return expense

    def delete(self, expense: Expense) -> None:
        self.db.delete(expense)
        self.db.commit()

    def list(self, *, business_id: int,
             start: date | None = None, end: date | None = None,
             category: str | None = None, skip: int = 0, limit: int = 100
             ) -> tuple[list[Expense], int]:
        stmt = select(Expense).where(Expense.business_id == business_id)
        if start:
            stmt = stmt.where(Expense.expense_date >= start)
        if end:
            stmt = stmt.where(Expense.expense_date <= end)
        if category:
            stmt = stmt.where(Expense.category == category)
        rows = list(self.db.scalars(stmt.order_by(desc(Expense.expense_date), desc(Expense.id))).all())
        total = len(rows)
        return rows[skip: skip + limit], total

    def total(self, *, business_id: int | None = None,
              start: date | None = None, end: date | None = None) -> Decimal:
        stmt = select(func.coalesce(func.sum(Expense.amount), 0))
        if business_id is not None:
            stmt = stmt.where(Expense.business_id == business_id)
        if start:
            stmt = stmt.where(Expense.expense_date >= start)
        if end:
            stmt = stmt.where(Expense.expense_date <= end)
        return Decimal(self.db.scalar(stmt) or 0)

    def categories(self, business_id: int | None = None) -> list[str]:
        stmt = select(Expense.category).distinct()
        if business_id is not None:
            stmt = stmt.where(Expense.business_id == business_id)
        rows = self.db.execute(stmt).all()
        return [r[0] for r in rows]
