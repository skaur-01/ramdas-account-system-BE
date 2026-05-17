from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user
from app.models.business import Business
from app.reports.builders import (
    build_daily_report,
    build_monthly_report,
    build_range_report,
    build_weekly_report,
    dashboard_payload,
)
from app.repositories.ledger import LedgerRepository
from app.schemas.report import DailyReport, DashboardStats, RangeReport

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(get_current_user)])


def _scope_id(consolidated: bool, business: Business) -> int | None:
    """Return business_id to filter by, or None for consolidated reports."""
    return None if consolidated else business.id


@router.get("/dashboard", response_model=DashboardStats)
def dashboard(
    consolidated: bool = Query(False, description="Roll up across ALL businesses"),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    return DashboardStats(**dashboard_payload(db, business_id=_scope_id(consolidated, business)))


@router.get("/daily", response_model=DailyReport)
def daily(
    day: date | None = None,
    consolidated: bool = Query(False),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    return build_daily_report(
        db, day or datetime.utcnow().date(),
        business_id=_scope_id(consolidated, business),
    )


@router.get("/weekly", response_model=RangeReport)
def weekly(
    anchor: date | None = None,
    consolidated: bool = Query(False),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    return build_weekly_report(
        db, anchor or datetime.utcnow().date(),
        business_id=_scope_id(consolidated, business),
    )


@router.get("/monthly", response_model=RangeReport)
def monthly(
    year: int | None = None, month: int | None = None,
    consolidated: bool = Query(False),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    today = datetime.utcnow().date()
    return build_monthly_report(
        db, year or today.year, month or today.month,
        business_id=_scope_id(consolidated, business),
    )


@router.get("/range", response_model=RangeReport)
def custom_range(
    start: date = Query(...), end: date = Query(...),
    consolidated: bool = Query(False),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    if (end - start).days > 366:
        raise HTTPException(400, "Range too large (max 366 days)")
    return build_range_report(db, start, end, business_id=_scope_id(consolidated, business))


@router.get("/profit-loss")
def profit_loss(
    start: date, end: date,
    consolidated: bool = Query(False),
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    bid = _scope_id(consolidated, business)
    rep = build_range_report(db, start, end, business_id=bid)
    ledger = LedgerRepository(db).totals_by_type(business_id=bid, start=start, end=end)
    return {
        "start": start, "end": end,
        "consolidated": consolidated,
        "business_id": business.id if not consolidated else None,
        "revenue": rep.total_sales,
        "cost_of_goods": rep.total_purchases,
        "expenses": rep.total_expenses,
        "gross_profit": rep.total_sales - rep.total_purchases,
        "net_profit": rep.net_profit,
        "credits": ledger["credit"],
        "debits": ledger["debit"],
    }
