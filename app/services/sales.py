from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.sale import Sale, SaleItem
from app.repositories.sales import SaleRepository
from app.schemas.transaction import SaleCreate


class SaleService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = SaleRepository(db)

    def create(self, payload: SaleCreate, user_id: int, business_id: int) -> Sale:
        items: list[SaleItem] = []
        subtotal = Decimal("0")
        for line in payload.items:
            item = self.db.get(Item, line.item_id)
            if not item or not item.active or item.business_id != business_id:
                raise HTTPException(status_code=400, detail=f"Invalid or inactive item {line.item_id}")
            line_total = (line.quantity * line.rate).quantize(Decimal("0.01"))
            items.append(
                SaleItem(item_id=item.id, quantity=line.quantity, rate=line.rate, total=line_total)
            )
            subtotal += line_total

        total = (subtotal + payload.tax_amount - payload.discount).quantize(Decimal("0.01"))
        if total < 0:
            raise HTTPException(status_code=400, detail="Total cannot be negative")

        paid = payload.paid_amount
        if paid > total:
            raise HTTPException(status_code=400, detail="Paid amount exceeds total")
        if paid >= total:
            payment_status = "paid"
        elif paid > 0:
            payment_status = "partial"
        else:
            payment_status = "unpaid"

        invoice_number = payload.invoice_number or self.repo.next_invoice_number()

        sale = Sale(
            invoice_number=invoice_number,
            business_id=business_id,
            customer_id=payload.customer_id,
            date=payload.date,
            subtotal=subtotal,
            tax_amount=payload.tax_amount,
            discount=payload.discount,
            total_amount=total,
            paid_amount=paid,
            payment_type=payload.payment_type,
            payment_status=payment_status,
            notes=payload.notes,
            created_by=user_id,
            items=items,
        )
        sale = self.repo.add(sale)

        # Inter-business mirror — only fires when the customer is one of YOUR
        # other businesses (linked_business_id is set).
        from app.services.inter_business import mirror_sale_as_purchase
        mirror_sale_as_purchase(self.db, sale, user_id)
        return sale

    def delete(self, sale_id: int) -> None:
        sale = self.repo.get(sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        self.repo.delete(sale)
