"""Embedding cache - LRU with thread safety (same pattern as reference)"""

import hashlib
import threading
from collections import OrderedDict

import numpy as np


class EmbeddingCache:
    """Thread-safe LRU cache for embeddings."""

    def __init__(self, max_size: int = 10000):
        self._max_size = max_size
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    @staticmethod
    def _make_key(text: str, namespace: str = "default") -> str:
        payload = f"{namespace}:{text}"
        return hashlib.md5(payload.encode("utf-8")).hexdigest()

    def get(self, text: str, namespace: str = "default") -> np.ndarray | None:
        key = self._make_key(text, namespace)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                self._hits += 1
                return self._cache[key]
            self._misses += 1
            return None

    def put(
        self, text: str, embedding: np.ndarray, namespace: str = "default"
    ) -> None:
        key = self._make_key(text, namespace)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            else:
                if len(self._cache) >= self._max_size:
                    self._cache.popitem(last=False)
            self._cache[key] = embedding

    @property
    def hit_rate(self) -> float:
        total = self._hits + self._misses
        return self._hits / total if total > 0 else 0.0

    @property
    def stats(self) -> dict:
        with self._lock:
            return {
                "size": len(self._cache),
                "max_size": self._max_size,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(self.hit_rate, 4),
            }

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0
