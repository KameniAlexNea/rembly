from fastapi import APIRouter

from rembly.expenses.routes import budgets, categories, expenses, receipts, reports, review

router = APIRouter()
router.include_router(categories.router)
router.include_router(receipts.router)
router.include_router(expenses.router)
router.include_router(reports.router)
router.include_router(review.router)
router.include_router(budgets.router)
