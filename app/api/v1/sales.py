from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.user import User
from app.repositories.sales import SaleRepository
from app.schemas.common import Page
from app.schemas.transaction import LineItemOut, PartySnapshot, SaleCreate, SaleOut
from app.services.sales import SaleService

router = APIRouter(prefix="/sales", tags=["sales"])


def _to_out(sale) -> SaleOut:
    customer_snapshot = None
    if sale.customer:
        customer_snapshot = PartySnapshot(
            id=sale.customer.id,
            name=sale.customer.name,
            phone=sale.customer.phone,
            email=sale.customer.email,
            address=sale.customer.address,
            gst_number=sale.customer.gst_number,
        )
    return SaleOut(
        id=sale.id,
        invoice_number=sale.invoice_number,
        date=sale.date,
        customer_id=sale.customer_id,
        customer_name=sale.customer.name if sale.customer else None,
        customer=customer_snapshot,
        subtotal=sale.subtotal,
        tax_amount=sale.tax_amount,
        discount=sale.discount,
        total_amount=sale.total_amount,
        paid_amount=sale.paid_amount,
        payment_type=sale.payment_type,
        payment_status=sale.payment_status,
        notes=sale.notes,
        created_by=sale.created_by,
        created_at=sale.created_at,
        items=[
            LineItemOut(
                id=li.id, item_id=li.item_id, item_name=li.item.name,
                unit=li.item.unit, quantity=li.quantity, rate=li.rate, total=li.total,
            )
            for li in sale.items
        ],
    )


@router.get("", response_model=Page[SaleOut], dependencies=[Depends(get_current_user)])
def list_sales(
    start: date | None = None, end: date | None = None,
    customer_id: int | None = None, payment_type: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    rows, total = SaleRepository(db).list(
        business_id=business.id,
        start=start, end=end, customer_id=customer_id, payment_type=payment_type,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[_to_out(s) for s in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=SaleOut)
def create_sale(payload: SaleCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user),
                business: Business = Depends(get_current_business)):
    sale = SaleService(db).create(payload, user.id, business.id)
    return _to_out(sale)


@router.get("/{sale_id}", response_model=SaleOut, dependencies=[Depends(get_current_user)])
def get_sale(sale_id: int, db: Session = Depends(get_db),
             business: Business = Depends(get_current_business)):
    sale = SaleRepository(db).get(sale_id)
    if not sale or sale.business_id != business.id:
        raise HTTPException(404, "Sale not found")
    return _to_out(sale)


@router.delete("/{sale_id}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_sale(sale_id: int, db: Session = Depends(get_db),
                business: Business = Depends(get_current_business)):
    sale = SaleRepository(db).get(sale_id)
    if not sale or sale.business_id != business.id:
        raise HTTPException(404, "Sale not found")
    SaleService(db).delete(sale_id)
