from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from rembly.admin.router import router as admin_router
from rembly.auth.router import router as auth_router
from rembly.config import get_settings
from rembly.database import database_lifespan
from rembly.expenses.budgets import router as budgets_router
from rembly.expenses.router import router as expenses_router


class SensitiveCacheControlMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        sensitive_prefixes = (
            "/auth",
            "/admin",
            "/budgets",
            "/categories",
            "/expenses",
            "/mileage-rates",
            "/reports",
        )
        if request.url.path.startswith(sensitive_prefixes):
            response.headers["Cache-Control"] = "no-store, private"
            response.headers["Pragma"] = "no-cache"
        return response


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Rembly API",
        version="0.1.0",
        description="Tenant-safe expense reimbursement API.",
        lifespan=database_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["content-type", "x-csrf-token"],
    )

    app.add_middleware(SensitiveCacheControlMiddleware)

    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(expenses_router)
    app.include_router(budgets_router)

    @app.get("/livez", tags=["health"])
    async def livez() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    async def readyz() -> dict[str, Any]:
        mongo = app.state.mongo
        result = await mongo.admin.command("ping")
        return {
            "status": "ok",
            "database": "ok" if result.get("ok") == 1 else "unknown",
            "environment": get_settings().environment,
        }

    return app


app = create_app()
