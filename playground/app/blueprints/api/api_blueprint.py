"""API Blueprint - endpoints for answering Q2-Q6 RAG behavior questions."""

import logging

from flask import Blueprint, request

from playground import config
from playground.app.services import document_service, embedding_service
from playground.app.services.vector_store_service import VectorStore, get_store
from playground.app.util.response import error, success

logger = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__)

WEIGHTING_EXAMPLE_CORPUS = [
    {
        "title": "例示スライド A",
        "text": (
            "標準準拠版の地方公共団体システムにおける"
            "ガバメントクラウド利用時のシステム構成を説明したスライドです。"
            "共同利用方式には触れていません。"
        ),
    },
    {
        "title": "例示スライド B",
        "text": (
            "標準準拠版の地方公共団体システムで共同利用方式を採用する場合の"
            "費用配賦と運用分担を説明したスライドです。"
        ),
    },
    {
        "title": "例示スライド C",
        "text": (
            "共同利用方式を前提としたガバメントクラウド利用時のシステム構成と"
            "責任分界を整理したスライドです。"
        ),
    },
    {
        "title": "例示スライド D",
        "text": (
            "標準準拠版の地方公共団体システムを個別利用方式で構築する場合の"
            "参考構成を説明したスライドです。"
        ),
    },
]
WEIGHTING_EXAMPLE_KEYWORDS = [
    "標準準拠版",
    "地方公共団体システム",
    "ガバメントクラウド利用時のシステム構成",
    "共同利用方式",
]
WEIGHTING_EXAMPLE_SCENARIOS = [
    {
        "id": "balanced",
        "name": "設定 A: 均等重み",
        "description": (
            "4つのキーワードを同じ重みで扱う設定です。"
            "広く複数語に触れているスライドが上位に来やすくなります。"
        ),
        "keywords": WEIGHTING_EXAMPLE_KEYWORDS,
        "weights": [1.0, 1.0, 1.0, 1.0],
    },
    {
        "id": "priority_joint_use",
        "name": "設定 B: 「共同利用方式」を重視",
        "description": (
            "「共同利用方式」の重みを大きくした設定です。"
            "他の語を幅広く含む候補よりも、「共同利用方式」に触れている候補が上位に動きやすくなります。"
        ),
        "keywords": WEIGHTING_EXAMPLE_KEYWORDS,
        "weights": [1.0, 1.0, 1.0, 5.0],
    },
]


def _clean_strings(values) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    return [str(value).strip() for value in values if str(value).strip()]


def _clean_image_inputs(values) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    results = []
    for value in values:
        text = str(value).strip()
        if text:
            results.append(text)
    return results


def _delimiter_symbol_text(name: str, delim: str | None) -> str:
    if name == "brackets":
        return "「」"
    if delim == "\n":
        return "\\n"
    if delim == "\n\n":
        return "\\n\\n"
    if delim is None:
        return ""
    return delim


def _delimiter_display_text(name: str, delim: str | None) -> str:
    symbol = _delimiter_symbol_text(name, delim)
    return f'{name} ("{symbol}")'


def _build_heatmap_response(texts: list[str], sim_matrix) -> dict:
    pairs = []
    off_diagonal = []

    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            similarity = round(float(sim_matrix[i][j]), 6)
            pair = {
                "text_a": texts[i],
                "text_b": texts[j],
                "similarity": similarity,
                "distance": round(1.0 - similarity, 6),
            }
            pairs.append(pair)
            off_diagonal.append(similarity)

    pairs.sort(key=lambda item: item["similarity"], reverse=True)
    summary = {
        "average_similarity": round(sum(off_diagonal) / len(off_diagonal), 6),
        "strongest_pair": pairs[0],
        "weakest_pair": pairs[-1],
        "pair_count": len(pairs),
    }

    return {
        "texts": texts,
        "matrix": [[round(float(v), 6) for v in row] for row in sim_matrix],
        "pairs": pairs,
        "summary": summary,
    }


