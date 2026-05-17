from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user, require_manager_or_admin
from app.models.business import Business
from app.models.item import Item
from app.repositories.items import ItemRepository
from app.schemas.common import Page
from app.schemas.item import ItemCreate, ItemOut, ItemUpdate

router = APIRouter(prefix="/items", tags=["items"])


@router.get("", response_model=Page[ItemOut], dependencies=[Depends(get_current_user)])
def list_items(
    q: str | None = Query(None),
    active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    repo = ItemRepository(db)
    items, total = repo.search(
        business_id=business.id, q=q, active=active,
        skip=(page - 1) * page_size, limit=page_size,
    )
    return Page(items=[ItemOut.model_validate(i) for i in items], total=total,
                page=page, page_size=page_size)


@router.post("", response_model=ItemOut, dependencies=[Depends(require_manager_or_admin)])
def create_item(
    payload: ItemCreate,
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    repo = ItemRepository(db)
    if repo.get_by_name(payload.name, business_id=business.id):
        raise HTTPException(status_code=400, detail="Item name already exists in this business")
    obj = Item(**payload.model_dump(), business_id=business.id)
    return repo.create(obj)


@router.get("/{item_id}", response_model=ItemOut, dependencies=[Depends(get_current_user)])
def get_item(
    item_id: int,
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    obj = ItemRepository(db).get(item_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(status_code=404, detail="Item not found")
    return obj


@router.patch("/{item_id}", response_model=ItemOut, dependencies=[Depends(require_manager_or_admin)])
def update_item(
    item_id: int, payload: ItemUpdate,
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    repo = ItemRepository(db)
    obj = repo.get(item_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(status_code=404, detail="Item not found")
    return repo.update(obj, payload.model_dump(exclude_none=True))


@router.delete("/{item_id}", status_code=204, dependencies=[Depends(require_manager_or_admin)])
def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    repo = ItemRepository(db)
    obj = repo.get(item_id)
    if not obj or obj.business_id != business.id:
        raise HTTPException(status_code=404, detail="Item not found")
    repo.delete(obj)
