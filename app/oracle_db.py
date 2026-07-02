from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterator

import oracledb

from app.config import get_settings
from app.models import (
    ITEM_STATUS_PENDING,
    RUN_STATUS_RUNNING,
    to_jsonable,
)

logger = logging.getLogger(__name__)


def get_connection() -> oracledb.Connection:
    settings = get_settings()
    return oracledb.connect(
        user=settings.oracle_user,
        password=settings.oracle_password,
        dsn=settings.oracle_dsn,
    )


@contextmanager
def connection_scope() -> Iterator[oracledb.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _as_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _read_lob(value: Any) -> Any:
    if hasattr(value, "read"):
        return value.read()
    return value


def create_run(run_id: str, run_week: str | date) -> None:
    sql = """
        MERGE INTO product_run dst
        USING (
            SELECT :run_id AS run_id, :run_week AS run_week FROM dual
        ) src
        ON (dst.run_id = src.run_id)
        WHEN NOT MATCHED THEN
            INSERT (run_id, run_week, status, created_at, updated_at)
            VALUES (src.run_id, src.run_week, :status, SYSTIMESTAMP, SYSTIMESTAMP)
    """
    with connection_scope() as conn:
        conn.cursor().execute(
            sql,
            run_id=run_id,
            run_week=_as_date(run_week),
            status=RUN_STATUS_RUNNING,
        )


def insert_run_items(run_id: str, product_ids: list[int]) -> None:
    unique_ids = sorted(set(product_ids))
    sql = """
        MERGE INTO product_run_item dst
        USING (
            SELECT :run_id AS run_id, :product_id AS product_id FROM dual
        ) src
        ON (dst.run_id = src.run_id AND dst.product_id = src.product_id)
        WHEN NOT MATCHED THEN
            INSERT (
                run_id, product_id, status, attempt_count, created_at, updated_at
            )
            VALUES (
                src.run_id, src.product_id, :status, 0, SYSTIMESTAMP, SYSTIMESTAMP
            )
    """
    rows = [
        {"run_id": run_id, "product_id": product_id, "status": ITEM_STATUS_PENDING}
        for product_id in unique_ids
    ]
    if not rows:
        return
    with connection_scope() as conn:
        conn.cursor().executemany(sql, rows)


def update_run_status(run_id: str, status: str) -> None:
    completed_sql = "completed_at = CASE WHEN :status <> 'RUNNING' THEN SYSTIMESTAMP ELSE completed_at END,"
    sql = f"""
        UPDATE product_run
        SET status = :status,
            {completed_sql}
            updated_at = SYSTIMESTAMP
        WHERE run_id = :run_id
    """
    with connection_scope() as conn:
        conn.cursor().execute(sql, run_id=run_id, status=status)


def update_product_status(
    run_id: str,
    product_id: int,
    status: str,
    error_message: str | None = None,
) -> None:
    sql = """
        UPDATE product_run_item
        SET status = :status,
            error_message = :error_message,
            updated_at = SYSTIMESTAMP
        WHERE run_id = :run_id AND product_id = :product_id
    """
    with connection_scope() as conn:
        conn.cursor().execute(
            sql,
            run_id=run_id,
            product_id=product_id,
            status=status,
            error_message=error_message,
        )


def increment_attempt_count(run_id: str, product_id: int) -> None:
    sql = """
        UPDATE product_run_item
        SET attempt_count = attempt_count + 1,
            updated_at = SYSTIMESTAMP
        WHERE run_id = :run_id AND product_id = :product_id
    """
    with connection_scope() as conn:
        conn.cursor().execute(sql, run_id=run_id, product_id=product_id)


def save_product_details(run_id: str, product_data: dict[str, Any]) -> None:
    product_id = int(product_data["id"])
    tags_json = json.dumps(product_data.get("tags", []), default=to_jsonable)
    raw_payload = json.dumps(product_data, default=to_jsonable)
    release_date = product_data.get("releaseDate")

    sql = """
        MERGE INTO product_details dst
        USING (
            SELECT :run_id AS run_id, :product_id AS product_id FROM dual
        ) src
        ON (dst.run_id = src.run_id AND dst.product_id = src.product_id)
        WHEN MATCHED THEN UPDATE SET
            name = :name,
            sku = :sku,
            category = :category,
            brand = :brand,
            description = :description,
            price = :price,
            currency = :currency,
            stock_quantity = :stock_quantity,
            rating = :rating,
            review_count = :review_count,
            weight_kg = :weight_kg,
            tags_json = :tags_json,
            supplier = :supplier,
            release_date = :release_date,
            active = :active,
            raw_payload = :raw_payload,
            updated_at = SYSTIMESTAMP
        WHEN NOT MATCHED THEN INSERT (
            run_id, product_id, name, sku, category, brand, description, price,
            currency, stock_quantity, rating, review_count, weight_kg, tags_json,
            supplier, release_date, active, raw_payload, created_at, updated_at
        ) VALUES (
            :run_id, :product_id, :name, :sku, :category, :brand, :description,
            :price, :currency, :stock_quantity, :rating, :review_count,
            :weight_kg, :tags_json, :supplier, :release_date, :active,
            :raw_payload, SYSTIMESTAMP, SYSTIMESTAMP
        )
    """
    params = {
        "run_id": run_id,
        "product_id": product_id,
        "name": product_data.get("name"),
        "sku": product_data.get("sku"),
        "category": product_data.get("category"),
        "brand": product_data.get("brand"),
        "description": product_data.get("description"),
        "price": product_data.get("price"),
        "currency": product_data.get("currency"),
        "stock_quantity": product_data.get("stockQuantity"),
        "rating": product_data.get("rating"),
        "review_count": product_data.get("reviewCount"),
        "weight_kg": product_data.get("weightKg"),
        "tags_json": tags_json,
        "supplier": product_data.get("supplier"),
        "release_date": date.fromisoformat(release_date) if release_date else None,
        "active": 1 if product_data.get("active") else 0,
        "raw_payload": raw_payload,
    }
    with connection_scope() as conn:
        conn.cursor().execute(sql, params)


def get_run_summary(run_id: str) -> dict[str, Any] | None:
    with connection_scope() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT run_id, run_week, status
            FROM product_run
            WHERE run_id = :run_id
            """,
            run_id=run_id,
        )
        run_row = cursor.fetchone()
        if run_row is None:
            return None

        cursor.execute(
            """
            SELECT product_id, status, error_message, attempt_count, created_at, updated_at
            FROM product_run_item
            WHERE run_id = :run_id
            ORDER BY product_id
            """,
            run_id=run_id,
        )
        items = [
            {
                "product_id": int(row[0]),
                "status": row[1],
                "error_message": _read_lob(row[2]),
                "attempt_count": int(row[3] or 0),
                "created_at": row[4],
                "updated_at": row[5],
            }
            for row in cursor.fetchall()
        ]

    total = len(items)
    succeeded = sum(1 for item in items if item["status"] == "SUCCESS")
    failed = sum(
        1
        for item in items
        if item["status"] in {"FAILED", "NOT_FOUND", "BAD_REQUEST"}
    )
    pending = sum(
        1
        for item in items
        if item["status"] in {"PENDING", "PROCESSING"}
    )

    return {
        "run_id": run_row[0],
        "run_week": run_row[1],
        "status": run_row[2],
        "total_product_ids": total,
        "succeeded": succeeded,
        "failed": failed,
        "pending": pending,
        "items": items,
    }

