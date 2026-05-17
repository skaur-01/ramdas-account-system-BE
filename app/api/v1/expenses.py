from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.expense import Expense
from app.models.user import User
from app.repositories.expenses import ExpenseRepository
from app.schemas.common import Page
from app.schemas.expense import ExpenseCreate, ExpenseOut, ExpenseUpdate

router = APIRouter(prefix="/expenses", tags=["expenses"])


@router.get("", response_model=Page[ExpenseOut], dependencies=[Depends(get_current_user)])
def list_expenses(
    start: date | None = None, end: date | None = None, category: str | None = None,
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    rows, total = ExpenseRepository(db).list(
        business_id=business.id,
        start=start, end=end, category=category,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[ExpenseOut.model_validate(r) for r in rows], total=total,
                page=page, page_size=page_size)


@router.post("", response_model=ExpenseOut)
def create_expense(payload: ExpenseCreate, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user),
                   business: Business = Depends(get_current_business)):
    obj = Expense(**payload.model_dump(), created_by=user.id, business_id=business.id)
    return ExpenseRepository(db).add(obj)


@router.patch("/{expense_id}", response_model=ExpenseOut, dependencies=[Depends(require_manager_or_admin)])
def update_expense(expense_id: int, payload: ExpenseUpdate, db: Session = Depends(get_db),
                   business: Business = Depends(get_current_business)):
    repo = ExpenseRepository(db)
    obj = repo.get(expense_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Expense not found")
    return repo.update(obj, payload.model_dump(exclude_none=True))


@router.delete("/{expense_id}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_expense(expense_id: int, db: Session = Depends(get_db),
                   business: Business = Depends(get_current_business)):
    repo = ExpenseRepository(db)
    obj = repo.get(expense_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Expense not found")
    repo.delete(obj)


@router.get("/categories/list", response_model=list[str], dependencies=[Depends(get_current_user)])
def categories(db: Session = Depends(get_db),
               business: Business = Depends(get_current_business)):
    return ExpenseRepository(db).categories(business_id=business.id)
