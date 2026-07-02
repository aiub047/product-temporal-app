from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from temporalio.client import Client
from temporalio.exceptions import WorkflowAlreadyStartedError

from app.config import get_settings
from app.models import (
    CreateRunRequest,
    CreateRunResponse,
    ProductBatchInput,
    RunSummaryResponse,
)
from app.oracle_db import get_run_summary
from app.workflows import ProductBatchWorkflow

logger = logging.getLogger(__name__)

app = FastAPI(title="Product Temporal App")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


async def get_temporal_client() -> Client:
    settings = get_settings()
    return await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
    )


@app.post("/runs", response_model=CreateRunResponse)
async def create_run(request: CreateRunRequest) -> CreateRunResponse:
    settings = get_settings()
    run_id = f"record-{request.run_week.isoformat()}"
    client = await get_temporal_client()

    try:
        await client.start_workflow(
            ProductBatchWorkflow.run,
            ProductBatchInput(
                run_id=run_id,
                run_week=request.run_week.isoformat(),
                product_ids=request.product_ids,
            ),
            id=run_id,
            task_queue=settings.temporal_task_queue,
        )
    except WorkflowAlreadyStartedError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Workflow already exists for run_id {run_id}",
        ) from exc

    logger.info("Started workflow %s with %d product IDs", run_id, len(request.product_ids))
    return CreateRunResponse(run_id=run_id, workflow_id=run_id, status="STARTED")


@app.get("/runs/{run_id}", response_model=RunSummaryResponse)
def read_run(run_id: str) -> RunSummaryResponse:
    summary = get_run_summary(run_id)
    if summary is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return RunSummaryResponse.model_validate(summary)
