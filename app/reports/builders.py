"""
Aggregation engine for daily / weekly / monthly / custom-range reports.

The strategy: load every Item once, then run two grouped aggregation queries
(sales by item-day, purchases by item-day) plus one expense aggregation.
Reports adapt automatically to newly added items because we iterate over the
authoritative items table — items with zero activity show as zeros.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.expense import Expense
from app.models.item import Item
from app.models.purchase import Purchase, PurchaseItem
from app.models.sale import Sale, SaleItem
from app.schemas.report import DailyReport, ItemDayBreakdown, ItemRollup, RangeReport

ZERO = Decimal("0")


def _date_range(start: date, end: date) -> Iterable[date]:
    cur = start
    while cur <= end:
        yield cur
        cur = cur + timedelta(days=1)


def _q(v) -> Decimal:
    if v is None:
        return ZERO
    return Decimal(v)


def build_range_report(
    db: Session, start: date, end: date,
    business_id: int | None = None,
) -> RangeReport:
    """Aggregation engine. business_id=None means consolidated across all businesses."""
    if start > end:
        start, end = end, start

    items_stmt = select(Item).order_by(Item.name)
    if business_id is not None:
        items_stmt = items_stmt.where(Item.business_id == business_id)
    items = list(db.scalars(items_stmt).all())
    item_index = {it.id: it for it in items}

    sales_stmt = (
        select(
            Sale.date.label("day"),
            SaleItem.item_id.label("item_id"),
            func.coalesce(func.sum(SaleItem.quantity), 0).label("qty"),
            func.coalesce(func.sum(SaleItem.total), 0).label("amount"),
        )
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .where(Sale.date >= start, Sale.date <= end)
        .group_by(Sale.date, SaleItem.item_id)
    )
    if business_id is not None:
        sales_stmt = sales_stmt.where(Sale.business_id == business_id)
    sale_rows = db.execute(sales_stmt).all()

    purchase_stmt = (
        select(
            Purchase.date.label("day"),
            PurchaseItem.item_id.label("item_id"),
            func.coalesce(func.sum(PurchaseItem.quantity), 0).label("qty"),
            func.coalesce(func.sum(PurchaseItem.total), 0).label("amount"),
        )
        .join(PurchaseItem, PurchaseItem.purchase_id == Purchase.id)
        .where(Purchase.date >= start, Purchase.date <= end)
        .group_by(Purchase.date, PurchaseItem.item_id)
    )
    if business_id is not None:
        purchase_stmt = purchase_stmt.where(Purchase.business_id == business_id)
    purchase_rows = db.execute(purchase_stmt).all()

    expense_stmt = (
        select(Expense.expense_date.label("day"),
               func.coalesce(func.sum(Expense.amount), 0).label("amount"))
        .where(Expense.expense_date >= start, Expense.expense_date <= end)
        .group_by(Expense.expense_date)
    )
    if business_id is not None:
        expense_stmt = expense_stmt.where(Expense.business_id == business_id)
    expense_rows = db.execute(expense_stmt).all()

    # Index aggregates: dict[date][item_id] = {qty, amount}
    sales_idx: dict[date, dict[int, dict]] = defaultdict(dict)
    for r in sale_rows:
        sales_idx[r.day][r.item_id] = {"qty": _q(r.qty), "amount": _q(r.amount)}

    purchases_idx: dict[date, dict[int, dict]] = defaultdict(dict)
    for r in purchase_rows:
        purchases_idx[r.day][r.item_id] = {"qty": _q(r.qty), "amount": _q(r.amount)}

    expenses_idx: dict[date, Decimal] = {r.day: _q(r.amount) for r in expense_rows}

    # Build daily breakdowns — every active item shows up each day even with zeros.
    daily_reports: list[DailyReport] = []
    rollup: dict[int, dict] = {
        it.id: {
            "item_name": it.name,
            "unit": it.unit,
            "total_sold": ZERO, "total_purchased": ZERO,
            "total_sale_amount": ZERO, "total_purchase_amount": ZERO,
        }
        for it in items
    }

    grand_sales = grand_purchases = grand_expenses = ZERO

    for day in _date_range(start, end):
        item_rows: list[ItemDayBreakdown] = []
        day_sales = day_purchases = ZERO

        for it in items:
            s = sales_idx[day].get(it.id, {"qty": ZERO, "amount": ZERO})
            p = purchases_idx[day].get(it.id, {"qty": ZERO, "amount": ZERO})
            profit = s["amount"] - p["amount"]
            item_rows.append(ItemDayBreakdown(
                item_id=it.id, item_name=it.name, unit=it.unit,
                sold_quantity=s["qty"], purchased_quantity=p["qty"],
                sale_amount=s["amount"], purchase_amount=p["amount"],
                profit=profit,
            ))
            day_sales += s["amount"]
            day_purchases += p["amount"]
            rollup[it.id]["total_sold"] += s["qty"]
            rollup[it.id]["total_purchased"] += p["qty"]
            rollup[it.id]["total_sale_amount"] += s["amount"]
            rollup[it.id]["total_purchase_amount"] += p["amount"]

        day_expenses = expenses_idx.get(day, ZERO)
        grand_sales += day_sales
        grand_purchases += day_purchases
        grand_expenses += day_expenses

        daily_reports.append(DailyReport(
            date=day, items=item_rows,
            total_sales=day_sales,
            total_purchases=day_purchases,
            total_expenses=day_expenses,
            net_profit=day_sales - day_purchases - day_expenses,
        ))

    item_summary = [
        ItemRollup(
            item_id=item_id,
            item_name=v["item_name"],
            unit=v["unit"],
            total_sold=v["total_sold"],
            total_purchased=v["total_purchased"],
            total_sale_amount=v["total_sale_amount"],
            total_purchase_amount=v["total_purchase_amount"],
            total_profit=v["total_sale_amount"] - v["total_purchase_amount"],
        )
        for item_id, v in rollup.items()
    ]
    item_summary.sort(key=lambda x: x.total_sale_amount, reverse=True)

    return RangeReport(
        start_date=start, end_date=end, days=daily_reports,
        item_summary=item_summary,
        total_sales=grand_sales,
        total_purchases=grand_purchases,
        total_expenses=grand_expenses,
        net_profit=grand_sales - grand_purchases - grand_expenses,
    )


def build_daily_report(db: Session, day: date, business_id: int | None = None) -> DailyReport:
    rng = build_range_report(db, day, day, business_id=business_id)
    return rng.days[0]


def build_weekly_report(db: Session, anchor: date, business_id: int | None = None) -> RangeReport:
    # Week starts Monday
    start = anchor - timedelta(days=anchor.weekday())
    end = start + timedelta(days=6)
    return build_range_report(db, start, end, business_id=business_id)


def build_monthly_report(db: Session, year: int, month: int, business_id: int | None = None) -> RangeReport:
    start = date(year, month, 1)
    if month == 12:
        end = date(year, 12, 31)
    else:
        end = date(year, month + 1, 1) - timedelta(days=1)
    return build_range_report(db, start, end, business_id=business_id)


def dashboard_payload(db: Session, today: date | None = None,
                      business_id: int | None = None) -> dict:
    today = today or datetime.utcnow().date()
    week_start = today - timedelta(days=6)  # 7-day rolling
    month_start = today.replace(day=1)

    today_report = build_daily_report(db, today, business_id=business_id)
    week_report = build_range_report(db, week_start, today, business_id=business_id)
    month_report = build_range_report(db, month_start, today, business_id=business_id)

    # Outstanding from sales/purchases (unpaid balances)
    cred_stmt = (
        select(func.coalesce(func.sum(Sale.total_amount - Sale.paid_amount), 0))
        .where(Sale.payment_status != "paid")
    )
    debt_stmt = (
        select(func.coalesce(func.sum(Purchase.total_amount - Purchase.paid_amount), 0))
        .where(Purchase.payment_status != "paid")
    )
    if business_id is not None:
        cred_stmt = cred_stmt.where(Sale.business_id == business_id)
        debt_stmt = debt_stmt.where(Purchase.business_id == business_id)
    outstanding_credits = _q(db.scalar(cred_stmt))
    outstanding_debits = _q(db.scalar(debt_stmt))

    sales_count_stmt = select(func.count()).select_from(Sale).where(Sale.date == today)
    purchases_count_stmt = select(func.count()).select_from(Purchase).where(Purchase.date == today)
    if business_id is not None:
        sales_count_stmt = sales_count_stmt.where(Sale.business_id == business_id)
        purchases_count_stmt = purchases_count_stmt.where(Purchase.business_id == business_id)
    sales_count_today = db.scalar(sales_count_stmt) or 0
    purchases_count_today = db.scalar(purchases_count_stmt) or 0

    return {
        "today_sales": today_report.total_sales,
        "today_purchases": today_report.total_purchases,
        "today_expenses": today_report.total_expenses,
        "today_profit": today_report.net_profit,
        "outstanding_credits": outstanding_credits,
        "outstanding_debits": outstanding_debits,
        "sales_count_today": sales_count_today,
        "purchases_count_today": purchases_count_today,
        "top_items": [r.model_dump() for r in week_report.item_summary[:5]],
        "weekly_series": [
            {
                "date": d.date.isoformat(),
                "sales": float(d.total_sales),
                "purchases": float(d.total_purchases),
                "profit": float(d.net_profit),
            }
            for d in week_report.days
        ],
        "monthly_series": [
            {
                "date": d.date.isoformat(),
                "sales": float(d.total_sales),
                "purchases": float(d.total_purchases),
                "profit": float(d.net_profit),
            }
            for d in month_report.days
        ],
    }
