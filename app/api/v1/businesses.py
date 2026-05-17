from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.business import Business
from app.schemas.business import BusinessCreate, BusinessOut, BusinessUpdate

router = APIRouter(prefix="/businesses", tags=["businesses"])


@router.get("", response_model=list[BusinessOut], dependencies=[Depends(get_current_user)])
def list_businesses(active_only: bool = True, db: Session = Depends(get_db)):
    stmt = select(Business).order_by(Business.id)
    if active_only:
        stmt = stmt.where(Business.active == True)  # noqa: E712
    return list(db.scalars(stmt).all())


@router.post("", response_model=BusinessOut, dependencies=[Depends(require_admin)])
def create_business(payload: BusinessCreate, db: Session = Depends(get_db)):
    if db.scalar(select(Business).where(Business.code == payload.code)):
        raise HTTPException(400, "Business code already in use")
    obj = Business(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.get("/{bid}", response_model=BusinessOut, dependencies=[Depends(get_current_user)])
def get_business(bid: int, db: Session = Depends(get_db)):
    obj = db.get(Business, bid)
    if not obj:
        raise HTTPException(404, "Business not found")
    return obj


@router.patch("/{bid}", response_model=BusinessOut, dependencies=[Depends(require_admin)])
def update_business(bid: int, payload: BusinessUpdate, db: Session = Depends(get_db)):
    obj = db.get(Business, bid)
    if not obj:
        raise HTTPException(404, "Business not found")
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(obj, k, v)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{bid}", status_code=204, dependencies=[Depends(require_admin)])
def delete_business(bid: int, db: Session = Depends(get_db)):
    obj = db.get(Business, bid)
    if not obj:
        raise HTTPException(404, "Business not found")
    # Soft-delete (deactivate). Hard delete would cascade-orphan all transactions.
    obj.active = False
    db.commit()
