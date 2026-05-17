from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class ItemDayBreakdown(BaseModel):
    item_id: int
    item_name: str
    unit: str
    sold_quantity: Decimal
    purchased_quantity: Decimal
    sale_amount: Decimal
    purchase_amount: Decimal
    profit: Decimal


class DailyReport(BaseModel):
    date: date
    items: list[ItemDayBreakdown]
    total_sales: Decimal
    total_purchases: Decimal
    total_expenses: Decimal
    net_profit: Decimal


class ItemRollup(BaseModel):
    item_id: int
    item_name: str
    unit: str
    total_sold: Decimal
    total_purchased: Decimal
    total_sale_amount: Decimal
    total_purchase_amount: Decimal
    total_profit: Decimal


class RangeReport(BaseModel):
    start_date: date
    end_date: date
    days: list[DailyReport]
    item_summary: list[ItemRollup]
    total_sales: Decimal
    total_purchases: Decimal
    total_expenses: Decimal
    net_profit: Decimal


class DashboardStats(BaseModel):
    today_sales: Decimal
    today_purchases: Decimal
    today_expenses: Decimal
    today_profit: Decimal
    outstanding_credits: Decimal
    outstanding_debits: Decimal
    sales_count_today: int
    purchases_count_today: int
    top_items: list[ItemRollup]
    weekly_series: list[dict]  # [{date, sales, purchases, profit}]
    monthly_series: list[dict]
