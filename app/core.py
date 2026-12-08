"""Shared core operations used by both the MCP server and the HTTP API/agent."""

from pathlib import Path

from app import audit, auth, config, retrieval
from app.ingest import slugify


def _authorize(api_key: str | None, tool: str, query: str) -> tuple[str, list[str], str]:
    """Resolve team and allowed document tags from API key, logging 401 failures."""
    prefix = auth.key_prefix(api_key)
    try:
        team = auth.resolve_team(api_key)
    except auth.AuthError:
        audit.log_event(
            team="unknown",
            key_prefix=prefix,
            tool=tool,
            query=query,
            outcome="denied_401",
        )
        raise
    return team, auth.allowed_teams(team), prefix


def search_knowledge(
    api_key: str | None,
    query: str,
    chunk_level: str | None = None,
    top_k: int | None = None,
    chroma_dir: Path | None = None,
) -> dict:
    """Search allowed company documents and return reranked chunks or NOT_FOUND."""
    team, _, prefix = _authorize(api_key, tool="search_knowledge", query=query)

    results = retrieval.retrieve(
        query=query,
        team=team,
        chunk_level=chunk_level,
        top_k=top_k,
        chroma_dir=chroma_dir,
    )

    if not results:
        audit.log_event(
            team=team,
            key_prefix=prefix,
            tool="search_knowledge",
            query=query,
            outcome="not_found",
        )
        return {
            "found": False,
            "message": config.NOT_FOUND_MESSAGE,
            "results": [],
        }

    formatted = [
        {
            "chunk_id": item["chunk_id"],
            "doc_id": item["metadata"]["doc_id"],
            "title": item["metadata"]["title"],
            "team": item["metadata"]["team"],
            "version": item["metadata"]["version"],
            "date": item["metadata"]["date"],
            "chapter_title": item["metadata"].get("chapter_title", ""),
            "section_title": item["metadata"]["section_title"],
            "section_number": item["metadata"].get("section_number", ""),
            "score": item["score"],
            "text": item["text"],
        }
        for item in results
    ]

    audit.log_event(
        team=team,
        key_prefix=prefix,
        tool="search_knowledge",
        query=query,
        outcome="ok",
        extra={"result_count": len(formatted)},
    )
    return {
        "found": True,
        "message": "",
        "results": formatted,
    }


def _section_matches(requested: str, meta: dict) -> bool:
    """Match a requested section identifier (e.g. '5.3', 'band-structure', or title)."""
    target = requested.strip().lower()
    if not target:
        return False

    sec_num = str(meta.get("section_number", "")).strip().lower()
    sec_title = str(meta.get("section_title", "")).strip()
    chunk_id = str(meta.get("chunk_id", "")).strip().lower()

    candidates = {
        sec_num,
        sec_title.lower(),
        slugify(sec_title),
        chunk_id,
    }
    if sec_num and sec_title:
        candidates.add(f"{sec_num} {sec_title}".lower())
        candidates.add(slugify(f"{sec_num} {sec_title}"))

    return target in candidates


def get_document_section(
    api_key: str | None,
    doc_id: str,
    section: str,
    chunk_level: str | None = None,
    chroma_dir: Path | None = None,
) -> dict:
    """Fetch a specific document section if visible to the caller's team, else NOT_FOUND.

    Restricted documents and non-existent documents follow the exact same query
    path and return the exact same NOT_FOUND_MESSAGE so they are indistinguishable.
    """
    query_label = f"{doc_id}/{section}"
    team, allowed, prefix = _authorize(api_key, tool="get_document_section", query=query_label)

    collection = retrieval.get_chroma_collection(chunk_level=chunk_level, chroma_dir=chroma_dir)
    raw = collection.get(
        where={"$and": [{"doc_id": doc_id.strip()}, {"team": {"$in": allowed}}]},
        include=["documents", "metadatas"],
    )

    docs = raw.get("documents") or []
    metas = raw.get("metadatas") or []

    for doc_text, meta in zip(docs, metas):
        if _section_matches(section, meta):
            audit.log_event(
                team=team,
                key_prefix=prefix,
                tool="get_document_section",
                query=query_label,
                outcome="ok",
            )
            return {
                "found": True,
                "message": "",
                "doc_id": meta["doc_id"],
                "title": meta["title"],
                "team": meta["team"],
                "version": meta["version"],
                "date": meta["date"],
                "chapter_title": meta.get("chapter_title", ""),
                "section_title": meta["section_title"],
                "section_number": meta.get("section_number", ""),
                "text": doc_text,
            }

    audit.log_event(
        team=team,
        key_prefix=prefix,
        tool="get_document_section",
        query=query_label,
        outcome="not_found",
    )
    return {
        "found": False,
        "message": config.NOT_FOUND_MESSAGE,
    }


def list_sources(
    api_key: str | None,
    chunk_level: str | None = None,
    chroma_dir: Path | None = None,
) -> dict:
    """List unique document titles and metadata visible to the caller's team."""
    team, allowed, prefix = _authorize(api_key, tool="list_sources", query="")

    collection = retrieval.get_chroma_collection(chunk_level=chunk_level, chroma_dir=chroma_dir)
    raw = collection.get(
        where={"team": {"$in": allowed}},
        include=["metadatas"],
    )

    by_doc_id: dict[str, dict] = {}
    for meta in raw.get("metadatas") or []:
        doc_id = meta["doc_id"]
        if doc_id not in by_doc_id:
            by_doc_id[doc_id] = {
                "doc_id": doc_id,
                "title": meta["title"],
                "team": meta["team"],
                "version": meta["version"],
                "date": meta["date"],
            }

    sources = [by_doc_id[k] for k in sorted(by_doc_id)]
    audit.log_event(
        team=team,
        key_prefix=prefix,
        tool="list_sources",
        query="",
        outcome="ok",
        extra={"source_count": len(sources)},
    )
    return {"sources": sources}
