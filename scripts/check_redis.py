"""Check Redis connectivity and RQ document_ingestion queue status."""

import sys

from medha.config import REDIS_HOSTNAME, REDIS_SSL, TLS_PORT
from medha.database.redis_client import get_document_queue, get_redis_client


def check_redis() -> int:
    """Ping Redis and inspect the document_ingestion queue."""
    print(f"Connecting to Redis at {REDIS_HOSTNAME}:{TLS_PORT} (ssl={REDIS_SSL})...")
    try:
        client = get_redis_client()
        pong = client.ping()
        queue = get_document_queue()
        print(f"Redis ping: {pong}")
        print(f"Queue '{queue.name}' count: {len(queue)}")
        return 0
    except Exception as exc:
        print(f"Redis connection failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(check_redis())
