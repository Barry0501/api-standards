import logging

from fastapi import FastAPI

from app import errors, middleware
from app.auth import router as auth_router
from app.errors import JsonResponse
from app.routers import credit_notes, customers, exports, invoices, payments

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(
    title="billing-service",
    default_response_class=JsonResponse,
    openapi_url=None,
    docs_url=None,
    redoc_url=None,
)

errors.register(app)
middleware.register(app)

app.include_router(auth_router)
app.include_router(customers.router)
app.include_router(invoices.router)
app.include_router(payments.router)
app.include_router(credit_notes.router)
app.include_router(exports.router)
