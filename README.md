# Product Temporal App

Python application that starts a Temporal workflow from FastAPI, calls an external product API in Temporal activities, and stores business status and product details in Oracle.

## Project Layout

```text
product-temporal-app/
app/
  __init__.py
  config.py
  settings.py
  models.py
  oracle_db.py
  activities.py
  workflows.py
  worker_app.py
  api_app.py
sql/
  oracle_schema.sql
requirements.txt
Dockerfile
docker-compose.prod.yml
README.md
```

## Install

```bash
cd product-temporal-app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Configuration is resolved in this order:

1. Environment variables
2. `.env`
3. Fallback values in `app/settings.py`

Optional `.env`:

```bash
TEMPORAL_ADDRESS=localhost:7233
TEMPORAL_NAMESPACE=default
TEMPORAL_TASK_QUEUE=product-task-queue
EXTERNAL_PRODUCT_API_BASE_URL=http://localhost:8081/api/data/products
ORACLE_USER=your_user
ORACLE_PASSWORD=your_password
ORACLE_DSN=localhost:1521/XEPDB1
API_HOST=0.0.0.0
API_PORT=8080
```

## Create Oracle Tables

Connect to Oracle as your application user and run:

```bash
sqlplus your_user/your_password@localhost:1521/XEPDB1 @sql/oracle_schema.sql
```

Or run the SQL in `sql/oracle_schema.sql` from your preferred Oracle SQL client.

## Start Temporal Server

Use your existing Docker setup. The application expects Temporal to be available at:

```text
localhost:7233
```

Temporal persistence can use PostgreSQL, but product business data is stored only in Oracle.

## Start Worker

```bash
python -m app.worker_app
```

The worker polls:

```text
product-task-queue
```

## Start API

```bash
uvicorn app.api_app:app --host 0.0.0.0 --port 8080
```

## Production Docker Compose

Create a production environment file:

```bash
cp .env.production.example .env.production
```

Edit `.env.production` and set real values for:

- `TEMPORAL_POSTGRES_HOST`
- `TEMPORAL_POSTGRES_PORT`
- `TEMPORAL_POSTGRES_USER`
- `TEMPORAL_POSTGRES_PASSWORD`
- `EXTERNAL_PRODUCT_API_BASE_URL`
- `ORACLE_USER`
- `ORACLE_PASSWORD`
- `ORACLE_DSN`

Build and start the production stack:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
```

Services:

- `api`: FastAPI starter service on `http://localhost:8080`
- `worker`: Temporal worker polling `product-task-queue`
- `temporal`: Temporal Server on `localhost:7233`
- `temporal-ui`: Temporal UI on `http://localhost:8233`

Temporal uses the external Postgres configured with `TEMPORAL_POSTGRES_HOST` and `TEMPORAL_POSTGRES_PORT`.

For local testing only, you can start the bundled Postgres container profile:

```bash
TEMPORAL_POSTGRES_HOST=temporal-postgres \
docker compose --env-file .env.production -f docker-compose.prod.yml --profile local-postgres up -d --build
```

Oracle is treated as an external production database and is configured with `ORACLE_DSN`. Product business data is not stored in Temporal PostgreSQL.

View logs:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml logs -f api worker temporal
```

Stop the stack:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

## Start a Run

```bash
curl -X POST http://localhost:8080/runs \
  -H "Content-Type: application/json" \
  -d '{
    "run_week": "2026-06-25",
    "product_ids": [1, 2, 3, 4, 5, 999]
  }'
```

Response:

```json
{
  "run_id": "record-2026-06-25",
  "workflow_id": "record-2026-06-25",
  "status": "STARTED"
}
```

## Check Run Status

```bash
curl http://localhost:8080/runs/record-2026-06-25
```

The status endpoint reads Oracle and returns the run status, item counts, and per-product statuses.

## Behavior

The FastAPI service starts one `ProductBatchWorkflow` per submitted run. The workflow creates the Oracle run record, inserts all requested product IDs as `PENDING`, and processes products with a concurrency limit of 10.

All external side effects happen in activities:

- Oracle writes and reads
- External product API calls

Product statuses move through:

- `PENDING`
- `PROCESSING`
- `SUCCESS`
- `FAILED`
- `NOT_FOUND`
- `BAD_REQUEST`

HTTP 404 and 400 are non-retryable. HTTP 429, 500, 502, 503, 504, network errors, connection failures, and timeouts are retried by Temporal with:

- initial interval: 2 seconds
- backoff coefficient: 2.0
- maximum interval: 60 seconds
- maximum attempts: 5

The final run status is:

- `COMPLETED` when all products succeed
- `COMPLETED_WITH_ERRORS` when some products fail
- `FAILED` when all products fail