def _build_rewrite_analysis(prompts: list[str], targets: list[str]) -> dict:
    embeddings = embedding_service.generate_embeddings(prompts + targets)
    prompt_embeddings = embeddings[: len(prompts)]
    target_embeddings = embeddings[len(prompts) :]

    matrix = []
    prompt_strengths = []
    for prompt, prompt_embedding in zip(prompts, prompt_embeddings):
        row = []
        best_target = None
        best_similarity = -1.0
        total_similarity = 0.0
        for target, target_embedding in zip(targets, target_embeddings):
            similarity = float(
                embedding_service.cosine_similarity(prompt_embedding, target_embedding)
            )
            rounded_similarity = round(similarity, 6)
            row.append(rounded_similarity)
            total_similarity += similarity
            if similarity > best_similarity:
                best_similarity = similarity
                best_target = target

        matrix.append(row)
        prompt_strengths.append(
            {
                "prompt": prompt,
                "best_target": best_target,
                "max_similarity": round(best_similarity, 6),
                "average_similarity": round(total_similarity / len(targets), 6),
            }
        )

    prompt_strengths.sort(key=lambda item: item["max_similarity"], reverse=True)

    return {
        "prompts": prompts,
        "targets": targets,
        "matrix": matrix,
        "prompt_strengths": prompt_strengths,
        "best_prompt": prompt_strengths[0] if prompt_strengths else None,
    }


def _normalize_weights(weights: list[float]) -> list[float]:
    total_weight = sum(float(weight) for weight in weights)
    if total_weight <= 0:
        return []
    return [round(float(weight) / total_weight, 6) for weight in weights]


def _build_prompt_to_image_analysis(
    prompts: list[str], image_inputs: list[str], image_labels: list[str]
) -> dict:
    prompt_embeddings = embedding_service.generate_embeddings(prompts)
    image_embeddings = embedding_service.generate_image_embeddings(image_inputs)

    matrix = []
    prompt_strengths = []
    for prompt, prompt_embedding in zip(prompts, prompt_embeddings):
        row = []
        best_image = None
        best_similarity = -1.0
        total_similarity = 0.0
        for label, image_embedding in zip(image_labels, image_embeddings):
            similarity = float(
                embedding_service.cosine_similarity(prompt_embedding, image_embedding)
            )
            rounded_similarity = round(similarity, 6)
            row.append(rounded_similarity)
            total_similarity += similarity
            if similarity > best_similarity:
                best_similarity = similarity
                best_image = label
        matrix.append(row)
        prompt_strengths.append(
            {
                "prompt": prompt,
                "best_image": best_image,
                "max_similarity": round(best_similarity, 6),
                "average_similarity": round(total_similarity / len(image_labels), 6),
            }
        )

    prompt_strengths.sort(key=lambda item: item["max_similarity"], reverse=True)
    return {
        "prompts": prompts,
        "images": [{"label": label, "index": index} for index, label in enumerate(image_labels)],
        "matrix": matrix,
        "prompt_strengths": prompt_strengths,
        "best_prompt": prompt_strengths[0] if prompt_strengths else None,
    }


# ─── Health ───────────────────────────────────────────────────────────────────


@api_bp.route("/health", methods=["GET"])
def health():
    store = get_store()
    return success(
        {
            "status": "ok",
            "model": config.EMBEDDING_MODEL_ID,
            "dimension": config.EMBEDDING_DIMENSION,
            "documents": store.count,
            "cache": embedding_service.get_cache_stats(),
        }
    )


# ─── Document Store ──────────────────────────────────────────────────────────


