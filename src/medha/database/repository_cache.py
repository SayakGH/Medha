import time

from uuid import uuid4
from pathlib import Path

from medha.database.disk_cache import DiskCache


class RepositoryCache:

    def __init__(self, directory="data/repository_cache"):

        self.cache = DiskCache(
            db_path=Path(directory) / "cache.db"
        )

        self.metadata_namespace = "repository:metadata"


    def _global_generation(self):

        return self.cache.get(
            namespace=self.metadata_namespace,
            data="global_generation"
        ) or "initial"


    def _generation(self, namespace):

        return self.cache.get(
            namespace=self.metadata_namespace,
            data=f"generation:{namespace}"
        ) or "initial"


    def get_or_load(
        self,
        namespace,
        key,
        loader,
        ttl=300
    ):

        global_generation = self._global_generation()

        generation = self._generation(namespace)

        cache_key = f"{global_generation}:{generation}:{key}"

        cache_namespace = f"repository:data:{namespace}"

        cached = self.cache.get(
            namespace=cache_namespace,
            data=cache_key
        )

        if cached is not None:

            if cached["expires_at"] > time.time():
                return cached["value"]

        result = loader()

        self.cache.set(
            namespace=cache_namespace,
            data=cache_key,
            value={
                "value": result,
                "expires_at": time.time() + ttl
            }
        )

        return result


    def invalidate(self, namespace):

        self.cache.set(
            namespace=self.metadata_namespace,
            data=f"generation:{namespace}",
            value=uuid4().hex
        )


    def clear(self):

        self.cache.set(
            namespace=self.metadata_namespace,
            data="global_generation",
            value=uuid4().hex
        )


repository_cache = RepositoryCache()