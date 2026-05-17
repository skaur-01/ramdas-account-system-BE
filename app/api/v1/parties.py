from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.customer import Customer
from app.models.supplier import Supplier
from app.repositories.parties import CustomerRepository, SupplierRepository
from app.schemas.common import Page
from app.schemas.party import PartyCreate, PartyOut, PartyUpdate

customers_router = APIRouter(prefix="/customers", tags=["customers"])
suppliers_router = APIRouter(prefix="/suppliers", tags=["suppliers"])


# --- Customers ---

@customers_router.get("", response_model=Page[PartyOut], dependencies=[Depends(get_current_user)])
def list_customers(q: str | None = None, active: bool | None = None,
                   page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                   db: Session = Depends(get_db),
                   business: Business = Depends(get_current_business)):
    rows, total = CustomerRepository(db).search(
        business_id=business.id, q=q, active=active,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[PartyOut.model_validate(r) for r in rows], total=total,
                page=page, page_size=page_size)


@customers_router.post("", response_model=PartyOut, dependencies=[Depends(require_manager_or_admin)])
def create_customer(payload: PartyCreate, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    data = payload.model_dump()
    return CustomerRepository(db).create(Customer(**data, business_id=business.id))


@customers_router.patch("/{cid}", response_model=PartyOut, dependencies=[Depends(require_manager_or_admin)])
def update_customer(cid: int, payload: PartyUpdate, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    repo = CustomerRepository(db)
    obj = repo.get(cid)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Customer not found")
    return repo.update(obj, payload.model_dump(exclude_none=True))


@customers_router.delete("/{cid}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_customer(cid: int, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    repo = CustomerRepository(db)
    obj = repo.get(cid)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Customer not found")
    repo.delete(obj)


# --- Suppliers ---

@suppliers_router.get("", response_model=Page[PartyOut], dependencies=[Depends(get_current_user)])
def list_suppliers(q: str | None = None, active: bool | None = None,
                   page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200),
                   db: Session = Depends(get_db),
                   business: Business = Depends(get_current_business)):
    rows, total = SupplierRepository(db).search(
        business_id=business.id, q=q, active=active,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[PartyOut.model_validate(r) for r in rows], total=total,
                page=page, page_size=page_size)


@suppliers_router.post("", response_model=PartyOut, dependencies=[Depends(require_manager_or_admin)])
def create_supplier(payload: PartyCreate, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    data = payload.model_dump()
    return SupplierRepository(db).create(Supplier(**data, business_id=business.id))


@suppliers_router.patch("/{sid}", response_model=PartyOut, dependencies=[Depends(require_manager_or_admin)])
def update_supplier(sid: int, payload: PartyUpdate, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    repo = SupplierRepository(db)
    obj = repo.get(sid)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Supplier not found")
    return repo.update(obj, payload.model_dump(exclude_none=True))


@suppliers_router.delete("/{sid}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_supplier(sid: int, db: Session = Depends(get_db),
                    business: Business = Depends(get_current_business)):
    repo = SupplierRepository(db)
    obj = repo.get(sid)
    if not obj or obj.business_id != business.id:
        raise HTTPException(404, "Supplier not found")
    repo.delete(obj)