@api_bp.route("/documents", methods=["POST"])
def add_documents():
    """Add documents to the vector store."""
    body = request.get_json(silent=True) or {}
    texts = _clean_strings(body.get("texts", []))
    source = body.get("source", "manual")
    chunk_method = body.get("chunk_method")
    chunk_size = body.get("chunk_size", 500)
    chunk_overlap = body.get("chunk_overlap", 50)

    if not texts:
        return error("texts is required")

    all_chunks = []
    chunk_info = []
    for text in texts:
        if chunk_method == "sentences":
            chunks = document_service.chunk_by_sentences(text, chunk_size, chunk_overlap)
        elif chunk_method == "characters":
            chunks = document_service.chunk_by_characters(text, chunk_size, chunk_overlap)
        elif chunk_method == "paragraphs":
            chunks = document_service.chunk_by_paragraphs(text)
        elif chunk_method == "slides":
            chunks = document_service.chunk_by_slides(text)
        else:
            chunks = [text]
        chunk_info.append({"original_length": len(text), "chunks": len(chunks)})
        all_chunks.extend(chunks)

    store = get_store()
    ids = store.add_documents(all_chunks, source=source)

    return success(
        {
            "added": len(ids),
            "ids": ids,
            "chunk_method": chunk_method,
            "chunk_info": chunk_info,
            "total_documents": store.count,
        }
    )


@api_bp.route("/documents", methods=["GET"])
def list_documents():
    store = get_store()
    return success({"documents": store.list_documents(), "total": store.count})


@api_bp.route("/documents", methods=["DELETE"])
def clear_documents():
    store = get_store()
    store.clear()
    return success({"message": "All documents cleared"})


# ─── Heatmap / Similarity Overview ──────────────────────────────────────────


@api_bp.route("/experiments/heatmap", methods=["POST"])
def experiment_heatmap():
    """Compare multiple texts and return a similarity heatmap payload."""
    body = request.get_json(silent=True) or {}
    texts = _clean_strings(body.get("texts", []))

    if len(texts) < 2:
        return error("At least 2 texts required")

    embeddings = embedding_service.generate_embeddings(texts)
    sim_matrix = embedding_service.pairwise_similarity_matrix(embeddings)
    return success(_build_heatmap_response(texts, sim_matrix))


# ─── Q2: Tokenization / Vectorization Analysis ──────────────────────────────


@api_bp.route("/experiments/tokenization", methods=["POST"])
def experiment_tokenization():
    """Q2: Analyze how a query is vectorized and why documents rank."""
    body = request.get_json(silent=True) or {}
    query = body.get("query", "")
    compare_with = _clean_strings(body.get("compare_with", []))
    top_k = body.get("top_k", 5)

    if not query:
        return error("query is required")

    decomposition = document_service.decompose_query(query)

    all_texts = [decomposition["full"]]
    labels = ["full"]

    for c in decomposition["characters"]:
        all_texts.append(c)
        labels.append(f"char:{c}")

    for m in decomposition["morphemes"]:
        all_texts.append(m)
        labels.append(f"morpheme:{m}")

    for b in decomposition["bigrams"]:
        all_texts.append(b)
        labels.append(f"bigram:{b}")

    for ct in compare_with:
        all_texts.append(ct)
        labels.append(f"compare:{ct}")

    embeddings = embedding_service.generate_embeddings(all_texts)
    full_embedding = embeddings[0]

    analysis = []
    for i, (label, text) in enumerate(zip(labels, all_texts)):
        sim = embedding_service.cosine_similarity(full_embedding, embeddings[i])
        analysis.append(
            {
                "label": label,
                "text": text,
                "similarity_to_full": round(sim, 6),
                "distance_to_full": round(1.0 - sim, 6),
            }
        )

    compare_pairs = []
    if len(compare_with) >= 2:
        compare_start = len(all_texts) - len(compare_with)
        for i in range(len(compare_with)):
            for j in range(i + 1, len(compare_with)):
                sim = embedding_service.cosine_similarity(
                    embeddings[compare_start + i], embeddings[compare_start + j]
                )
                compare_pairs.append(
                    {
                        "text_a": compare_with[i],
                        "text_b": compare_with[j],
                        "similarity": round(sim, 6),
                    }
                )

    full_vs_compare = []
    if compare_with:
        compare_start = len(all_texts) - len(compare_with)
        for i, ct in enumerate(compare_with):
            sim = embedding_service.cosine_similarity(
                full_embedding, embeddings[compare_start + i]
            )
            full_vs_compare.append(
                {
                    "query": query,
                    "compare_text": ct,
                    "similarity": round(sim, 6),
                    "distance": round(1.0 - sim, 6),
                }
            )

    # UMAP projection
    umap_points = None
    if len(all_texts) >= 3:
        types = []
        for l in labels:
            if l.startswith("char:"):
                types.append("character")
            elif l.startswith("morpheme:"):
                types.append("morpheme")
            elif l.startswith("bigram:"):
                types.append("bigram")
            elif l.startswith("compare:"):
                types.append("compare")
            else:
                types.append("full")
        umap_points = embedding_service.compute_umap_projection(
            embeddings, labels=labels, types=types
        )

    store = get_store()
    retrieval_diagnostics = []
    if store.count > 0:
        retrieval_diagnostics = store.explain_query_match(
            query=query,
            decomposition=decomposition,
            top_k=top_k,
        )

    return success(
        {
            "query": query,
            "decomposition": decomposition,
            "component_analysis": analysis,
            "full_vs_compare": full_vs_compare,
            "compare_pairs": compare_pairs,
            "retrieval_diagnostics": retrieval_diagnostics,
            "umap": umap_points,
            "explanation": {
                "ja": (
                    "本ツールはモデル内部の実際のトークナイズ結果を直接取得するものではなく、"
                    "全文・文字・擬似語彙単位・bigram を比較して挙動を推定するための実験環境です。"
                    "一般には入力全体から1つの埋め込みベクトルが生成されます。"
                    "そのため「世帯管理番号」に対して「世帯番号」が上位に来る場合は、"
                    "「世帯」「番号」の共有や文脈上の意味近接により、"
                    "全文ベクトル同士のコサイン類似度が高くなっている可能性があります。"
                    "登録済みドキュメントがある場合は、下段の検索理由分析で"
                    "どの語彙単位が寄与していそうかを確認できます。"
                ),
            },
        }
    )


