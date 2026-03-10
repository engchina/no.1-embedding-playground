"""Tests for API blueprint helpers."""

import numpy as np

from playground.application import create_app
from playground.app.blueprints.api.api_blueprint import _build_heatmap_response
from playground.app.services.vector_store_service import get_store


def test_build_heatmap_response_summarizes_pairs():
    response = _build_heatmap_response(
        ["A", "B", "C"],
        np.array(
            [
                [1.0, 0.9, 0.3],
                [0.9, 1.0, 0.5],
                [0.3, 0.5, 1.0],
            ],
            dtype=np.float32,
        ),
    )

    assert response["summary"]["pair_count"] == 3
    assert response["summary"]["average_similarity"] == 0.566667
    assert response["summary"]["strongest_pair"]["text_a"] == "A"
    assert response["summary"]["strongest_pair"]["text_b"] == "B"
    assert response["summary"]["weakest_pair"]["text_a"] == "A"
    assert response["summary"]["weakest_pair"]["text_b"] == "C"
    assert response["pairs"][0]["similarity"] == 0.9


def test_heatmap_endpoint_filters_blank_texts(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array(
            [
                [1.0, 0.0],
                [0.5, 0.5],
            ],
            dtype=np.float32,
        ),
    )
    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.compute_umap_projection",
        lambda embeddings, labels, types=None, n_neighbors=5, min_dist=0.3, n_components=2: [],
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/heatmap",
            json={"texts": ["世帯管理番号", "  ", "世帯番号"]},
        )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["texts"] == ["世帯管理番号", "世帯番号"]
    assert payload["data"]["summary"]["pair_count"] == 1


def test_visual_endpoint_returns_rewrite_analysis(monkeypatch):
    app = create_app()
    app.testing = True
    get_store().clear()

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array(
            [
                [1.0, 0.0],
                [0.0, 1.0],
                [1.0, 0.0],
                [0.9, 0.1],
                [0.1, 0.9],
            ],
            dtype=np.float32,
        ),
    )
    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.compute_umap_projection",
        lambda embeddings, labels, types=None, n_neighbors=5, min_dist=0.3, n_components=2: [],
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/visual",
            json={
                "query": "赤字",
                "rewrite_candidates": ["赤い色の文字"],
                "compare_texts": ["赤字で記載された注意事項", "赤字決算", "赤色で強調された文字"],
            },
        )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["rewrite_analysis"]["prompts"] == ["赤字", "赤い色の文字"]
    assert payload["data"]["rewrite_analysis"]["targets"] == [
        "赤字で記載された注意事項",
        "赤字決算",
        "赤色で強調された文字",
    ]
    assert payload["data"]["rewrite_analysis"]["best_prompt"]["prompt"] == "赤字"
    assert payload["data"]["similarity_analysis"][0]["text"] == "赤字で記載された注意事項"


def test_delimiters_endpoint_returns_display_labels(monkeypatch):
    app = create_app()
    app.testing = True
    get_store().clear()

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array(
            [
                [1.0, 0.0],
                [0.95, 0.05],
                [0.9, 0.1],
                [0.85, 0.15],
                [0.8, 0.2],
                [0.75, 0.25],
                [0.7, 0.3],
                [0.65, 0.35],
                [0.6, 0.4],
            ],
            dtype=np.float32,
        ),
    )
    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.compute_umap_projection",
        lambda embeddings, labels, types=None, n_neighbors=5, min_dist=0.3, n_components=2: [],
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/delimiters",
            json={"keywords": ["標準準拠版", "共同利用方式"]},
        )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["delimiter_catalog"][0]["delimiter"] == "half_space"
    assert payload["data"]["delimiter_catalog"][0]["delimiter_symbol"] == " "
    assert payload["data"]["delimiter_catalog"][0]["delimiter_display"] == 'half_space (" ")'
    assert payload["data"]["delimiter_analysis"][4]["delimiter_display"] == 'newline ("\\n")'
    assert payload["data"]["similarity_matrix"]["labels"][7] == 'pipe ("|")'


def test_visual_endpoint_returns_image_similarity(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array(
            [
                [1.0, 0.0],
                [0.9, 0.1],
                [0.1, 0.9],
            ],
            dtype=np.float32,
        ),
    )
    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_image_embeddings",
        lambda images: np.array(
            [
                [1.0, 0.0],
                [0.0, 1.0],
            ],
            dtype=np.float32,
        ),
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/visual",
            json={
                "query": "赤字",
                "rewrite_candidates": ["赤い文字で強調された注意書き", "通常の本文"],
                "images": [
                    "data:image/png;base64,QUJD",
                    "data:image/png;base64,REVG",
                ],
                "image_labels": ["赤字の注意書き", "通常スライド"],
            },
        )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["mode"] == "image"
    assert payload["data"]["image_similarity_analysis"][0]["image_label"] == "赤字の注意書き"
    assert payload["data"]["prompt_image_analysis"]["images"][1]["label"] == "通常スライド"


