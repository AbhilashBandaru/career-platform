"""Find the passages that best answer a question: meaning + keywords, then rerank."""
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai import embeddings

CANDIDATES = 20
RERANKED = 12
TOP = 4

# Search is limited to one collection. The service checks who owns it first.
_SELECT = """
    SELECT c.id, c.document_id, c.page, c.text, f.name
    FROM chunks c JOIN documents d ON d.id = c.document_id JOIN files f ON f.id = d.file_id
    WHERE d.collection_id = :collection """

_BY_MEANING = _SELECT + "ORDER BY c.embedding <=> CAST(:vector AS vector) LIMIT :limit"

# Any of the question's words may match ("|"), ranked by how well they do.
_BY_WORDS = _SELECT + """
    AND c.search @@ CAST(replace(CAST(plainto_tsquery('english', :q) AS text), '&', '|') AS tsquery)
    ORDER BY ts_rank_cd(c.search,
        CAST(replace(CAST(plainto_tsquery('english', :q) AS text), '&', '|') AS tsquery)) DESC
    LIMIT :limit"""


def merge(*rankings: list, k: int = 60) -> list:
    """Reciprocal rank fusion: items near the top of either list come first."""
    scores: dict = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking):
            scores[key] = scores.get(key, 0) + 1 / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)


def search(db: Session, collection_id: uuid.UUID, question: str) -> list[dict]:
    """Best passages first, each with its rerank score."""
    params = {"collection": collection_id, "limit": CANDIDATES,
              "vector": str(embeddings.embed_query(question)), "q": question}
    meaning = db.execute(text(_BY_MEANING), params).mappings().all()
    words = db.execute(text(_BY_WORDS), params).mappings().all()
    rows = {row["id"]: dict(row) for row in [*meaning, *words]}
    ids = merge([r["id"] for r in meaning], [r["id"] for r in words])[:RERANKED]
    if not ids:
        return []
    scores = embeddings.rerank(question, [rows[i]["text"] for i in ids])
    ranked = sorted(zip(ids, scores), key=lambda pair: pair[1], reverse=True)
    return [rows[i] | {"score": score} for i, score in ranked[:TOP]]
