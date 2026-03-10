"""OCI GenAI embedding service for text and image inputs."""

import base64
import logging
import random
import time

import numpy as np

from playground import config
from playground.src.playground.cache import EmbeddingCache
from playground.src.playground.monitor import PerformanceMonitor

logger = logging.getLogger(__name__)

_monitor = PerformanceMonitor()
_cache = EmbeddingCache(max_size=config.CACHE_SIZE) if config.ENABLE_CACHE else None

# OCI client singleton
_client = None
_client_config = None


def _get_client():
    """Lazy-initialize OCI GenAI client."""
    global _client, _client_config
    if _client is None:
        import oci

        _client_config = oci.config.from_file(
            file_location=config.OCI_CONFIG_PATH,
            profile_name=config.OCI_CONFIG_PROFILE,
        )
        _client = oci.generative_ai_inference.GenerativeAiInferenceClient(
            config=_client_config,
            service_endpoint=config.OCI_SERVICE_ENDPOINT,
        )
    return _client


def _retry_on_failure(func):
    """Decorator: retry with exponential backoff on transient errors."""

    def wrapper(*args, **kwargs):
        max_retries = 3
        base_delay = 1.0
        max_delay = 8.0
        retryable_codes = {408, 429, 500, 502, 503, 504}

        for attempt in range(max_retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                status = getattr(e, "status", None)
                if status not in retryable_codes or attempt == max_retries:
                    raise
                delay = min(base_delay * (2**attempt), max_delay)
                jitter = delay * random.uniform(-0.2, 0.2)
                wait = delay + jitter
                logger.warning(
                    "Retry %d/%d after %.1fs (status=%s)",
                    attempt + 1,
                    max_retries,
                    wait,
                    status,
                )
                time.sleep(wait)

    return wrapper


# ─── Text Embedding ──────────────────────────────────────────────────────────


@_retry_on_failure
def _call_embed_api(
    inputs: list[str], input_type: str = "SEARCH_QUERY"
) -> list[list[float]]:
    """Call OCI GenAI Embed API for text/image inputs."""
    import oci.generative_ai_inference.models as models

    client = _get_client()

    embed_text_details = models.EmbedTextDetails(
        serving_mode=models.OnDemandServingMode(model_id=config.EMBEDDING_MODEL_ID),
        compartment_id=config.OCI_COMPARTMENT_ID,
        inputs=inputs,
        input_type=input_type,
    )

    response = client.embed_text(embed_text_details)
    return response.data.embeddings


def _cache_namespace(input_type: str) -> str:
    return f"embedding:{input_type}"


def _normalize_image_input(image_value: str) -> str:
    stripped = image_value.strip()
    if not stripped:
        return ""
    payload = stripped
    if "," in stripped and stripped.split(",", 1)[0].startswith("data:"):
        payload = stripped.split(",", 1)[1]
    try:
        base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image input") from exc
    return stripped


def generate_embeddings(
    texts: list[str],
    input_type: str = "SEARCH_QUERY",
    use_cache: bool = True,
) -> np.ndarray:
    """Generate embeddings for a list of texts with caching and batching."""
    with _monitor.track("generate_embeddings"):
        if not texts:
            return np.empty((0, config.EMBEDDING_DIMENSION), dtype=np.float32)
        results: dict[int, np.ndarray] = {}
        uncached_indices: list[int] = []
        uncached_texts: list[str] = []
        namespace = _cache_namespace(input_type)

        for i, text in enumerate(texts):
            if use_cache and _cache is not None:
                cached = _cache.get(text, namespace=namespace)
                if cached is not None:
                    results[i] = cached
                    continue
            uncached_indices.append(i)
            uncached_texts.append(text)

        if uncached_texts:
            batch_size = config.BATCH_SIZE
            all_embeddings: list[list[float]] = []
            for start in range(0, len(uncached_texts), batch_size):
                batch = uncached_texts[start : start + batch_size]
                batch_embeddings = _call_embed_api(batch, input_type)
                all_embeddings.extend(batch_embeddings)

            for j, idx in enumerate(uncached_indices):
                emb = np.array(all_embeddings[j], dtype=np.float32)
                results[idx] = emb
                if use_cache and _cache is not None:
                    _cache.put(texts[idx], emb, namespace=namespace)

        ordered = [results[i] for i in range(len(texts))]
        return np.vstack(ordered)


def generate_image_embeddings(
    images: list[str],
    use_cache: bool = True,
) -> np.ndarray:
    """Generate embeddings for base64-encoded images.

    OCI image embedding accepts one image per request, so image inputs are
    processed sequentially while still reusing the shared cache path.
    """
    if not images:
        return np.empty((0, config.EMBEDDING_DIMENSION), dtype=np.float32)

    normalized = [_normalize_image_input(image) for image in images]
    rows = []
    for image in normalized:
        embedding = generate_embeddings(
            [image],
            input_type="IMAGE",
            use_cache=use_cache,
        )
        if embedding.shape[0] != 1:
            raise RuntimeError("Image embedding response did not contain one vector")
        rows.append(embedding[0])

    return np.vstack(rows)

# ─── UMAP Projection ─────────────────────────────────────────────────────────


def compute_umap_projection(
    embeddings: np.ndarray,
    labels: list[str],
    types: list[str] | None = None,
    n_neighbors: int = 5,
    min_dist: float = 0.3,
    n_components: int = 2,
) -> list[dict]:
    """Project high-dimensional embeddings to 2D/3D via UMAP.

    Returns list of {label, type, x, y, [z]} dicts.
    """
    import umap

    n_samples = embeddings.shape[0]
    if n_samples < 4:
        import math
        results = []
        for i, label in enumerate(labels):
            angle = 2 * math.pi * i / n_samples if n_samples > 0 else 0
            point = {
                "label": label,
                "type": (types[i] if types else "text"),
                "x": round(math.cos(angle), 4),
                "y": round(math.sin(angle), 4),
            }
            if n_components == 3:
                point["z"] = 0.0
            results.append(point)
        return results

    effective_neighbors = min(n_neighbors, n_samples - 1)
    if effective_neighbors < 2:
        effective_neighbors = 2

    reducer = umap.UMAP(
        n_neighbors=effective_neighbors,
        min_dist=min_dist,
        n_components=n_components,
        metric="cosine",
        random_state=42,
    )
    projected = reducer.fit_transform(embeddings)

    results = []
    for i, label in enumerate(labels):
        point = {
            "label": label,
            "type": (types[i] if types else "text"),
            "x": round(float(projected[i][0]), 4),
            "y": round(float(projected[i][1]), 4),
        }
        if n_components == 3:
            point["z"] = round(float(projected[i][2]), 4)
        results.append(point)

    return results


# ─── Math Utilities ──────────────────────────────────────────────────────────


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def cosine_distance(a: np.ndarray, b: np.ndarray) -> float:
    return 1.0 - cosine_similarity(a, b)


def pairwise_similarity_matrix(embeddings: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1, norms)
    normalized = embeddings / norms
    return np.dot(normalized, normalized.T)


# ─── Stats ───────────────────────────────────────────────────────────────────


def get_cache_stats() -> dict:
    if _cache is not None:
        return _cache.stats
    return {"enabled": False}