# ─── Q3: Exact Phrase Matching ───────────────────────────────────────────────


@api_bp.route("/experiments/exact-match", methods=["POST"])
def experiment_exact_match():
    body = request.get_json(silent=True) or {}
    query = body.get("query", "")
    exact_phrases = _clean_strings(body.get("exact_phrases", []))
    exclude_phrases = _clean_strings(body.get("exclude_phrases", []))
    top_k = body.get("top_k", 5)
    exact_boost = body.get("exact_boost", 0.1)
    exclude_without_exact = body.get("exclude_without_exact", False)

    if not query:
        return error("query is required")

    store = get_store()
    standard_results = store.search(query, top_k=top_k)
    boosted_results = standard_results
    if exact_phrases or exclude_phrases or exclude_without_exact:
        boosted_results = store.search_with_exact_match_boost(
            query,
            exact_phrases=exact_phrases,
            exclude_phrases=exclude_phrases,
            top_k=top_k,
            exact_boost=exact_boost,
            exclude_without_exact=exclude_without_exact,
        )

    return success(
        {
            "query": query,
            "exact_phrases": exact_phrases,
            "exclude_phrases": exclude_phrases,
            "standard_search": standard_results,
            "exact_match_boosted": boosted_results,
            "explanation": {
                "ja": (
                    "ベクトル検索は意味的類似性に基づくため、完全一致検索とは異なります。"
                    "exact_phrasesパラメータで指定したフレーズを含むドキュメントに"
                    "ボーナススコアを加算することで、完全一致を優先できます。"
                    "exclude_phrases で不要語を含む候補を除外できるため、"
                    "「世帯管理番号」を優先しつつ「世帯番号」を落とす、といった制御を試せます。"
                    "exclude_without_exact=trueで完全一致しないドキュメントを除外できます。"
                    "これはOutlookの\"\"検索に類似したアプローチです。"
                ),
            },
        }
    )


# ─── Q4: Keyword Weighting ──────────────────────────────────────────────────


