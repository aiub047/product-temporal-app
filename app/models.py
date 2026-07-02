from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


RUN_STATUS_RUNNING = "RUNNING"
RUN_STATUS_COMPLETED = "COMPLETED"
RUN_STATUS_COMPLETED_WITH_ERRORS = "COMPLETED_WITH_ERRORS"
RUN_STATUS_FAILED = "FAILED"

ITEM_STATUS_PENDING = "PENDING"
ITEM_STATUS_PROCESSING = "PROCESSING"
ITEM_STATUS_SUCCESS = "SUCCESS"
ITEM_STATUS_FAILED = "FAILED"
ITEM_STATUS_NOT_FOUND = "NOT_FOUND"
ITEM_STATUS_BAD_REQUEST = "BAD_REQUEST"

ERR_PRODUCT_NOT_FOUND = "PRODUCT_NOT_FOUND"
ERR_BAD_REQUEST = "BAD_REQUEST"
ERR_NON_RETRYABLE_PRODUCT_ERROR = "NON_RETRYABLE_PRODUCT_ERROR"
ERR_RETRYABLE_PRODUCT_ERROR = "RETRYABLE_PRODUCT_ERROR"

TERMINAL_FAILURE_STATUSES = {
    ITEM_STATUS_FAILED,
    ITEM_STATUS_NOT_FOUND,
    ITEM_STATUS_BAD_REQUEST,
}


class CreateRunRequest(BaseModel):
    run_week: date
    product_ids: list[int] = Field(..., min_length=1)


class CreateRunResponse(BaseModel):
    run_id: str
    workflow_id: str
    status: Literal["STARTED"]


class RunItemStatus(BaseModel):
    product_id: int
    status: str
    error_message: str | None = None
    attempt_count: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RunSummaryResponse(BaseModel):
    run_id: str
    run_week: date | None = None
    status: str
    total_product_ids: int
    succeeded: int
    failed: int
    pending: int
    items: list[RunItemStatus]


@dataclass
class ProductBatchInput:
    run_id: str
    run_week: str
    product_ids: list[int]


@dataclass
class ProductItemInput:
    run_id: str
    product_id: int


@dataclass
class CreateRunInput:
    run_id: str
    run_week: str


@dataclass
class InsertRunItemsInput:
    run_id: str
    product_ids: list[int]


@dataclass
class UpdateRunStatusInput:
    run_id: str
    status: str


@dataclass
class UpdateProductStatusInput:
    run_id: str
    product_id: int
    status: str
    error_message: str | None = None


@dataclass
class ProductProcessResult:
    product_id: int
    status: str
    error_message: str | None = None


def to_jsonable(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value

