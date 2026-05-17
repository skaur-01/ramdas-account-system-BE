from fastapi import APIRouter

from app.api.v1 import (
    auth,
    businesses,
    expenses,
    exports,
    items,
    ledger,
    parties,
    purchases,
    reports,
    sales,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(businesses.router)
api_router.include_router(items.router)
api_router.include_router(parties.customers_router)
api_router.include_router(parties.suppliers_router)
api_router.include_router(sales.router)
api_router.include_router(purchases.router)
api_router.include_router(ledger.router)
api_router.include_router(expenses.router)
api_router.include_router(reports.router)
api_router.include_router(exports.router)
