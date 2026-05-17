from datetime import date

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.models.sale import Sale, SaleItem


class SaleRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, sale_id: int) -> Sale | None:
        return self.db.get(Sale, sale_id)

    def list(self, *, business_id: int,
             start: date | None = None, end: date | None = None,
             customer_id: int | None = None, payment_type: str | None = None,
             skip: int = 0, limit: int = 50) -> tuple[list[Sale], int]:
        stmt = (
            select(Sale)
            .where(Sale.business_id == business_id)
            .options(selectinload(Sale.items).selectinload(SaleItem.item))
        )
        if start:
            stmt = stmt.where(Sale.date >= start)
        if end:
            stmt = stmt.where(Sale.date <= end)
        if customer_id is not None:
            stmt = stmt.where(Sale.customer_id == customer_id)
        if payment_type:
            stmt = stmt.where(Sale.payment_type == payment_type)
        rows = list(self.db.scalars(stmt.order_by(desc(Sale.date), desc(Sale.id))).all())
        total = len(rows)
        return rows[skip: skip + limit], total

    def add(self, sale: Sale) -> Sale:
        self.db.add(sale)
        self.db.commit()
        self.db.refresh(sale)
        return sale

    def delete(self, sale: Sale) -> None:
        self.db.delete(sale)
        self.db.commit()

    def next_invoice_number(self) -> str:
        last = self.db.scalar(select(Sale).order_by(desc(Sale.id)).limit(1))
        next_id = (last.id + 1) if last else 1
        return f"S-{next_id:06d}"
