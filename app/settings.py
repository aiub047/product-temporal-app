"""Fallback application settings.

Environment variables override these values. Keep local development defaults here
instead of hardcoding credentials or URLs in config.py.
"""

TEMPORAL_ADDRESS = "localhost:7233"
TEMPORAL_NAMESPACE = "default"
TEMPORAL_TASK_QUEUE = "product-task-queue"

EXTERNAL_PRODUCT_API_BASE_URL = "http://localhost:8081/api/data/products"

ORACLE_USER = "temporal_app"
ORACLE_PASSWORD = "secret_2"
ORACLE_DSN = "localhost:1521/XE"

API_HOST = "0.0.0.0"
API_PORT = 8080

