from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from temporalio.client import Client
from temporalio.worker import Worker, WorkerDeploymentConfig, WorkerDeploymentVersion

from app.activities import (
    create_run_activity,
    insert_run_items_activity,
    process_product,
    update_product_status_activity,
    update_run_status_activity,
)
from app.config import get_settings
from app.workflows import ProductBatchWorkflow


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    client = await Client.connect(
        settings.temporal_address,
        namespace=settings.temporal_namespace,
    )
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[ProductBatchWorkflow],
        activities=[
            create_run_activity,
            insert_run_items_activity,
            process_product,
            update_product_status_activity,
            update_run_status_activity,
        ],
        activity_executor=ThreadPoolExecutor(max_workers=20),
        deployment_config=WorkerDeploymentConfig(
            version=WorkerDeploymentVersion(
                deployment_name=settings.temporal_task_queue,
                build_id="1.0.0",
            ),
            use_worker_versioning=True,
        ),
    )
    logging.info("Worker polling task queue %s", settings.temporal_task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
