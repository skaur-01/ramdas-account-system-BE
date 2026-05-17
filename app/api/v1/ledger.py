from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.ledger import LedgerEntry
from app.models.user import User
from app.repositories.ledger import LedgerRepository
from app.schemas.common import Page
from app.schemas.ledger import (
    LedgerCreate,
    LedgerOut,
    LedgerUpdate,
    LedgerWithBalance,
    PartyBalance,
)

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("", response_model=Page[LedgerOut], dependencies=[Depends(get_current_user)])
def list_entries(
    start: date | None = None, end: date | None = None,
    entry_type: str | None = None, party_type: str | None = None, party_name: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    rows, total = LedgerRepository(db).list(
        business_id=business.id,
        start=start, end=end, entry_type=entry_type, party_type=party_type,
        party_name=party_name, skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[LedgerOut.model_validate(r) for r in rows], total=total,
                page=page, page_size=page_size)


@router.post("", response_model=LedgerOut)
def create_entry(payload: LedgerCreate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user),
                 business: Business = Depends(get_current_business)):
    entry = LedgerEntry(**payload.model_dump(), created_by=user.id, business_id=business.id)
    return LedgerRepository(db).add(entry)


@router.patch("/{entry_id}", response_model=LedgerOut, dependencies=[Depends(require_manager_or_admin)])
def update_entry(entry_id: int, payload: LedgerUpdate, db: Session = Depends(get_db),
                 business: Business = Depends(get_current_business)):
    repo = LedgerRepository(db)
    obj = repo.get(entry_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Entry not found")
    return repo.update(obj, payload.model_dump(exclude_none=True))


@router.delete("/{entry_id}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_entry(entry_id: int, db: Session = Depends(get_db),
                 business: Business = Depends(get_current_business)):
    repo = LedgerRepository(db)
    obj = repo.get(entry_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Entry not found")
    repo.delete(obj)


@router.get("/balances", response_model=list[PartyBalance], dependencies=[Depends(get_current_user)])
def party_balances(party_type: str | None = None, db: Session = Depends(get_db),
                   business: Business = Depends(get_current_business)):
    rows = LedgerRepository(db).party_balances(business_id=business.id, party_type=party_type)
    return [PartyBalance(**r) for r in rows]


@router.get("/party/{party_name}", response_model=list[LedgerWithBalance],
            dependencies=[Depends(get_current_user)])
def party_history(party_name: str, db: Session = Depends(get_db),
                  business: Business = Depends(get_current_business)):
    rows, _ = LedgerRepository(db).list(business_id=business.id, party_name=party_name, limit=1000)
    rows = sorted(rows, key=lambda r: (r.transaction_date, r.id))
    out: list[LedgerWithBalance] = []
    balance = Decimal("0")
    for r in rows:
        balance += r.amount if r.entry_type == "credit" else -r.amount
        out.append(LedgerWithBalance(**LedgerOut.model_validate(r).model_dump(),
                                     running_balance=balance))
    return out
