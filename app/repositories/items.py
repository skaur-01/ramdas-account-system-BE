from sqlalchemy import or_, select

from app.models.item import Item
from app.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    model = Item

    def search(self, *, business_id: int, q: str | None = None,
               active: bool | None = None, skip: int = 0, limit: int = 100
               ) -> tuple[list[Item], int]:
        stmt = select(Item).where(Item.business_id == business_id)
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Item.name.ilike(like), Item.description.ilike(like)))
        if active is not None:
            stmt = stmt.where(Item.active == active)

        rows = list(self.db.scalars(stmt.order_by(Item.name.asc())).all())
        total = len(rows)
        return rows[skip: skip + limit], total

    def get_by_name(self, name: str, business_id: int) -> Item | None:
        return self.db.scalar(
            select(Item).where(Item.name == name, Item.business_id == business_id)
        )