@api_bp.route("/experiments/weighting", methods=["POST"])
def experiment_weighting():
    body = request.get_json(silent=True) or {}
    keywords = _clean_strings(body.get("keywords", []))
    weights = body.get("weights", [])
    top_k = body.get("top_k", 5)

    if not keywords:
        return error("keywords is required")
    if not weights:
        weights = [1.0] * len(keywords)
    if len(keywords) != len(weights):
        return error("keywords and weights must have the same length")
    if any(float(weight) <= 0 for weight in weights):
        return error("weights must be positive")
    normalized_weights = _normalize_weights(weights)

    store = get_store()
    combined_query = " ".join(keywords)
    standard_results = store.search(combined_query, top_k=top_k)
    weighted_results = store.search_with_weighted_keywords(
        keywords,
        weights,
        top_k=top_k,
    )

    return success(
        {
            "keywords": keywords,
            "weights": weights,
            "normalized_weights": normalized_weights,
            "combined_query": combined_query,
            "standard_search": standard_results,
            "weighted_search": weighted_results,
            "explanation": {
                "ja": (
                    "通常のベクトル検索ではキーワードを結合した1つのクエリとして処理しますが、"
                    "重み付け検索では各キーワードを個別にベクトル化し、"
                    "重み付き平均で最終スコアを算出します。"
                    "「共同利用方式」に重きを置きたい場合、そのキーワードの重みを"
                    "他より大きく設定します（例: weights=[1,1,1,3]）。"
                ),
            },
        }
    )


@api_bp.route("/experiments/weighting/example", methods=["GET", "POST"])
def experiment_weighting_example():
    body = request.get_json(silent=True) or {}
    requested_scenarios = body.get("scenarios") or WEIGHTING_EXAMPLE_SCENARIOS
    if len(requested_scenarios) < 2:
        return error("At least 2 scenarios are required")

    example_store = VectorStore()
    example_store.add_documents(
        [item["text"] for item in WEIGHTING_EXAMPLE_CORPUS],
        metadatas=[{"title": item["title"]} for item in WEIGHTING_EXAMPLE_CORPUS],
        source="weighting-example",
    )

    scenarios = []
    for index, scenario in enumerate(requested_scenarios[:2]):
        keywords = _clean_strings(scenario.get("keywords", []))
        weights = scenario.get("weights", [])
        if not keywords:
            return error("Each scenario must contain at least one keyword")
        if len(keywords) != len(weights):
            return error("Each scenario must have the same number of keywords and weights")
        if any(float(weight) <= 0 for weight in weights):
            return error("Scenario weights must be positive")
        results = example_store.search_with_weighted_keywords(
            keywords,
            weights,
            top_k=4,
        )
        scenarios.append(
            {
                "id": scenario.get("id", f"scenario_{index + 1}"),
                "name": scenario.get("name", f"設定 {index + 1}"),
                "description": scenario.get("description", ""),
                "keywords": keywords,
                "weights": weights,
                "normalized_weights": _normalize_weights(weights),
                "results": results,
            }
        )

    return success(
        {
            "corpus": WEIGHTING_EXAMPLE_CORPUS,
            "scenarios": scenarios,
            "explanation": {
                "ja": (
                    "これはページ内蔵の例示コーパスで実行した比較結果です。"
                    "左は4語を均等に扱う設定、右は「共同利用方式」を重くした設定です。"
                    "同じ4件の例示スライドに対して比較しているため、"
                    "重み設定による順位変化だけを見やすくしています。"
                ),
            },
        }
    )


# ─── Q5: Visual Feature Search ──────────────────────────────────────────────


