from sqlalchemy import or_, select

from app.models.customer import Customer
from app.models.supplier import Supplier
from app.repositories.base import BaseRepository


class CustomerRepository(BaseRepository[Customer]):
    model = Customer

    def search(self, *, business_id: int, q: str | None = None,
               active: bool | None = None, skip: int = 0, limit: int = 100
               ) -> tuple[list[Customer], int]:
        stmt = select(Customer).where(Customer.business_id == business_id)
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Customer.name.ilike(like), Customer.phone.ilike(like)))
        if active is not None:
            stmt = stmt.where(Customer.active == active)
        rows = list(self.db.scalars(stmt.order_by(Customer.name.asc())).all())
        total = len(rows)
        return rows[skip: skip + limit], total


class SupplierRepository(BaseRepository[Supplier]):
    model = Supplier

    def search(self, *, business_id: int, q: str | None = None,
               active: bool | None = None, skip: int = 0, limit: int = 100
               ) -> tuple[list[Supplier], int]:
        stmt = select(Supplier).where(Supplier.business_id == business_id)
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Supplier.name.ilike(like), Supplier.phone.ilike(like)))
        if active is not None:
            stmt = stmt.where(Supplier.active == active)
        rows = list(self.db.scalars(stmt.order_by(Supplier.name.asc())).all())
        total = len(rows)
        return rows[skip: skip + limit], total
