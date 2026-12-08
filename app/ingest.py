"""Document ingestion pipeline: parse, deduplicate, chunk, embed, and store in Chroma."""

import argparse
from collections import defaultdict
from pathlib import Path
import re

import chromadb
from sentence_transformers import SentenceTransformer
import yaml

from app import config

REQUIRED_FRONT_MATTER = ("title", "doc_id", "team", "date", "version")


def normalize_chunk_level(chunk_level: str | None) -> str:
    """Validate and normalize CHUNK_LEVEL to 'section' or 'subsection'."""
    level = (chunk_level or config.CHUNK_LEVEL).strip().lower()
    if level == "chapter":
        level = "section"
    if level not in ("section", "subsection"):
        raise ValueError(f"Invalid CHUNK_LEVEL '{level}'. Must be 'section' or 'subsection'.")
    return level


def get_collection_name(chunk_level: str | None = None) -> str:
    """Return a distinct Chroma collection name for each CHUNK_LEVEL."""
    level = normalize_chunk_level(chunk_level)
    return f"{config.CHROMA_COLLECTION}_{level}"


def is_skipped_file(path: Path) -> bool:
    """Return True for test files, answer keys, scripts, or non-Markdown files."""
    if path.suffix.lower() != ".md":
        return True
    name = path.name.lower()
    return (
        name.startswith("test_")
        or name.endswith("_test.md")
        or "test_questions" in name
        or name == "readme.md"
    )


def parse_front_matter(text: str, file_path: Path) -> tuple[dict, str] | None:
    """Parse YAML front matter and return (metadata_dict, markdown_body), or None if invalid."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, flags=re.DOTALL)
    if not match:
        print(f"WARNING: Skipping {file_path.name} (missing YAML front matter).")
        return None

    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        print(f"WARNING: Skipping {file_path.name} (invalid YAML front matter: {exc}).")
        return None

    if not isinstance(meta, dict):
        print(f"WARNING: Skipping {file_path.name} (front matter is not a key-value mapping).")
        return None

    missing = [field for field in REQUIRED_FRONT_MATTER if not meta.get(field)]
    if missing:
        print(f"WARNING: Skipping {file_path.name} (missing front matter fields: {', '.join(missing)}).")
        return None

    team = str(meta["team"]).strip().lower()
    if team not in config.VALID_DOC_TEAMS:
        print(
            f"WARNING: Skipping {file_path.name} "
            f"(unknown team '{team}'; expected one of {config.VALID_DOC_TEAMS})."
        )
        return None

    parsed_meta = {
        "title": str(meta["title"]).strip(),
        "doc_id": str(meta["doc_id"]).strip(),
        "team": team,
        "date": str(meta["date"]).strip(),
        "version": str(meta["version"]).strip(),
    }
    body = text[match.end():].strip()
    return parsed_meta, body


def _version_sort_key(doc: dict) -> tuple[tuple[int, ...], str]:
    """Build a comparable (version_tuple, date_string) key so newer versions sort higher."""
    raw_version = doc["meta"]["version"]
    parts: list[int] = []
    for piece in re.split(r"[.\-]", raw_version):
        if piece.isdigit():
            parts.append(int(piece))
    return (tuple(parts), doc["meta"]["date"])


def select_latest_versions(docs: list[dict]) -> tuple[list[dict], list[str]]:
    """Keep only the latest version per doc_id; return (kept_docs, dropped_descriptions)."""
    by_id: dict[str, list[dict]] = defaultdict(list)
    for doc in docs:
        by_id[doc["meta"]["doc_id"]].append(doc)

    kept: list[dict] = []
    dropped_notes: list[str] = []

    for doc_id in sorted(by_id):
        versions = sorted(by_id[doc_id], key=_version_sort_key, reverse=True)
        winner = versions[0]
        kept.append(winner)

        if len(versions) > 1:
            dropped_labels = [
                f"v{d['meta']['version']} ({d['meta']['date']}, {d['path'].name})"
                for d in versions[1:]
            ]
            msg = (
                f"doc_id '{doc_id}': kept v{winner['meta']['version']} "
                f"({winner['meta']['date']}, {winner['path'].name}); "
                f"dropped {', '.join(dropped_labels)}"
            )
            print(msg)
            dropped_notes.append(msg)

    return kept, dropped_notes


def slugify(text: str) -> str:
    """Convert a section title into a readable lowercase slug for chunk IDs."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def _extract_section_number(heading: str) -> tuple[str, str]:
    """Split a numbered heading like '5.3 Working From Another Country' -> ('5.3', 'Working From Another Country')."""
    match = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(.+)$", heading.strip())
    if match:
        return match.group(1), match.group(2).strip()
    return "", heading.strip()


def _format_chunk_text(
    title: str,
    section_title: str,
    section_number: str,
    chapter_title: str,
    content: str,
) -> str:
    """Prepend document title and section heading so embeddings capture context."""
    label = f"{section_number} {section_title}".strip() if section_number else section_title
    if chapter_title:
        header = f"{title} > {chapter_title} > {label}"
    else:
        header = f"{title} > {label}"
    return f"{header}:\n{content}".strip()


