"""Excel/CSV exports for reports and ledgers."""
from datetime import date, datetime
from io import BytesIO

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_business, get_current_user
from app.models.business import Business
from app.reports.builders import build_range_report
from app.repositories.ledger import LedgerRepository

router = APIRouter(prefix="/exports", tags=["exports"], dependencies=[Depends(get_current_user)])


def _xlsx_response(wb: Workbook, filename: str) -> StreamingResponse:
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/report.xlsx")
def export_report_xlsx(start: date = Query(...), end: date = Query(...),
                       consolidated: bool = Query(False),
                       db: Session = Depends(get_db),
                       business: Business = Depends(get_current_business)):
    bid = None if consolidated else business.id
    rep = build_range_report(db, start, end, business_id=bid)
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Summary"
    ws_summary.append(["Range", f"{start} to {end}"])
    ws_summary.append(["Total Sales", float(rep.total_sales)])
    ws_summary.append(["Total Purchases", float(rep.total_purchases)])
    ws_summary.append(["Total Expenses", float(rep.total_expenses)])
    ws_summary.append(["Net Profit", float(rep.net_profit)])
    ws_summary.append([])
    ws_summary.append(["Item", "Unit", "Sold", "Purchased", "Sale Amount", "Purchase Amount", "Profit"])
    for it in rep.item_summary:
        ws_summary.append([
            it.item_name, it.unit,
            float(it.total_sold), float(it.total_purchased),
            float(it.total_sale_amount), float(it.total_purchase_amount),
            float(it.total_profit),
        ])

    ws_daily = wb.create_sheet("Daily Breakdown")
    ws_daily.append(["Date", "Item", "Unit", "Sold", "Purchased",
                     "Sale Amount", "Purchase Amount", "Profit"])
    for d in rep.days:
        for it in d.items:
            ws_daily.append([
                d.date.isoformat(), it.item_name, it.unit,
                float(it.sold_quantity), float(it.purchased_quantity),
                float(it.sale_amount), float(it.purchase_amount), float(it.profit),
            ])

    return _xlsx_response(wb, f"report_{start}_{end}.xlsx")


@router.get("/ledger.xlsx")
def export_ledger_xlsx(
    start: date | None = None, end: date | None = None,
    party_name: str | None = None,
    db: Session = Depends(get_db),
    business: Business = Depends(get_current_business),
):
    rows, _ = LedgerRepository(db).list(
        business_id=business.id, start=start, end=end,
        party_name=party_name, limit=100000,
    )
    wb = Workbook()
    ws = wb.active
    ws.title = "Ledger"
    ws.append(["Date", "Type", "Party", "Party Type", "Amount", "Mode",
               "Reference", "Description"])
    for r in rows:
        ws.append([
            r.transaction_date.isoformat(), r.entry_type, r.party_name, r.party_type,
            float(r.amount), r.payment_mode or "", r.reference_number or "",
            r.description or "",
        ])
    name = f"ledger_{start or 'all'}_{end or 'all'}.xlsx"
    return _xlsx_response(wb, name)