@api_bp.route("/experiments/visual", methods=["POST"])
def experiment_visual():
    body = request.get_json(silent=True) or {}
    query = str(body.get("query", "赤字")).strip()
    compare_texts = _clean_strings(
        body.get(
            "compare_texts",
            [
                "赤字で記載された重要な注意事項",
                "赤い色の文字",
                "赤色で強調された文字",
                "[赤字]の注意事項",
                "赤字決算",
                "赤字経営",
            ],
        )
    )
    rewrite_candidates = _clean_strings(body.get("rewrite_candidates", []))
    images = _clean_image_inputs(body.get("images", []))
    image_labels = _clean_strings(body.get("image_labels", []))

    if not query:
        return error("query is required")

    prompts = []
    for candidate in [query, *rewrite_candidates]:
        if candidate not in prompts:
            prompts.append(candidate)

    if images:
        if image_labels and len(image_labels) != len(images):
            return error("image_labels must match images length")
        if not image_labels:
            image_labels = [f"画像 {index + 1}" for index in range(len(images))]

        try:
            prompt_image_analysis = _build_prompt_to_image_analysis(
                prompts,
                images,
                image_labels,
            )
        except ValueError as exc:
            return error(str(exc), status=400)
        except Exception:
            logger.exception("Failed to build Q5 image similarity analysis")
            return error(
                "画像埋め込みの生成に失敗しました。画像形式または OCI の埋め込み設定を確認してください。",
                status=502,
            )
        query_index = prompt_image_analysis["prompts"].index(query)
        query_row = prompt_image_analysis["matrix"][query_index]

        results = []
        for index, (label, similarity) in enumerate(zip(image_labels, query_row)):
            results.append(
                {
                    "image_index": index,
                    "image_label": label,
                    "similarity": similarity,
                    "distance": round(1.0 - similarity, 6),
                }
            )
        results.sort(key=lambda item: item["similarity"], reverse=True)

        return success(
            {
                "mode": "image",
                "query": query,
                "image_similarity_analysis": results,
                "prompt_image_analysis": prompt_image_analysis,
                "images": [
                    {"label": label, "index": index}
                    for index, label in enumerate(image_labels)
                ],
                "prompt_tips": [
                    "赤字",
                    "赤い文字で強調された注意書き",
                    "赤色テキストの警告文",
                    "[赤字] 重要な注意事項",
                ],
                "explanation": {
                    "ja": (
                        "Q5 は、テキスト Query と画像スライドの類似度比較です。"
                        "単に「赤字」と書くと語彙的意味が強く働くため、"
                        "画像上の赤い文字を探したい場合は"
                        "「赤い文字で強調された注意書き」「赤色テキストの警告文」"
                        "のように、色・文字・用途を含めて書く方が意図に近づきます。"
                        "行列では、各プロンプト候補がどの画像に最も近いかを比較できます。"
                    ),
                },
            }
        )

    if not compare_texts:
        return error("compare_texts is required when images are not provided")

    rewrite_analysis = _build_rewrite_analysis(prompts, compare_texts)
    query_index = rewrite_analysis["prompts"].index(query)
    query_row = rewrite_analysis["matrix"][query_index]

    results = []
    for text, similarity in zip(compare_texts, query_row):
        results.append(
            {
                "text": text,
                "similarity": similarity,
                "distance": round(1.0 - similarity, 6),
            }
        )
    results.sort(key=lambda x: x["similarity"], reverse=True)

    store = get_store()
    search_analysis = []
    if store.count > 0:
        for prompt in prompts:
            top_results = store.search(prompt, top_k=3)
            search_analysis.append(
                {
                    "prompt": prompt,
                    "top_results": [
                        {
                            "text": result["text"][:100],
                            "similarity": result["similarity"],
                            "distance": result["distance"],
                        }
                        for result in top_results
                    ],
                }
            )

    return success(
        {
            "mode": "text",
            "query": query,
            "similarity_analysis": results,
            "rewrite_analysis": rewrite_analysis,
            "search_analysis": search_analysis,
            "explanation": {
                "ja": (
                    "テキストEmbeddingは文字の視覚的特徴（色、フォントサイズ等）を"
                    "捉えることができません。「赤字」で検索すると、"
                    "「赤字決算」「赤字経営」など「赤字」という語彙的意味に"
                    "近いテキストがヒットします。"
                    "視覚的特徴で検索するには、以下の代替案があります：\n"
                    "1. ドキュメント前処理時に視覚情報をテキスト化"
                    "（例：「[赤字]重要な注意事項」のようにタグ付け）\n"
                    "2. OCR/レイアウト解析結果を検索用テキストに含める\n"
                    "3. メタデータフィルタリング（フォント色情報をメタデータとして保存）"
                ),
            },
        }
    )


