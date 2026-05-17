from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session

from app.models.ledger import LedgerEntry


class LedgerRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, entry_id: int) -> LedgerEntry | None:
        return self.db.get(LedgerEntry, entry_id)

    def add(self, entry: LedgerEntry) -> LedgerEntry:
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def update(self, entry: LedgerEntry, data: dict) -> LedgerEntry:
        for k, v in data.items():
            setattr(entry, k, v)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def delete(self, entry: LedgerEntry) -> None:
        self.db.delete(entry)
        self.db.commit()

    def list(self, *, business_id: int,
             start: date | None = None, end: date | None = None,
             entry_type: str | None = None, party_type: str | None = None,
             party_name: str | None = None, skip: int = 0, limit: int = 100
             ) -> tuple[list[LedgerEntry], int]:
        stmt = select(LedgerEntry).where(LedgerEntry.business_id == business_id)
        if start:
            stmt = stmt.where(LedgerEntry.transaction_date >= start)
        if end:
            stmt = stmt.where(LedgerEntry.transaction_date <= end)
        if entry_type:
            stmt = stmt.where(LedgerEntry.entry_type == entry_type)
        if party_type:
            stmt = stmt.where(LedgerEntry.party_type == party_type)
        if party_name:
            stmt = stmt.where(LedgerEntry.party_name.ilike(f"%{party_name}%"))
        rows = list(self.db.scalars(
            stmt.order_by(desc(LedgerEntry.transaction_date), desc(LedgerEntry.id))
        ).all())
        total = len(rows)
        return rows[skip: skip + limit], total

    def party_balances(self, *, business_id: int,
                       party_type: str | None = None) -> list[dict]:
        credit_sum = func.coalesce(
            func.sum(case((LedgerEntry.entry_type == "credit", LedgerEntry.amount), else_=0)), 0
        )
        debit_sum = func.coalesce(
            func.sum(case((LedgerEntry.entry_type == "debit", LedgerEntry.amount), else_=0)), 0
        )
        stmt = (
            select(
                LedgerEntry.party_name,
                LedgerEntry.party_type,
                credit_sum.label("total_credit"),
                debit_sum.label("total_debit"),
            )
            .where(LedgerEntry.business_id == business_id)
            .group_by(LedgerEntry.party_name, LedgerEntry.party_type)
        )
        if party_type:
            stmt = stmt.where(LedgerEntry.party_type == party_type)
        rows = self.db.execute(stmt).all()
        return [
            {
                "party_name": r.party_name,
                "party_type": r.party_type,
                "total_credit": Decimal(r.total_credit),
                "total_debit": Decimal(r.total_debit),
                "balance": Decimal(r.total_credit) - Decimal(r.total_debit),
            }
            for r in rows
        ]

    def totals_by_type(self, *, business_id: int | None = None,
                       start: date | None = None, end: date | None = None) -> dict:
        stmt = select(LedgerEntry.entry_type, func.coalesce(func.sum(LedgerEntry.amount), 0))
        if business_id is not None:
            stmt = stmt.where(LedgerEntry.business_id == business_id)
        if start:
            stmt = stmt.where(LedgerEntry.transaction_date >= start)
        if end:
            stmt = stmt.where(LedgerEntry.transaction_date <= end)
        stmt = stmt.group_by(LedgerEntry.entry_type)
        result = {row[0]: Decimal(row[1]) for row in self.db.execute(stmt).all()}
        return {"credit": result.get("credit", Decimal("0")), "debit": result.get("debit", Decimal("0"))}
