from __future__ import annotations

import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy, VersioningBehavior
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
    from app.models import (
        CreateRunInput,
        ERR_BAD_REQUEST,
        ERR_NON_RETRYABLE_PRODUCT_ERROR,
        ERR_PRODUCT_NOT_FOUND,
        ITEM_STATUS_BAD_REQUEST,
        ITEM_STATUS_FAILED,
        ITEM_STATUS_NOT_FOUND,
        ITEM_STATUS_SUCCESS,
        InsertRunItemsInput,
        ProductBatchInput,
        ProductItemInput,
        ProductProcessResult,
        RUN_STATUS_COMPLETED,
        RUN_STATUS_COMPLETED_WITH_ERRORS,
        RUN_STATUS_FAILED,
        UpdateProductStatusInput,
        UpdateRunStatusInput,
    )


@workflow.defn(versioning_behavior=VersioningBehavior.AUTO_UPGRADE)
class ProductBatchWorkflow:
    @workflow.run
    async def run(self, payload: ProductBatchInput) -> str:
        common_timeout = timedelta(minutes=2)
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=60),
            maximum_attempts=5,
            non_retryable_error_types=[
                ERR_PRODUCT_NOT_FOUND,
                ERR_BAD_REQUEST,
                ERR_NON_RETRYABLE_PRODUCT_ERROR,
            ],
        )

        await workflow.execute_activity(
            "create_run_activity",
            CreateRunInput(payload.run_id, payload.run_week),
            start_to_close_timeout=common_timeout,
            retry_policy=retry_policy,
        )
        await workflow.execute_activity(
            "insert_run_items_activity",
            InsertRunItemsInput(payload.run_id, payload.product_ids),
            start_to_close_timeout=common_timeout,
            retry_policy=retry_policy,
        )

        semaphore = asyncio.Semaphore(10)

        async def process_one(product_id: int) -> ProductProcessResult:
            async with semaphore:
                try:
                    return await workflow.execute_activity(
                        "process_product",
                        ProductItemInput(payload.run_id, product_id),
                        start_to_close_timeout=timedelta(seconds=30),
                        retry_policy=retry_policy,
                    )
                except ActivityError as exc:
                    status, message = _status_from_activity_error(exc)
                    if status == ITEM_STATUS_FAILED:
                        await workflow.execute_activity(
                            "update_product_status_activity",
                            UpdateProductStatusInput(
                                payload.run_id,
                                product_id,
                                ITEM_STATUS_FAILED,
                                message,
                            ),
                            start_to_close_timeout=common_timeout,
                            retry_policy=retry_policy,
                        )
                    return ProductProcessResult(product_id, status, message)

        results = await asyncio.gather(
            *(process_one(product_id) for product_id in payload.product_ids)
        )
        success_count = sum(
            1 for result in results if _result_status(result) == ITEM_STATUS_SUCCESS
        )

        if success_count == len(results):
            final_status = RUN_STATUS_COMPLETED
        elif success_count == 0:
            final_status = RUN_STATUS_FAILED
        else:
            final_status = RUN_STATUS_COMPLETED_WITH_ERRORS

        await workflow.execute_activity(
            "update_run_status_activity",
            UpdateRunStatusInput(payload.run_id, final_status),
            start_to_close_timeout=common_timeout,
            retry_policy=retry_policy,
        )
        return final_status


def _status_from_activity_error(exc: ActivityError) -> tuple[str, str]:
    cause = exc.cause
    message = str(cause or exc)
    if isinstance(cause, ApplicationError):
        if cause.type == ERR_PRODUCT_NOT_FOUND:
            return ITEM_STATUS_NOT_FOUND, message
        if cause.type == ERR_BAD_REQUEST:
            return ITEM_STATUS_BAD_REQUEST, message
    return ITEM_STATUS_FAILED, message


def _result_status(result: ProductProcessResult | dict) -> str:
    if isinstance(result, dict):
        return result["status"]
    return result.status
