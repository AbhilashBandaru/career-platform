"""Local embedding and reranking models (CPU). Downloaded once, then offline.

Run as a program to download them: python -m app.ai.embeddings
"""
from functools import lru_cache

from app.ai.structured import AIError
from app.core.config import get_settings

EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"  # 384 numbers per text
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
NOT_READY = "The search models could not be loaded. Run scripts\\setup.ps1."


def _cache() -> str:
    return str(get_settings().models_dir)


@lru_cache
def _embedder():
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=EMBEDDING_MODEL, cache_dir=_cache())


@lru_cache
def _reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder
    return TextCrossEncoder(model_name=RERANK_MODEL, cache_dir=_cache())


def embed_passages(texts: list[str]) -> list[list[float]]:
    try:
        return [vector.tolist() for vector in _embedder().passage_embed(texts)]
    except Exception as exc:
        raise AIError(NOT_READY) from exc


def embed_query(text: str) -> list[float]:
    try:
        return next(iter(_embedder().query_embed(text))).tolist()
    except Exception as exc:
        raise AIError(NOT_READY) from exc


def rerank(query: str, passages: list[str]) -> list[float]:
    """Higher means the passage answers the query better."""
    try:
        return [float(score) for score in _reranker().rerank(query, passages)]
    except Exception as exc:
        raise AIError(NOT_READY) from exc


if __name__ == "__main__":
    embed_passages(["ready"])
    rerank("ready?", ["ready"])
    print("Search models are ready.")
