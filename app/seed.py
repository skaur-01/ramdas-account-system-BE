"""Idempotent seed: roles, default items, bootstrap admin, and a small dataset."""
import logging
import random
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import setup_logging
from app.core.security import hash_password
from app.models import (  # noqa: F401  (registers all mappers)
    ActivityLog,
    Business,
    Customer,
    Expense,
    Item,
    LedgerEntry,
    Purchase,
    PurchaseItem,
    ReportCache,
    Role,
    Sale,
    SaleItem,
    Supplier,
    User,
)

setup_logging()
log = logging.getLogger("seed")

ROLES = [
    ("admin", "Full access"),
    ("manager", "Manage entries and reports"),
    ("staff", "Create and view entries"),
]

DEFAULT_ITEMS = [
    ("Sand", "Ton"),
    ("Aggregate 10mm", "Ton"),
    ("Aggregate 20mm", "Ton"),
    ("Aggregate 40mm", "Ton"),
    ("Aggregate 65mm", "Ton"),
    ("Core Sand", "Ton"),
    ("Fine Sand", "Ton"),
    ("Black Fine Sand", "Ton"),
    ("White Fine Sand", "Ton"),
    ("Cement", "Bag"),
]


def seed_roles(db) -> dict[str, Role]:
    out: dict[str, Role] = {}
    for name, desc in ROLES:
        existing = db.scalar(select(Role).where(Role.name == name))
        if existing is None:
            existing = Role(name=name, description=desc)
            db.add(existing)
            db.flush()
        out[name] = existing
    return out


def seed_business(db) -> Business:
    """Create the default business unit (tenant). Idempotent by code."""
    biz = db.scalar(select(Business).where(Business.code == "ramdas"))
    if biz is None:
        biz = Business(
            code="ramdas",
            name="Ramdas Construction Materials",
            phone="9876500000",
            active=True,
        )
        db.add(biz)
        db.flush()
        log.info("Created default business %s", biz.code)
    return biz


def seed_admin(db, roles: dict[str, Role]) -> User:
    admin = db.scalar(select(User).where(User.email == settings.ADMIN_EMAIL))
    if admin:
        return admin
    admin = User(
        email=settings.ADMIN_EMAIL,
        full_name=settings.ADMIN_FULL_NAME,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        role_id=roles["admin"].id,
        is_active=True,
    )
    db.add(admin)
    db.flush()
    log.info("Created bootstrap admin %s", settings.ADMIN_EMAIL)
    return admin


def seed_items(db, business: Business) -> list[Item]:
    items: list[Item] = []
    for name, unit in DEFAULT_ITEMS:
        obj = db.scalar(
            select(Item).where(Item.business_id == business.id, Item.name == name)
        )
        if obj is None:
            obj = Item(business_id=business.id, name=name, unit=unit, active=True)
            db.add(obj)
            db.flush()
        items.append(obj)
    return items


def seed_sample_data(db, business: Business, admin: User, items: list[Item]) -> None:
    if db.scalar(select(Customer).where(Customer.business_id == business.id).limit(1)):
        log.info("Sample data already present, skipping")
        return

    customers = [
        Customer(business_id=business.id, name="ABC Builders", phone="9876500001"),
        Customer(business_id=business.id, name="Sharma Constructions", phone="9876500002"),
        Customer(business_id=business.id, name="Walk-in", phone=None),
    ]
    suppliers = [
        Supplier(business_id=business.id, name="River Sand Co.", phone="9000000001"),
        Supplier(business_id=business.id, name="Cement Depot", phone="9000000002"),
    ]
    for c in customers + suppliers:
        db.add(c)
    db.flush()

    today = date.today()
    rng = random.Random(42)

    for d_offset in range(0, 14):
        day = today - timedelta(days=d_offset)
        # 1-3 sales per day
        for _ in range(rng.randint(1, 3)):
            chosen = rng.sample(items, rng.randint(1, 3))
            line_items = []
            subtotal = Decimal("0")
            for it in chosen:
                qty = Decimal(rng.randint(1, 20))
                rate = Decimal(rng.randint(300, 2200))
                total = (qty * rate).quantize(Decimal("0.01"))
                subtotal += total
                line_items.append(SaleItem(item_id=it.id, quantity=qty, rate=rate, total=total))
            sale = Sale(
                business_id=business.id,
                invoice_number=f"S-SEED-{day.isoformat()}-{rng.randint(100, 999)}",
                customer_id=rng.choice(customers).id,
                date=day,
                subtotal=subtotal, tax_amount=Decimal("0"), discount=Decimal("0"),
                total_amount=subtotal,
                paid_amount=subtotal if rng.random() > 0.3 else Decimal("0"),
                payment_type=rng.choice(["cash", "upi", "credit"]),
                payment_status="paid" if rng.random() > 0.3 else "unpaid",
                notes=None, created_by=admin.id, items=line_items,
            )
            db.add(sale)

        # 1-2 purchases per day
        for _ in range(rng.randint(1, 2)):
            chosen = rng.sample(items, rng.randint(1, 2))
            line_items = []
            subtotal = Decimal("0")
            for it in chosen:
                qty = Decimal(rng.randint(5, 30))
                rate = Decimal(rng.randint(250, 1800))
                total = (qty * rate).quantize(Decimal("0.01"))
                subtotal += total
                line_items.append(PurchaseItem(item_id=it.id, quantity=qty, rate=rate, total=total))
            purchase = Purchase(
                business_id=business.id,
                invoice_number=f"P-SEED-{day.isoformat()}-{rng.randint(100, 999)}",
                supplier_id=rng.choice(suppliers).id,
                date=day,
                subtotal=subtotal, tax_amount=Decimal("0"), discount=Decimal("0"),
                total_amount=subtotal,
                paid_amount=subtotal,
                payment_type="cash", payment_status="paid",
                notes=None, created_by=admin.id, items=line_items,
            )
            db.add(purchase)

        # Random expense
        if rng.random() > 0.5:
            db.add(Expense(
                business_id=business.id,
                title=rng.choice(["Diesel", "Driver wages", "Office", "Repairs"]),
                category=rng.choice(["fuel", "salary", "office", "maintenance"]),
                amount=Decimal(rng.randint(200, 4000)),
                expense_date=day, payment_mode="cash",
                created_by=admin.id,
            ))

        # Sometimes a manual ledger entry
        if rng.random() > 0.7:
            db.add(LedgerEntry(
                business_id=business.id,
                entry_type=rng.choice(["credit", "debit"]),
                party_type=rng.choice(["customer", "supplier", "other"]),
                party_name=rng.choice(["ABC Builders", "Sharma Constructions",
                                        "River Sand Co.", "Cement Depot"]),
                amount=Decimal(rng.randint(500, 8000)),
                description="Seed entry",
                transaction_date=day, payment_mode="cash",
                created_by=admin.id,
            ))

    log.info("Sample data seeded")


def main() -> None:
    log.info("Creating tables (create_all)")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        roles = seed_roles(db)
        business = seed_business(db)
        admin = seed_admin(db, roles)
        items = seed_items(db, business)
        seed_sample_data(db, business, admin, items)
        db.commit()
    log.info("Seed complete")


if __name__ == "__main__":
    main()
