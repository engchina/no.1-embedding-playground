"""Tests for embedding service helpers."""

import numpy as np

from playground.app.services import embedding_service


def test_generate_image_embeddings_processes_one_image_per_request(monkeypatch):
    calls = []

    def fake_generate_embeddings(texts, input_type="SEARCH_QUERY", use_cache=True):
        calls.append((texts, input_type, use_cache))
        return np.array([[float(len(calls)), 0.0]], dtype=np.float32)

    monkeypatch.setattr(embedding_service, "generate_embeddings", fake_generate_embeddings)

    result = embedding_service.generate_image_embeddings(
        [
            "data:image/png;base64,QUJD",
            "REVG",
        ],
        use_cache=False,
    )

    assert calls == [
        (["data:image/png;base64,QUJD"], "IMAGE", False),
        (["REVG"], "IMAGE", False),
    ]
    np.testing.assert_array_equal(
        result,
        np.array(
            [
                [1.0, 0.0],
                [2.0, 0.0],
            ],
            dtype=np.float32,
        ),
    )
