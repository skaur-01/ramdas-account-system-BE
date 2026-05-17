"""
Inter-business auto-mirror: when one of YOUR businesses sells to another of YOUR
businesses, automatically create the matching purchase in the buyer's books.

A customer in Business A with `linked_business_id = B` represents Business B as
a buyer. The mirror does the inverse — a supplier in Business B with
`linked_business_id = A` represents Business A as a seller. If that supplier
doesn't exist yet we auto-create it. Same for items: if Business B doesn't
already have an item with the same name as a sold item, we create it.

Mirror is bidirectional in the sense that purchases mirror back too — so you
won't get an infinite loop because we set `linked_*_id` on both sides and skip
when present.
"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.customer import Customer
from app.models.item import Item
from app.models.purchase import Purchase, PurchaseItem
from app.models.sale import Sale, SaleItem
from app.models.supplier import Supplier
from app.repositories.purchases import PurchaseRepository
from app.repositories.sales import SaleRepository


def _ensure_supplier_in(db: Session, target_business_id: int, source_business: Business,
                        created_by: int) -> Supplier:
    """Find or create a supplier in target_business that represents source_business."""
    sup = db.scalar(
        select(Supplier).where(
            Supplier.business_id == target_business_id,
            Supplier.linked_business_id == source_business.id,
        )
    )
    if sup:
        return sup
    sup = Supplier(
        business_id=target_business_id,
        linked_business_id=source_business.id,
        name=source_business.name,
        phone=source_business.phone,
        email=source_business.email,
        address=source_business.address,
        gst_number=source_business.gst_number,
        notes=f"Auto-created mirror for inter-business transfers from {source_business.name}",
        active=True,
    )
    db.add(sup)
    db.flush()
    return sup


def _ensure_customer_in(db: Session, target_business_id: int, source_business: Business,
                        created_by: int) -> Customer:
    cust = db.scalar(
        select(Customer).where(
            Customer.business_id == target_business_id,
            Customer.linked_business_id == source_business.id,
        )
    )
    if cust:
        return cust
    cust = Customer(
        business_id=target_business_id,
        linked_business_id=source_business.id,
        name=source_business.name,
        phone=source_business.phone,
        email=source_business.email,
        address=source_business.address,
        gst_number=source_business.gst_number,
        notes=f"Auto-created mirror for inter-business transfers from {source_business.name}",
        active=True,
    )
    db.add(cust)
    db.flush()
    return cust


def _ensure_item_in(db: Session, target_business_id: int, source_item: Item) -> Item:
    """Find an item with the same name in the target business; create if missing."""
    existing = db.scalar(
        select(Item).where(
            Item.business_id == target_business_id,
            Item.name == source_item.name,
        )
    )
    if existing:
        return existing
    new_item = Item(
        business_id=target_business_id,
        name=source_item.name,
        unit=source_item.unit,
        description=f"Auto-mirrored from {source_item.name} for inter-business transfer",
        active=True,
    )
    db.add(new_item)
    db.flush()
    return new_item


def mirror_sale_as_purchase(db: Session, sale: Sale, user_id: int) -> Purchase | None:
    """
    If the sale's customer is a linked business, create the matching purchase
    in that business. Returns the new Purchase (or None if no mirroring needed).
    """
    if sale.customer is None or sale.customer.linked_business_id is None:
        return None
    if sale.linked_purchase_id is not None:
        return None  # already mirrored

    target_biz_id = sale.customer.linked_business_id
    source_biz = db.get(Business, sale.business_id)
    if source_biz is None:
        return None

    supplier = _ensure_supplier_in(db, target_biz_id, source_biz, user_id)

    purchase_lines: list[PurchaseItem] = []
    for sli in sale.items:
        target_item = _ensure_item_in(db, target_biz_id, sli.item)
        purchase_lines.append(PurchaseItem(
            item_id=target_item.id,
            quantity=sli.quantity,
            rate=sli.rate,
            total=sli.total,
        ))

    invoice_number = f"P-INTER-{sale.invoice_number}"
    purchase = Purchase(
        business_id=target_biz_id,
        invoice_number=invoice_number,
        supplier_id=supplier.id,
        date=sale.date,
        subtotal=sale.subtotal,
        tax_amount=sale.tax_amount,
        discount=sale.discount,
        total_amount=sale.total_amount,
        paid_amount=sale.paid_amount,
        payment_type=sale.payment_type,
        payment_status=sale.payment_status,
        notes=f"Auto-mirrored from {source_biz.name} sale {sale.invoice_number}"
              + (f". {sale.notes}" if sale.notes else ""),
        created_by=user_id,
        items=purchase_lines,
        linked_sale_id=sale.id,
    )
    db.add(purchase)
    db.flush()

    # Cross-link
    sale.linked_purchase_id = purchase.id
    db.commit()
    db.refresh(purchase)
    return purchase


def mirror_purchase_as_sale(db: Session, purchase: Purchase, user_id: int) -> Sale | None:
    """Inverse of the above — purchase from a linked supplier mirrors as a sale."""
    if purchase.supplier is None or purchase.supplier.linked_business_id is None:
        return None
    if purchase.linked_sale_id is not None:
        return None

    target_biz_id = purchase.supplier.linked_business_id
    source_biz = db.get(Business, purchase.business_id)
    if source_biz is None:
        return None

    customer = _ensure_customer_in(db, target_biz_id, source_biz, user_id)

    sale_lines: list[SaleItem] = []
    for pli in purchase.items:
        target_item = _ensure_item_in(db, target_biz_id, pli.item)
        sale_lines.append(SaleItem(
            item_id=target_item.id,
            quantity=pli.quantity,
            rate=pli.rate,
            total=pli.total,
        ))

    invoice_number = f"S-INTER-{purchase.invoice_number}"
    sale = Sale(
        business_id=target_biz_id,
        invoice_number=invoice_number,
        customer_id=customer.id,
        date=purchase.date,
        subtotal=purchase.subtotal,
        tax_amount=purchase.tax_amount,
        discount=purchase.discount,
        total_amount=purchase.total_amount,
        paid_amount=purchase.paid_amount,
        payment_type=purchase.payment_type,
        payment_status=purchase.payment_status,
        notes=f"Auto-mirrored from {source_biz.name} purchase {purchase.invoice_number}"
              + (f". {purchase.notes}" if purchase.notes else ""),
        created_by=user_id,
        items=sale_lines,
        linked_purchase_id=purchase.id,
    )
    db.add(sale)
    db.flush()

    purchase.linked_sale_id = sale.id
    db.commit()
    db.refresh(sale)
    return sale
