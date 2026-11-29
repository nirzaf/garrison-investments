import re
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, TypeAdapter, ValidationError, create_model

from app.schemas.imports import ImportErrorItem
from app.schemas.inventory import InventoryItemCreateRequest
from app.schemas.projects import BoqItemCreateRequest, ProjectCreateRequest
from app.schemas.suppliers import SupplierCreateRequest
from app.schemas.users import UserCreateRequest
from app.services.project_service import (
    planned_boq_amount,
    validate_project_dates,
    validate_project_status,
)
from app.utils.exceptions import AppException
from app.utils.permissions import validate_role
from app.utils.security import validate_password_policy

type ImportRow = dict[str, Any]

_OPTIONAL_CELLS = {"tds_certificate_number", "tds_expiry_date", "notes"}
_DATES = {"start_date", "target_end_date", "tds_expiry_date"}
_STOCK = TypeAdapter(Annotated[Decimal, Field(max_digits=14, decimal_places=3)])
_POSITIVE_STOCK = TypeAdapter(Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=3)])
_MATERIAL = create_model(
    "MaterialImportFields",
    __base__=InventoryItemCreateRequest,
    supplier_id=(UUID | None, None),
)
_SCHEMAS: dict[str, type[BaseModel]] = {
    "users": UserCreateRequest,
    "projects": ProjectCreateRequest,
    "suppliers": SupplierCreateRequest,
    "materials": _MATERIAL,
    "boq": BoqItemCreateRequest,
}
_BOUNDS = {
    "email": 255, "code": 20, "project_code": 20, "supplier_name": 200,
    "title": 255, "document_type": 30, "location_code": 40,
}


def normalize_import_row(
    template: str, number: int, raw: dict[str, str], columns: list[str]
) -> tuple[ImportRow, list[ImportErrorItem]]:
    row: ImportRow = {}
    errors: list[ImportErrorItem] = []

    def invalid(field: str, message: str) -> None:
        errors.append(ImportErrorItem(row=number, field=field, message=message))

    for field in columns:
        value = raw.get(field) or ""
        if field != "temporary_password":
            value = value.strip()
        row[field] = value or None
        if not value and field not in _OPTIONAL_CELLS:
            invalid(field, "Value is required.")
        if value and field in _BOUNDS and len(value) > _BOUNDS[field]:
            invalid(field, f"Must be at most {_BOUNDS[field]} characters.")
        if value and field in _DATES and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            invalid(field, "Must be an ISO date in YYYY-MM-DD format.")
    if template == "users":
        for field, validate in (
            ("role", validate_role), ("temporary_password", validate_password_policy)
        ):
            if row[field] is None:
                continue
            try:
                validated = validate(row[field])
                if field == "role":
                    row[field] = validated
            except AppException as error:
                for message in [item["message"] for item in error.errors] or [error.message]:
                    invalid(field, message)
    if errors:
        return row, errors

    schema = _SCHEMAS.get(template)
    if schema is not None:
        try:
            model = schema.model_validate(row)
            row.update(model.model_dump(include=set(columns)))
        except ValidationError as error:
            for issue in error.errors(include_input=False, include_context=False):
                field = str(issue["loc"][0])
                message = "Invalid value for this field."
                if field in _DATES:
                    message = "Must be an ISO date in YYYY-MM-DD format."
                elif issue["type"] in {"decimal_parsing", "decimal_type"}:
                    message = "Must be a number."
                invalid(field, message)
            return row, errors

    match template:
        case "users":
            row["email"] = row["email"].lower()
        case "projects":
            try:
                validate_project_status(row["status"])
            except AppException as error:
                invalid("status", error.message)
            try:
                validate_project_dates(row["start_date"], row["target_end_date"], "target_end_date")
            except AppException as error:
                invalid("target_end_date", error.message)
        case "boq":
            try:
                row["planned_amount"] = planned_boq_amount(
                    BoqItemCreateRequest.model_validate(row), "unit_rate"
                )
            except AppException as error:
                invalid("unit_rate", error.message)
        case "materials":
            for field in ("minimum_stock", "reorder_level"):
                try:
                    row[field] = _STOCK.validate_python(row[field])
                except ValidationError:
                    invalid(field, "Must fit an exact stock quantity.")
        case "opening_stock":
            try:
                row["quantity"] = _POSITIVE_STOCK.validate_python(row["quantity"])
            except ValidationError as error:
                issue_type = error.errors(include_input=False, include_context=False)[0]["type"]
                invalid(
                    "quantity",
                    "Must be positive number." if issue_type in {
                        "greater_than", "decimal_parsing", "decimal_type", "finite_number"
                    } else "Must fit an exact stock quantity.",
                )
            if len(row["item_code"]) > 60:
                invalid("item_code", "Must be at most 60 characters.")
    return row, errors