# ─── Q6: Delimiter Effects ──────────────────────────────────────────────────


@api_bp.route("/experiments/delimiters", methods=["POST"])
def experiment_delimiters():
    body = request.get_json(silent=True) or {}
    keywords = _clean_strings(body.get("keywords", []))
    custom_delimiters = body.get("delimiters")

    if not keywords:
        return error("keywords is required (list of strings)")

    delimiters = custom_delimiters or {
        "half_space": " ",
        "full_space": "\u3000",
        "comma": ",",
        "jp_comma": "、",
        "newline": "\n",
        "double_newline": "\n\n",
        "no_delimiter": "",
        "pipe": "|",
        "brackets": None,
    }

    variations = {}
    delimiter_catalog = []
    for name, delim in delimiters.items():
        if name == "brackets":
            text = " ".join(f"「{kw}」" for kw in keywords)
        elif delim is not None:
            text = delim.join(keywords)
        else:
            text = " ".join(keywords)
        variations[name] = text
        delimiter_catalog.append(
            {
                "delimiter": name,
                "delimiter_symbol": _delimiter_symbol_text(name, delim),
                "delimiter_display": _delimiter_display_text(name, delim),
                "query": text.replace("\n", "\\n"),
            }
        )

    texts = list(variations.values())
    names = list(variations.keys())
    embeddings = embedding_service.generate_embeddings(texts)

    baseline_emb = embeddings[0]

    delimiter_analysis = []
    for i, (name, text) in enumerate(zip(names, texts)):
        sim = embedding_service.cosine_similarity(baseline_emb, embeddings[i])
        delimiter_analysis.append(
            {
                "delimiter": name,
                "delimiter_symbol": _delimiter_symbol_text(name, delimiters[name]),
                "delimiter_display": _delimiter_display_text(name, delimiters[name]),
                "text": text.replace("\n", "\\n"),
                "similarity_to_baseline": round(sim, 6),
                "distance_to_baseline": round(1.0 - sim, 6),
            }
        )

    store = get_store()
    search_comparison = []
    if store.count > 0:
        for name, text in zip(names, texts):
            results = store.search(text, top_k=3)
            search_comparison.append(
                {
                    "delimiter": name,
                    "delimiter_symbol": _delimiter_symbol_text(name, delimiters[name]),
                    "delimiter_display": _delimiter_display_text(name, delimiters[name]),
                    "query": text.replace("\n", "\\n"),
                    "top_results": [
                        {"text": r["text"][:100], "similarity": r["similarity"], "distance": r["distance"]}
                        for r in results
                    ],
                }
            )

    sim_matrix = embedding_service.pairwise_similarity_matrix(embeddings)

    # UMAP
    umap_points = None
    if len(texts) >= 3:
        umap_points = embedding_service.compute_umap_projection(
            embeddings,
            labels=[item["delimiter_display"] for item in delimiter_catalog],
            types=["delimiter"] * len(names),
        )

    return success(
        {
            "keywords": keywords,
            "variations": {k: v.replace("\n", "\\n") for k, v in variations.items()},
            "delimiter_catalog": delimiter_catalog,
            "delimiter_analysis": delimiter_analysis,
            "search_comparison": search_comparison,
            "similarity_matrix": {
                "labels": [item["delimiter_display"] for item in delimiter_catalog],
                "matrix": [[round(float(v), 6) for v in row] for row in sim_matrix],
            },
            "umap": umap_points,
            "explanation": {
                "ja": (
                    "区切り文字によりEmbeddingが微妙に変わります。"
                    "一般的に：\n"
                    "- 半角スペースが最も自然な区切り（多くのモデルの学習データに近い）\n"
                    "- 鉤括弧「」はトークン数を増やし、意味を薄める可能性あり\n"
                    "- 改行は段落区切りとして扱われ、キーワード間の関連性が弱まる場合あり\n"
                    "- 結果はモデルやキーワードの組み合わせにより異なるため、"
                    "実際のデータで検証することが重要です。"
                ),
            },
        }
    )
