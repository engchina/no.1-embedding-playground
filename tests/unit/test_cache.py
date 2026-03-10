"""Tests for embedding cache."""

import numpy as np

from playground.src.playground.cache import EmbeddingCache


def test_cache_put_get():
    cache = EmbeddingCache(max_size=10)
    emb = np.array([1.0, 2.0, 3.0])
    cache.put("hello", emb)
    result = cache.get("hello")
    assert result is not None
    np.testing.assert_array_equal(result, emb)


def test_cache_miss():
    cache = EmbeddingCache(max_size=10)
    assert cache.get("missing") is None


def test_cache_eviction():
    cache = EmbeddingCache(max_size=3)
    for i in range(5):
        cache.put(f"text_{i}", np.array([float(i)]))
    # First two should be evicted
    assert cache.get("text_0") is None
    assert cache.get("text_1") is None
    assert cache.get("text_4") is not None


def test_cache_stats():
    cache = EmbeddingCache(max_size=10)
    cache.put("a", np.array([1.0]))
    cache.get("a")  # hit
    cache.get("b")  # miss
    stats = cache.stats
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == 0.5


def test_cache_namespace_isolated():
    cache = EmbeddingCache(max_size=10)
    query_emb = np.array([1.0, 0.0])
    image_emb = np.array([0.0, 1.0])

    cache.put("same", query_emb, namespace="embedding:SEARCH_QUERY")
    cache.put("same", image_emb, namespace="embedding:IMAGE")

    np.testing.assert_array_equal(
        cache.get("same", namespace="embedding:SEARCH_QUERY"), query_emb
    )
    np.testing.assert_array_equal(
        cache.get("same", namespace="embedding:IMAGE"), image_emb
    )