def test_visual_endpoint_rejects_invalid_image_input(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array([[1.0, 0.0]], dtype=np.float32),
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/visual",
            json={
                "query": "赤字",
                "images": ["not-base64"],
            },
        )

    payload = response.get_json()
    assert response.status_code == 400
    assert payload["errorMessages"] == ["Invalid base64 image input"]


def test_visual_endpoint_returns_json_when_image_embedding_fails(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_embeddings",
        lambda texts: np.array([[1.0, 0.0]], dtype=np.float32),
    )

    def _raise(_images):
        raise RuntimeError("boom")

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.embedding_service.generate_image_embeddings",
        _raise,
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/visual",
            json={
                "query": "赤字",
                "images": ["data:image/png;base64,QUJD"],
            },
        )

    payload = response.get_json()
    assert response.status_code == 502
    assert (
        payload["errorMessages"][0]
        == "画像埋め込みの生成に失敗しました。画像形式または OCI の埋め込み設定を確認してください。"
    )


def test_weighting_example_endpoint_returns_both_result_sets(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.VectorStore.add_documents",
        lambda self, texts, metadatas=None, source="": ["a", "b", "c", "d"],
    )
    def _fake_weighted_search(
        self, keywords, weights, top_k=5, required_keywords=None, min_required_matches=None
    ):
        if weights == [1.0, 1.0, 1.0, 1.0]:
            return [
                {
                    "id": "a",
                    "text": "標準準拠版の地方公共団体システムをガバメントクラウド上で運用する構成です。",
                    "weighted_similarity": 0.91,
                    "per_keyword_scores": {"標準準拠版": 0.97},
                    "matched_keywords": ["標準準拠版", "地方公共団体システム"],
                    "missing_keywords": ["共同利用方式"],
                    "metadata": {"title": "例示スライド A"},
                }
            ]
        return [
            {
                "id": "c",
                "text": "共同利用方式を前提としたガバメントクラウド利用時のシステム構成です。",
                "weighted_similarity": 0.95,
                "per_keyword_scores": {"共同利用方式": 0.98},
                "matched_keywords": ["共同利用方式"],
                "missing_keywords": [],
                "metadata": {"title": "例示スライド C"},
            }
        ]

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.VectorStore.search_with_weighted_keywords",
        _fake_weighted_search,
    )

    with app.test_client() as client:
        response = client.get("/api/v1/experiments/weighting/example")

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["corpus"][0]["title"] == "例示スライド A"
    assert payload["data"]["scenarios"][0]["name"] == "設定 A: 均等重み"
    assert payload["data"]["scenarios"][0]["results"][0]["metadata"]["title"] == "例示スライド A"
    assert payload["data"]["scenarios"][1]["results"][0]["metadata"]["title"] == "例示スライド C"


def test_weighting_example_endpoint_accepts_custom_scenarios(monkeypatch):
    app = create_app()
    app.testing = True

    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.VectorStore.add_documents",
        lambda self, texts, metadatas=None, source="": ["a", "b", "c", "d"],
    )
    monkeypatch.setattr(
        "playground.app.blueprints.api.api_blueprint.VectorStore.search_with_weighted_keywords",
        lambda self, keywords, weights, top_k=5, required_keywords=None, min_required_matches=None: [
            {
                "id": "x",
                "text": "共同利用方式を強く評価した結果です。",
                "weighted_similarity": 0.88,
                "per_keyword_scores": {keywords[-1]: 0.99},
                "matched_keywords": [keywords[-1]],
                "missing_keywords": keywords[:-1],
                "metadata": {"title": "比較結果"},
            }
        ],
    )

    with app.test_client() as client:
        response = client.post(
            "/api/v1/experiments/weighting/example",
            json={
                "scenarios": [
                    {
                        "id": "left",
                        "name": "設定 A",
                        "keywords": ["標準準拠版", "共同利用方式"],
                        "weights": [1, 1],
                    },
                    {
                        "id": "right",
                        "name": "設定 B",
                        "keywords": ["標準準拠版", "共同利用方式"],
                        "weights": [1, 5],
                    },
                ]
            },
        )

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["data"]["scenarios"][0]["id"] == "left"
    assert payload["data"]["scenarios"][1]["weights"] == [1, 5]
    assert payload["data"]["scenarios"][1]["results"][0]["metadata"]["title"] == "比較結果"
