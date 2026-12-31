import os
from functools import lru_cache

import redis


@lru_cache
def get_redis_client():
    return redis.Redis(
        host=os.environ["REDIS_HOST"],
        port=int(os.getenv("REDIS_PORT", "10000")),
        password=os.environ["REDIS_PASSWORD"],
        ssl=os.getenv("REDIS_SSL", "true").lower() == "true",
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )