from functools import lru_cache

from redis import Redis
from rq import Queue

from medha.config import (
    REDIS_HOSTNAME,
    TLS_PORT,
    REDIS_ACCESS_KEY,
    REDIS_SSL,
)


@lru_cache(maxsize=1)
def get_redis_client() -> Redis:
    """
    Create and cache a Redis client instance.
    """
    return Redis(
        host=REDIS_HOSTNAME,
        port=TLS_PORT,
        password=REDIS_ACCESS_KEY,
        ssl=REDIS_SSL,
        decode_responses=False,
        socket_connect_timeout=10,
    )


@lru_cache(maxsize=1)
def get_document_queue() -> Queue:
    """
    Create and cache the document ingestion queue.
    """
    return Queue(
        name="document_ingestion",
        connection=get_redis_client(),
        default_timeout=1800,
    )