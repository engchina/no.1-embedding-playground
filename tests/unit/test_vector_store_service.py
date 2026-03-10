"""Tests for vector store search constraints and diagnostics."""

import numpy as np
import pytest

from playground.app.services.vector_store_service import Document, VectorStore


def test_exact_match_boost_supports_exclusion(monkeypatch):
    store = VectorStore()
    store._documents = {
        "a": Document(
            id="a",
            text="世帯管理番号について説明します",
            embedding=np.array([1.0, 0.0], dtype=np.float32),
        ),
        "b": Document(
            id="b",
            text="世帯番号だけを説明します",
            embedding=np.array([0.9, 0.1], dtype=np.float32),
        ),
    }

    monkeypatch.setattr(
        "playground.app.services.vector_store_service.embedding_service.generate_embeddings",
        lambda texts, input_type="SEARCH_QUERY": np.array([[1.0, 0.0]], dtype=np.float32),
    )

    results = store.search_with_exact_match_boost(
        query="世帯管理番号",
        exact_phrases=["世帯管理番号"],
        exclude_phrases=["世帯番号"],
        top_k=5,
        exact_boost=0.2,
    )

    assert len(results) == 1
    assert results[0]["id"] == "a"
    assert results[0]["matched_exact_phrases"] == ["世帯管理番号"]


def test_weighted_search_can_require_keywords(monkeypatch):
    store = VectorStore()
    store._documents = {
        "a": Document(
            id="a",
            text="標準準拠版 地方公共団体システム 共同利用方式",
            embedding=np.array([1.0, 0.0], dtype=np.float32),
        ),
        "b": Document(
            id="b",
            text="標準準拠版 ガバメントクラウド利用時のシステム構成",
            embedding=np.array([0.8, 0.2], dtype=np.float32),
        ),
    }

    monkeypatch.setattr(
        "playground.app.services.vector_store_service.embedding_service.generate_embeddings",
        lambda texts, input_type="SEARCH_QUERY": np.array(
            [[1.0, 0.0], [0.7, 0.3], [0.6, 0.4], [0.9, 0.1]], dtype=np.float32
        ),
    )

    results = store.search_with_weighted_keywords(
        keywords=[
            "標準準拠版",
            "地方公共団体システム",
            "ガバメントクラウド利用時のシステム構成",
            "共同利用方式",
        ],
        weights=[1, 1, 1, 3],
        required_keywords=["共同利用方式"],
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["id"] == "a"
    assert results[0]["matched_required_keywords"] == ["共同利用方式"]


def test_explain_query_match_returns_component_breakdown(monkeypatch):
    store = VectorStore()
    store._documents = {
        "a": Document(
            id="a",
            text="世帯番号を保持する項目です",
            embedding=np.array([1.0, 0.0], dtype=np.float32),
        ),
    }

    monkeypatch.setattr(
        "playground.app.services.vector_store_service.embedding_service.generate_embeddings",
        lambda texts, input_type="SEARCH_QUERY": np.array(
            [[1.0, 0.0], [0.9, 0.1], [0.1, 0.9]], dtype=np.float32
        ),
    )

    diagnostics = store.explain_query_match(
        query="世帯管理番号",
        decomposition={"morphemes": ["世帯", "番号"], "bigrams": ["世帯", "番号"]},
        top_k=3,
    )

    assert len(diagnostics) == 1
    assert diagnostics[0]["matched_units"] == ["世帯", "番号"]
    assert diagnostics[0]["contains_full_query"] is False
    assert diagnostics[0]["bigram_coverage"] == 1.0
    assert [score["unit"] for score in diagnostics[0]["component_scores"]] == ["世帯", "番号"]
    assert diagnostics[0]["component_scores"][0]["similarity"] == pytest.approx(1.0)
    assert diagnostics[0]["component_scores"][1]["similarity"] == pytest.approx(0.993884, abs=1e-6)
    assert diagnostics[0]["top_component_scores"][0]["unit"] in {"世帯", "番号"}


def test_weighted_search_requires_positive_weights():
    store = VectorStore()

    with pytest.raises(ValueError, match="weights must be positive"):
        store.search_with_weighted_keywords(
            keywords=["a"],
            weights=[0],
            top_k=5,
        )
