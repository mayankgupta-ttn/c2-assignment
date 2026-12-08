"""Team-filtered Chroma vector search and cross-encoder reranking."""

from pathlib import Path

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer

from app import auth, config
from app.ingest import get_collection_name

# Lazily loaded model singletons so we don't reload weights on every query.
_embedder: SentenceTransformer | None = None
_reranker: CrossEncoder | None = None


def _get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(config.EMBEDDING_MODEL)
    return _embedder


def _get_reranker() -> CrossEncoder:
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder(config.RERANKER_MODEL)
    return _reranker


def get_chroma_collection(
    chunk_level: str | None = None,
    chroma_dir: Path | None = None,
):
    """Open the persistent Chroma collection for the requested chunk level."""
    db_dir = Path(chroma_dir or config.CHROMA_DIR)
    client = chromadb.PersistentClient(path=str(db_dir))
    return client.get_collection(name=get_collection_name(chunk_level))


def retrieve(
    query: str,
    team: str,
    chunk_level: str | None = None,
    top_k: int | None = None,
    min_score: float | None = None,
    chroma_dir: Path | None = None,
) -> list[dict]:
    """Retrieve and rerank document chunks visible to `team`.

    Security rule: the `team` metadata filter is applied inside Chroma BEFORE
    vector ranking so restricted documents are never returned or scored.
    """
    if not query or not query.strip():
        return []

    # 1. Compute allowed document tags first (fails closed on unknown team).
    allowed = auth.allowed_teams(team)

    # 2. Embed the query using the same local model used during ingestion.
    query_vec = (
        _get_embedder()
        .encode([query.strip()], normalize_embeddings=True, show_progress_bar=False)[0]
        .tolist()
    )

    # 3. Search Chroma with the team metadata filter applied FIRST.
    collection = get_chroma_collection(chunk_level=chunk_level, chroma_dir=chroma_dir)
    raw = collection.query(
        query_embeddings=[query_vec],
        n_results=config.RETRIEVAL_TOP_K,
        where={"team": {"$in": allowed}},
        include=["documents", "metadatas", "distances"],
    )

    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    dists = (raw.get("distances") or [[]])[0]
    ids = (raw.get("ids") or [[]])[0]

    if not docs:
        return []

    # 4. Rerank the top candidates using the cross-encoder model.
    pairs = [(query.strip(), doc_text) for doc_text in docs]
    scores = _get_reranker().predict(pairs)

    threshold = config.MIN_RERANK_SCORE if min_score is None else min_score
    limit = top_k if top_k is not None else config.RERANK_TOP_K

    ranked: list[dict] = []
    for chunk_id, doc_text, meta, dist, score in zip(ids, docs, metas, dists, scores):
        score_val = float(score)
        # Fail closed if score is NaN or below the minimum relevance threshold.
        if not (score_val >= threshold):
            continue
        ranked.append(
            {
                "chunk_id": meta.get("chunk_id", chunk_id),
                "text": doc_text,
                "metadata": meta,
                "score": round(score_val, 4),
                "distance": round(float(dist), 4),
            }
        )

    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:limit]
