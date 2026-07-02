from __future__ import annotations

import logging

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from app import oracle_db
from app.config import get_settings
from app.models import (
    CreateRunInput,
    ERR_BAD_REQUEST,
    ERR_NON_RETRYABLE_PRODUCT_ERROR,
    ERR_PRODUCT_NOT_FOUND,
    ERR_RETRYABLE_PRODUCT_ERROR,
    ITEM_STATUS_BAD_REQUEST,
    ITEM_STATUS_FAILED,
    ITEM_STATUS_NOT_FOUND,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_SUCCESS,
    InsertRunItemsInput,
    ProductItemInput,
    ProductProcessResult,
    UpdateProductStatusInput,
    UpdateRunStatusInput,
)

logger = logging.getLogger(__name__)

RETRYABLE_HTTP_STATUSES = {429, 500, 502, 503, 504}


@activity.defn
def create_run_activity(payload: CreateRunInput) -> None:
    logger.info("Creating run %s for week %s", payload.run_id, payload.run_week)
    oracle_db.create_run(payload.run_id, payload.run_week)


@activity.defn
def insert_run_items_activity(payload: InsertRunItemsInput) -> None:
    logger.info("Inserting %d run items for %s", len(payload.product_ids), payload.run_id)
    oracle_db.insert_run_items(payload.run_id, payload.product_ids)


@activity.defn
def update_run_status_activity(payload: UpdateRunStatusInput) -> None:
    logger.info("Updating run %s to %s", payload.run_id, payload.status)
    oracle_db.update_run_status(payload.run_id, payload.status)


@activity.defn
def update_product_status_activity(payload: UpdateProductStatusInput) -> None:
    logger.info(
        "Updating product %s in run %s to %s",
        payload.product_id,
        payload.run_id,
        payload.status,
    )
    oracle_db.update_product_status(
        payload.run_id,
        payload.product_id,
        payload.status,
        payload.error_message,
    )


@activity.defn
async def process_product(payload: ProductItemInput) -> ProductProcessResult:
    settings = get_settings()
    product_url = f"{settings.external_product_api_base_url.rstrip('/')}/{payload.product_id}"
    oracle_db.increment_attempt_count(payload.run_id, payload.product_id)
    oracle_db.update_product_status(
        payload.run_id,
        payload.product_id,
        ITEM_STATUS_PROCESSING,
    )

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
            response = await client.get(product_url)
    except (httpx.TimeoutException, httpx.NetworkError, httpx.TransportError) as exc:
        logger.warning("Retryable API failure for product %s: %s", payload.product_id, exc)
        raise ApplicationError(
            f"Retryable product API failure for product {payload.product_id}: {exc}",
            type=ERR_RETRYABLE_PRODUCT_ERROR,
        ) from exc

    if response.status_code == 200:
        product_data = response.json()
        oracle_db.save_product_details(payload.run_id, product_data)
        oracle_db.update_product_status(
            payload.run_id,
            payload.product_id,
            ITEM_STATUS_SUCCESS,
        )
        return ProductProcessResult(payload.product_id, ITEM_STATUS_SUCCESS)

    message = _error_message(response)
    if response.status_code == 404:
        oracle_db.update_product_status(
            payload.run_id,
            payload.product_id,
            ITEM_STATUS_NOT_FOUND,
            message,
        )
        raise ApplicationError(message, type=ERR_PRODUCT_NOT_FOUND, non_retryable=True)

    if response.status_code == 400:
        oracle_db.update_product_status(
            payload.run_id,
            payload.product_id,
            ITEM_STATUS_BAD_REQUEST,
            message,
        )
        raise ApplicationError(message, type=ERR_BAD_REQUEST, non_retryable=True)

    if response.status_code in RETRYABLE_HTTP_STATUSES:
        logger.warning(
            "Retryable HTTP %s for product %s",
            response.status_code,
            payload.product_id,
        )
        raise ApplicationError(message, type=ERR_RETRYABLE_PRODUCT_ERROR)

    oracle_db.update_product_status(
        payload.run_id,
        payload.product_id,
        ITEM_STATUS_FAILED,
        message,
    )
    raise ApplicationError(
        message,
        type=ERR_NON_RETRYABLE_PRODUCT_ERROR,
        non_retryable=True,
    )


def _error_message(response: httpx.Response) -> str:
    body = response.text.strip()
    if len(body) > 1000:
        body = body[:1000]
    return f"Product API returned HTTP {response.status_code}: {body}"
