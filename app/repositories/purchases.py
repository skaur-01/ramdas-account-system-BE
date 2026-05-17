from datetime import date

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.models.purchase import Purchase, PurchaseItem


class PurchaseRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, purchase_id: int) -> Purchase | None:
        return self.db.get(Purchase, purchase_id)

    def list(self, *, business_id: int,
             start: date | None = None, end: date | None = None,
             supplier_id: int | None = None, payment_type: str | None = None,
             skip: int = 0, limit: int = 50) -> tuple[list[Purchase], int]:
        stmt = (
            select(Purchase)
            .where(Purchase.business_id == business_id)
            .options(selectinload(Purchase.items).selectinload(PurchaseItem.item))
        )
        if start:
            stmt = stmt.where(Purchase.date >= start)
        if end:
            stmt = stmt.where(Purchase.date <= end)
        if supplier_id is not None:
            stmt = stmt.where(Purchase.supplier_id == supplier_id)
        if payment_type:
            stmt = stmt.where(Purchase.payment_type == payment_type)
        rows = list(self.db.scalars(stmt.order_by(desc(Purchase.date), desc(Purchase.id))).all())
        total = len(rows)
        return rows[skip: skip + limit], total

    def add(self, purchase: Purchase) -> Purchase:
        self.db.add(purchase)
        self.db.commit()
        self.db.refresh(purchase)
        return purchase

    def delete(self, purchase: Purchase) -> None:
        self.db.delete(purchase)
        self.db.commit()

    def next_invoice_number(self) -> str:
        last = self.db.scalar(select(Purchase).order_by(desc(Purchase.id)).limit(1))
        next_id = (last.id + 1) if last else 1
        return f"P-{next_id:06d}"
