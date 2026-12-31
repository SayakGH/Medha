import json
import math

from medha.database.redis_client import get_redis_client


class SemanticCache:
    def __init__(self, threshold=0.80):
        self.client = get_redis_client()
        self.threshold = threshold

    def cosine_similarity(self, a, b):
        if len(a) != len(b) or not a:
            return 0.0

        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(y * y for y in b))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot / (norm_a * norm_b)

    def get(self, namespace, embedding):
        key = f"semantic:{namespace}"

        cached = self.client.get(key)

        if cached is None:
            return None

        entries = json.loads(cached)

        best_score = self.threshold
        best_value = None

        for entry in entries:
            similarity = self.cosine_similarity(
                embedding,
                entry["embedding"]
            )

            if similarity >= best_score:
                best_score = similarity
                best_value = entry["value"]

        return best_value

    def set(self, namespace, query, embedding, value):
        key = f"semantic:{namespace}"

        cached = self.client.get(key)

        entries = json.loads(cached) if cached else []

        entries.append({
            "query": query,
            "embedding": embedding,
            "value": value,
        })

        self.client.set(
            key,
            json.dumps(entries),
            ex=86400,
        )