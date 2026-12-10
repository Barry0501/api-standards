from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

UUID_PATTERN = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

Day = Annotated[date, Field(strict=False)]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


# ---- requests -------------------------------------------------------------


class LoginIn(StrictModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class MoneyIn(StrictModel):
    amount: int = Field(gt=0, le=1_000_000_000_000)
    currency: Literal["VND"]


class AddressIn(StrictModel):
    street: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(pattern=r"^[0-9]{5,6}$")
    country: str = Field(pattern=r"^[A-Z]{2}$")

    @model_validator(mode="before")
    @classmethod
    def _from_sequence(cls, value: Any) -> Any:
        if isinstance(value, (list, tuple)):
            return dict(zip(("street", "city", "postal_code", "country"), value))
        return value


class CustomerCreate(StrictModel):
    tenant_id: str = Field(pattern=UUID_PATTERN)
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=320, pattern=EMAIL_PATTERN)
    phone: str | None = Field(default=None, max_length=30)
    tax_code: str | None = Field(default=None, max_length=20)
    billing_address: AddressIn


class CustomerReplace(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=320, pattern=EMAIL_PATTERN)
    phone: str | None = Field(default=None, max_length=30)
    tax_code: str | None = Field(default=None, max_length=20)
    billing_address: AddressIn


class InvoiceLineIn(StrictModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: int = Field(gt=0, le=100_000)
    unit_price: MoneyIn


class InvoiceCreate(StrictModel):
    customer_id: str = Field(pattern=UUID_PATTERN)
    due_date: Day
    note: str | None = Field(default=None, max_length=1000)
    lines: list[InvoiceLineIn] = Field(min_length=1, max_length=200)


class InvoicePatch(StrictModel):
    due_date: Day | None = None
    note: str | None = Field(default=None, max_length=1000)
    status: Literal["ISSUED", "VOID"] | None = None


class PaymentCreate(StrictModel):
    amount: MoneyIn
    method: Literal["BANK_TRANSFER", "CASH", "CARD"]
    reference: str | None = Field(default=None, max_length=100)


class StatementExportCreate(StrictModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


# ---- responses ------------------------------------------------------------


class MoneyOut(BaseModel):
    amount: int
    currency: str


class AddressOut(BaseModel):
    street: str
    city: str
    postal_code: str
    country: str


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    created_at: datetime


class CustomerOut(BaseModel):
    id: str
    name: str
    email: str
    phone: str | None
    tax_code: str | None
    billing_address: AddressOut
    created_at: datetime
    updated_at: datetime
    version: int


class InvoiceLineOut(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    description: str
    quantity: int
    unit_price: MoneyOut
    line_total: MoneyOut


class InvoiceOut(BaseModel):
    id: str
    customer_id: str
    number: str
    status: str
    note: str | None
    lines: list[InvoiceLineOut]
    total: float
    issued_at: datetime | None
    due_date: date
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime
    version: int


class PaymentOut(BaseModel):
    id: str
    invoice_id: str
    amount: MoneyOut
    method: str
    reference: str | None
    paid_time: datetime
    created_at: datetime
    version: int


class CreditNoteOut(BaseModel):
    id: str
    invoice_id: str
    amount: MoneyOut
    reason: str
    issued_at: datetime
    created_at: datetime


class StatementExportOut(BaseModel):
    id: str
    period: str
    invoice_count: int
    file_url: str
    created_at: datetime


# ---- mapping from rows ----------------------------------------------------


def dump(model: BaseModel) -> dict:
    return model.model_dump(mode="json", by_alias=True)


def user_out(row) -> UserOut:
    return UserOut(
        id=str(row["id"]),
        email=row["email"],
        display_name=row["display_name"],
        role=row["role"],
        created_at=row["created_at"],
    )


def customer_out(row) -> CustomerOut:
    return CustomerOut(
        id=str(row["id"]),
        name=row["name"],
        email=row["email"],
        phone=row["phone"],
        tax_code=row["tax_code"],
        billing_address=AddressOut(**row["billing_address"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        version=row["version"],
    )


def invoice_out(row, lines) -> InvoiceOut:
    return InvoiceOut(
        id=str(row["id"]),
        customer_id=str(row["customer_id"]),
        number=row["number"],
        status=row["status"],
        note=row["note"],
        lines=[
            InvoiceLineOut(
                description=line["description"],
                quantity=line["quantity"],
                unit_price=MoneyOut(amount=line["unit_price_amount"], currency=row["currency"]),
                line_total=MoneyOut(amount=line["quantity"] * line["unit_price_amount"], currency=row["currency"]),
            )
            for line in lines
        ],
        total=row["total_amount"] / 100,
        issued_at=row["issued_at"],
        due_date=row["due_date"],
        paid_at=row["paid_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        version=row["version"],
    )


def payment_out(row) -> PaymentOut:
    return PaymentOut(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount=MoneyOut(amount=row["amount"], currency=row["currency"]),
        method=row["method"],
        reference=row["reference"],
        paid_time=row["paid_time"],
        created_at=row["created_at"],
        version=row["version"],
    )


def credit_note_out(row) -> CreditNoteOut:
    return CreditNoteOut(
        id=str(row["id"]),
        invoice_id=str(row["invoice_id"]),
        amount=MoneyOut(amount=row["amount"], currency=row["currency"]),
        reason=row["reason"],
        issued_at=row["issued_at"],
        created_at=row["created_at"],
    )
