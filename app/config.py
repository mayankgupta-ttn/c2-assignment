"""Central configuration for the Secure Knowledge Assistant."""

import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv

# Project root directory (one level above app/)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env if present (does not override real env vars)
load_dotenv(BASE_DIR / ".env")


def hash_api_key(api_key: str) -> str:
    """Return the SHA-256 hex digest of an API key.

    We never store or log raw API keys; all lookups and audit logs use hashes.
    """
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Google Gemini LLM settings (free tier)
# ---------------------------------------------------------------------------
GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ---------------------------------------------------------------------------
# Paths and vector store settings
# ---------------------------------------------------------------------------
DOCS_DIR: Path = Path(os.getenv("DOCS_DIR", str(BASE_DIR / "test" / "docs")))
CHROMA_DIR: Path = Path(os.getenv("CHROMA_DIR", str(BASE_DIR / "data" / "chroma")))
CHROMA_COLLECTION: str = os.getenv("CHROMA_COLLECTION", "company_docs")
AUDIT_LOG_PATH: Path = Path(os.getenv("AUDIT_LOG_PATH", str(BASE_DIR / "data" / "audit.jsonl")))

# ---------------------------------------------------------------------------
# Embedding, reranking, and chunking settings
# ---------------------------------------------------------------------------
EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
RERANKER_MODEL: str = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

# Controls Employee Handbook splitting: "subsection" (###) or "section" (##)
CHUNK_LEVEL: str = os.getenv("CHUNK_LEVEL", "subsection")

RETRIEVAL_TOP_K: int = int(os.getenv("RETRIEVAL_TOP_K", "10"))
RERANK_TOP_K: int = int(os.getenv("RERANK_TOP_K", "5"))
MIN_RERANK_SCORE: float = float(os.getenv("MIN_RERANK_SCORE", "0.0"))

# ---------------------------------------------------------------------------
# Server settings
# ---------------------------------------------------------------------------
API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int = int(os.getenv("API_PORT", "8000"))
MCP_HOST: str = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT: int = int(os.getenv("MCP_PORT", "8001"))

# Optional key used only for local MCP stdio transport (e.g. Claude Desktop)
MCP_API_KEY: str = os.getenv("MCP_API_KEY", "")

# ---------------------------------------------------------------------------
# Security constants & API key table (stored strictly as SHA-256 hashes)
# ---------------------------------------------------------------------------
VALID_DOC_TEAMS: tuple[str, ...] = ("hr", "finance", "all")

# Single constant reply used whenever no accessible answer/document exists.
# Identical for missing documents, out-of-scope questions, and restricted docs.
NOT_FOUND_MESSAGE: str = "I don't know. No matching information was found."

# Mapping of SHA-256(api_key) -> team name ("hr", "finance", or "general").
# Demo keys (do not store raw keys in this lookup table):
#   - hr_key      -> team "hr"
#   - finance_key -> team "finance"
#   - general_key -> team "general"
#   - revoked_key -> team "hr" (also listed in REVOKED_KEY_HASHES below)
API_KEY_HASHES: dict[str, str] = {
    "d3279ce462083c09c2cbff0cc36491a9c03be0925eae286efb848fb3c30e424e": "hr",
    "5e5258b36361e26c54825ac9fe1f5447df9a8b5fa5ebbeaec3aa19b359c43048": "finance",
    "8f0fcab098872929406b85503c0ff16686a4ac477af324c88508520f4bce20f4": "general",
    "3ce04257d0bf54e412dc0f81faba7678cc8eafd5e298274078871cbdb9bd4d1f": "hr",
}

# List of SHA-256 hashes for revoked demo keys (e.g. "revoked_key").
REVOKED_KEY_HASHES: list[str] = [
    "3ce04257d0bf54e412dc0f81faba7678cc8eafd5e298274078871cbdb9bd4d1f",
]
