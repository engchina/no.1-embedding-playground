"""In-memory vector store with similarity search for RAG experimentation."""

import logging
import threading
import uuid
from dataclasses import dataclass, field

import numpy as np

from playground.app.services import embedding_service

logger = logging.getLogger(__name__)


def _cosine_similarities(doc_embeddings: np.ndarray, query_embedding: np.ndarray) -> np.ndarray:
    doc_norms = np.linalg.norm(doc_embeddings, axis=1)
    query_norm = np.linalg.norm(query_embedding)
    if query_norm == 0:
        return np.zeros(len(doc_embeddings))
    denom = np.where(doc_norms == 0, 1.0, doc_norms) * query_norm
    return np.dot(doc_embeddings, query_embedding) / denom


def _keyword_matches(text: str, keywords: list[str]) -> list[str]:
    return [kw for kw in keywords if kw and kw in text]


def _unique_nonempty(items: list[str]) -> list[str]:
    seen = set()
    results = []
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        results.append(item)
    return results


@dataclass
class Document:
    """A stored document chunk with its embedding."""

    id: str
    text: str
    embedding: np.ndarray
    metadata: dict = field(default_factory=dict)
    source: str = ""
    chunk_index: int = 0


class VectorStore:
    """Thread-safe in-memory vector store."""

    def __init__(self):
        self._documents: dict[str, Document] = {}
        self._lock = threading.Lock()

    def add_documents(
        self,
        texts: list[str],
        metadatas: list[dict] | None = None,
        source: str = "",
    ) -> list[str]:
        """Add documents to the store. Generates embeddings automatically."""
        embeddings = embedding_service.generate_embeddings(
            texts, input_type="SEARCH_DOCUMENT"
        )
        ids = []
        with self._lock:
            for i, (text, emb) in enumerate(zip(texts, embeddings)):
                doc_id = str(uuid.uuid4())[:8]
                meta = metadatas[i] if metadatas else {}
                self._documents[doc_id] = Document(
                    id=doc_id,
                    text=text,
                    embedding=emb,
                    metadata=meta,
                    source=source,
                    chunk_index=i,
                )
                ids.append(doc_id)
        logger.info("Added %d documents to store (total: %d)", len(ids), len(self._documents))
        return ids

    def search(
        self,
        query: str,
        top_k: int = 5,
        threshold: float = 0.0,
    ) -> list[dict]:
        """Vector similarity search.

        Args:
            query: Search query text.
            top_k: Number of results to return.
            threshold: Minimum similarity threshold (0-1).

        Returns:
            List of dicts with document info and similarity scores.
        """
        query_embedding = embedding_service.generate_embeddings(
            [query], input_type="SEARCH_QUERY"
        )[0]

        with self._lock:
            docs = list(self._documents.values())

        if not docs:
            return []

        doc_embeddings = np.vstack([d.embedding for d in docs])
        similarities = _cosine_similarities(doc_embeddings, query_embedding)

        ranked_indices = np.argsort(similarities)[::-1][:top_k]

        results = []
        for idx in ranked_indices:
            sim = float(similarities[idx])
            if sim < threshold:
                continue
            doc = docs[idx]
            results.append(
                {
                    "id": doc.id,
                    "text": doc.text,
                    "source": doc.source,
                    "chunk_index": doc.chunk_index,
                    "metadata": doc.metadata,
                    "similarity": round(sim, 6),
                    "distance": round(1.0 - sim, 6),
                }
            )
        return results

    def search_with_exact_match_boost(
        self,
        query: str,
        exact_phrases: list[str] | None = None,
        exclude_phrases: list[str] | None = None,
        top_k: int = 5,
        exact_boost: float = 0.1,
        exclude_without_exact: bool = False,
    ) -> list[dict]:
        """Search with exact phrase match boosting (Q3: exact match in RAG).

        If exact_phrases are provided, documents containing those phrases
        get a similarity boost.
        """
        query_embedding = embedding_service.generate_embeddings(
            [query], input_type="SEARCH_QUERY"
        )[0]

        with self._lock:
            docs = list(self._documents.values())

        if not docs:
            return []

        doc_embeddings = np.vstack([d.embedding for d in docs])
        base_similarities = _cosine_similarities(doc_embeddings, query_embedding)

        exact_phrases = _unique_nonempty(exact_phrases or [])
        exclude_phrases = _unique_nonempty(exclude_phrases or [])

        scored = []
        for idx, doc in enumerate(docs):
            matched_exact = _keyword_matches(doc.text, exact_phrases)
            matched_exclude = _keyword_matches(doc.text, exclude_phrases)

            if matched_exclude:
                continue
            if exclude_without_exact and exact_phrases and not matched_exact:
                continue

            base_similarity = float(base_similarities[idx])
            ranking_score = base_similarity + exact_boost * len(matched_exact)
            scored.append(
                {
                    "id": doc.id,
                    "text": doc.text,
                    "source": doc.source,
                    "similarity": round(base_similarity, 6),
                    "base_similarity": round(base_similarity, 6),
                    "ranking_score": round(ranking_score, 6),
                    "distance": round(1.0 - base_similarity, 6),
                    "exact_match": bool(matched_exact),
                    "matched_exact_phrases": matched_exact,
                    "matched_exclude_phrases": matched_exclude,
                    "metadata": doc.metadata,
                }
            )

        scored.sort(key=lambda item: item["ranking_score"], reverse=True)
        return scored[:top_k]

    def search_with_weighted_keywords(
        self,
        keywords: list[str],
        weights: list[float],
        top_k: int = 5,
        required_keywords: list[str] | None = None,
        min_required_matches: int | None = None,
    ) -> list[dict]:
        """Search with weighted keywords (Q4: keyword weighting).

        Each keyword gets its own embedding, and final similarity is a
        weighted average of per-keyword similarities.
        """
        if len(keywords) != len(weights):
            raise ValueError("keywords and weights must have the same length")
        if any(weight <= 0 for weight in weights):
            raise ValueError("weights must be positive")

        required_keywords = _unique_nonempty(required_keywords or [])

        # Normalize weights
        total = sum(weights)
        if total <= 0:
            raise ValueError("weights must sum to a positive value")
        norm_weights = [w / total for w in weights]

        # Generate embeddings for each keyword
        keyword_embeddings = embedding_service.generate_embeddings(
            keywords, input_type="SEARCH_QUERY"
        )

        with self._lock:
            docs = list(self._documents.values())

        if not docs:
            return []

        doc_embeddings = np.vstack([d.embedding for d in docs])

        # Weighted similarity
        weighted_similarities = np.zeros(len(docs))
        per_keyword_scores: list[list[float]] = [[] for _ in range(len(docs))]

        for kw_emb, w in zip(keyword_embeddings, norm_weights):
            sims = _cosine_similarities(doc_embeddings, kw_emb)
            weighted_similarities += sims * w
            for doc_idx in range(len(docs)):
                per_keyword_scores[doc_idx].append(round(float(sims[doc_idx]), 6))

        results = []
        required_threshold = 0
        if required_keywords:
            required_threshold = (
                min_required_matches
                if min_required_matches is not None
                else len(required_keywords)
            )

        ranked_indices = np.argsort(weighted_similarities)[::-1]

        for idx in ranked_indices:
            doc = docs[idx]
            matched_keywords = _keyword_matches(doc.text, keywords)
            matched_required = _keyword_matches(doc.text, required_keywords)
            if required_threshold and len(matched_required) < required_threshold:
                continue
            results.append(
                {
                    "id": doc.id,
                    "text": doc.text,
                    "source": doc.source,
                    "weighted_similarity": round(float(weighted_similarities[idx]), 6),
                    "per_keyword_scores": dict(zip(keywords, per_keyword_scores[idx])),
                    "weights_used": dict(zip(keywords, [round(w, 4) for w in norm_weights])),
                    "matched_keywords": matched_keywords,
                    "missing_keywords": [kw for kw in keywords if kw not in matched_keywords],
                    "required_keywords": required_keywords,
                    "matched_required_keywords": matched_required,
                    "min_required_matches": required_threshold,
                    "metadata": doc.metadata,
                }
            )
            if len(results) >= top_k:
                break
        return results

    def explain_query_match(
        self,
        query: str,
        decomposition: dict,
        top_k: int = 5,
    ) -> list[dict]:
        """Explain why documents rank for a query using heuristic components."""
        top_results = self.search(query, top_k=top_k)
        if not top_results:
            return []

        units = _unique_nonempty(decomposition.get("morphemes", []))
        bigrams = _unique_nonempty(decomposition.get("bigrams", []))
        if not units:
            units = [query]

        unit_embeddings = embedding_service.generate_embeddings(
            units, input_type="SEARCH_QUERY"
        )

        with self._lock:
            docs_by_id = {doc.id: doc for doc in self._documents.values()}

        explanations = []
        for result in top_results:
            doc = docs_by_id[result["id"]]
            matched_units = _keyword_matches(doc.text, units)
            component_scores = []
            for unit, emb in zip(units, unit_embeddings):
                score = embedding_service.cosine_similarity(doc.embedding, emb)
                component_scores.append(
                    {"unit": unit, "similarity": round(float(score), 6)}
                )
            top_component_scores = sorted(
                component_scores,
                key=lambda item: item["similarity"],
                reverse=True,
            )

            matched_bigrams = _keyword_matches(doc.text, bigrams)
            explanations.append(
                {
                    "id": doc.id,
                    "text": doc.text,
                    "source": doc.source,
                    "query_similarity": result["similarity"],
                    "contains_full_query": query in doc.text,
                    "matched_units": matched_units,
                    "missing_units": [unit for unit in units if unit not in matched_units],
                    "matched_bigram_count": len(matched_bigrams),
                    "bigram_coverage": round(
                        len(matched_bigrams) / len(bigrams), 4
                    )
                    if bigrams
                    else None,
                    "component_scores": component_scores,
                    "top_component_scores": top_component_scores[:5],
                }
            )

        return explanations

    def list_documents(self) -> list[dict]:
        """List all stored documents."""
        with self._lock:
            return [
                {
                    "id": d.id,
                    "text": d.text[:200],
                    "source": d.source,
                    "chunk_index": d.chunk_index,
                    "metadata": d.metadata,
                }
                for d in self._documents.values()
            ]

    def clear(self) -> None:
        """Remove all documents."""
        with self._lock:
            self._documents.clear()

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._documents)


# Global store instance
_store = VectorStore()


def get_store() -> VectorStore:
    return _store