def split_document(doc: dict, chunk_level: str) -> list[dict]:
    """Split a parsed document into chunks with full metadata."""
    meta = doc["meta"]
    body = doc["body"]
    is_handbook = meta["doc_id"] == "all-employee-handbook"
    use_subsections = is_handbook and chunk_level == "subsection"

    # Split Markdown body at every level-2 heading (## )
    h2_blocks = [b.strip() for b in re.split(r"(?=^## )", body, flags=re.MULTILINE) if b.strip()]
    chunks: list[dict] = []
    seen_ids: set[str] = set()

    def _add_chunk(section_title: str, section_number: str, chapter_title: str, content: str) -> None:
        if not content.strip():
            return
        suffix = section_number if section_number else slugify(section_title)
        base_id = f"{meta['doc_id']}::{suffix}"
        chunk_id = base_id
        counter = 2
        while chunk_id in seen_ids:
            chunk_id = f"{base_id}-{counter}"
            counter += 1
        seen_ids.add(chunk_id)

        full_text = _format_chunk_text(
            title=meta["title"],
            section_title=section_title,
            section_number=section_number,
            chapter_title=chapter_title,
            content=content,
        )
        chunks.append(
            {
                "id": chunk_id,
                "text": full_text,
                "metadata": {
                    "doc_id": meta["doc_id"],
                    "title": meta["title"],
                    "team": meta["team"],
                    "date": meta["date"],
                    "version": meta["version"],
                    "chapter_title": chapter_title,
                    "section_title": section_title,
                    "section_number": section_number,
                    "chunk_id": chunk_id,
                },
            }
        )

    for block in h2_blocks:
        if not block.startswith("## "):
            continue
        lines = block.splitlines()
        h2_heading = lines[0][3:].strip()
        h2_body = "\n".join(lines[1:]).strip()

        if use_subsections:
            h3_blocks = [
                s.strip() for s in re.split(r"(?=^### )", h2_body, flags=re.MULTILINE) if s.strip()
            ]
            has_h3 = any(s.startswith("### ") for s in h3_blocks)
            if has_h3:
                for sub in h3_blocks:
                    if not sub.startswith("### "):
                        continue
                    sub_lines = sub.splitlines()
                    h3_heading = sub_lines[0][4:].strip()
                    sub_body = "\n".join(sub_lines[1:]).strip()
                    sec_num, sec_title = _extract_section_number(h3_heading)
                    _add_chunk(
                        section_title=sec_title,
                        section_number=sec_num,
                        chapter_title=h2_heading,
                        content=sub_body,
                    )
                continue

        sec_num, sec_title = _extract_section_number(h2_heading)
        _add_chunk(
            section_title=sec_title,
            section_number=sec_num,
            chapter_title="",
            content=h2_body,
        )

    return chunks


def ingest(
    chunk_level: str | None = None,
    docs_dir: Path | None = None,
    chroma_dir: Path | None = None,
) -> dict:
    """Load documents, deduplicate versions, chunk, embed locally, and rebuild Chroma."""
    level = normalize_chunk_level(chunk_level)
    source_dir = Path(docs_dir or config.DOCS_DIR)
    db_dir = Path(chroma_dir or config.CHROMA_DIR)
    collection_name = get_collection_name(level)

    if not source_dir.exists():
        raise FileNotFoundError(f"Documents directory not found: {source_dir}")

    all_files = sorted(source_dir.iterdir())
    parsed_docs: list[dict] = []
    skipped_files: list[str] = []

    for path in all_files:
        if not path.is_file():
            continue
        if is_skipped_file(path):
            skipped_files.append(path.name)
            continue
        parsed = parse_front_matter(path.read_text(encoding="utf-8"), path)
        if parsed is None:
            skipped_files.append(path.name)
            continue
        meta, body = parsed
        parsed_docs.append({"path": path, "meta": meta, "body": body})

    latest_docs, dropped_notes = select_latest_versions(parsed_docs)

    all_chunks: list[dict] = []
    team_doc_counts: dict[str, int] = defaultdict(int)
    for doc in latest_docs:
        team_doc_counts[doc["meta"]["team"]] += 1
        all_chunks.extend(split_document(doc, level))

    print(f"Loading embedding model '{config.EMBEDDING_MODEL}'...")
    embedder = SentenceTransformer(config.EMBEDDING_MODEL)
    texts = [chunk["text"] for chunk in all_chunks]
    embeddings = embedder.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()

    db_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(db_dir))

    # Rebuild the target collection cleanly so re-runs never create duplicates
    existing_names = {c.name for c in client.list_collections()}
    if collection_name in existing_names:
        client.delete_collection(name=collection_name)

    collection = client.create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    batch_size = 100
    for start in range(0, len(all_chunks), batch_size):
        batch = all_chunks[start : start + batch_size]
        collection.add(
            ids=[c["id"] for c in batch],
            documents=[c["text"] for c in batch],
            metadatas=[c["metadata"] for c in batch],
            embeddings=embeddings[start : start + batch_size],
        )

    summary = {
        "chunk_level": level,
        "collection_name": collection_name,
        "chroma_dir": str(db_dir),
        "files_scanned": len([p for p in all_files if p.is_file()]),
        "files_skipped": len(skipped_files),
        "versions_dropped": len(dropped_notes),
        "documents_indexed": len(latest_docs),
        "documents_by_team": dict(sorted(team_doc_counts.items())),
        "chunks_indexed": len(all_chunks),
    }

    print("\n--- Ingestion Summary ---")
    print(f"Chunk level        : {summary['chunk_level']}")
    print(f"Chroma collection  : {summary['collection_name']} ({summary['chroma_dir']})")
    print(f"Files scanned      : {summary['files_scanned']}")
    print(f"Files skipped      : {summary['files_skipped']}")
    print(f"Old versions dropped: {summary['versions_dropped']}")
    print(f"Documents indexed  : {summary['documents_indexed']} {summary['documents_by_team']}")
    print(f"Chunks indexed     : {summary['chunks_indexed']}")

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Markdown company documents into Chroma.")
    parser.add_argument(
        "--chunk-level",
        choices=["section", "subsection"],
        default=None,
        help="Handbook chunking level: 'subsection' (default) or 'section'.",
    )
    args = parser.parse_args()
    ingest(chunk_level=args.chunk_level)


if __name__ == "__main__":
    main()
