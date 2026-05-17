from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.user import User
from app.repositories.purchases import PurchaseRepository
from app.schemas.common import Page
from app.schemas.transaction import LineItemOut, PartySnapshot, PurchaseCreate, PurchaseOut
from app.services.purchases import PurchaseService

router = APIRouter(prefix="/purchases", tags=["purchases"])


def _to_out(p) -> PurchaseOut:
    supplier_snapshot = None
    if p.supplier:
        supplier_snapshot = PartySnapshot(
            id=p.supplier.id,
            name=p.supplier.name,
            phone=p.supplier.phone,
            email=p.supplier.email,
            address=p.supplier.address,
            gst_number=p.supplier.gst_number,
        )
    return PurchaseOut(
        id=p.id,
        invoice_number=p.invoice_number,
        date=p.date,
        supplier_id=p.supplier_id,
        supplier_name=p.supplier.name if p.supplier else None,
        supplier=supplier_snapshot,
        subtotal=p.subtotal,
        tax_amount=p.tax_amount,
        discount=p.discount,
        total_amount=p.total_amount,
        paid_amount=p.paid_amount,
        payment_type=p.payment_type,
        payment_status=p.payment_status,
        notes=p.notes,
        created_by=p.created_by,
        created_at=p.created_at,
        items=[
            LineItemOut(
                id=li.id, item_id=li.item_id, item_name=li.item.name,
                unit=li.item.unit, quantity=li.quantity, rate=li.rate, total=li.total,
            )
            for li in p.items
        ],
    )


@router.get("", response_model=Page[PurchaseOut], dependencies=[Depends(get_current_user)])
def list_purchases(
    start: date | None = None, end: date | None = None,
    supplier_id: int | None = None, payment_type: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    rows, total = PurchaseRepository(db).list(
        business_id=business.id,
        start=start, end=end, supplier_id=supplier_id, payment_type=payment_type,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[_to_out(p) for p in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=PurchaseOut)
def create_purchase(payload: PurchaseCreate, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user),
                    business: Business = Depends(get_current_business)):
    purchase = PurchaseService(db).create(payload, user.id, business.id)
    return _to_out(purchase)


@router.get("/{pid}", response_model=PurchaseOut, dependencies=[Depends(get_current_user)])
def get_purchase(pid: int, db: Session = Depends(get_db),
                 business: Business = Depends(get_current_business)):
    p = PurchaseRepository(db).get(pid)
    if not p or p.business_id != business.id:
        raise HTTPException(404, "Purchase not found")
    return _to_out(p)


@router.delete("/{pid}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_purchase(pid: int, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    p = PurchaseRepository(db).get(pid)
    if not p or p.business_id != business.id:
        raise HTTPException(404, "Purchase not found")
    PurchaseService(db).delete(pid)
