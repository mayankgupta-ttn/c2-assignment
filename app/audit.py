"""JSON-lines audit logger for tracking every knowledge base and tool call safely."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from app import config


def log_event(
    team: str,
    key_prefix: str,
    tool: str,
    query: str,
    outcome: str,
    extra: dict[str, Any] | None = None,
    log_path: Path | None = None,
) -> dict[str, Any]:
    """Append one JSON-line audit entry.

    Security rules:
    - Never accept or write raw API keys (only the short SHA-256 `key_prefix` and `team`).
    - Never write restricted document titles, IDs, or text into the log.
    """
    target = Path(log_path or config.AUDIT_LOG_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)

    entry: dict[str, Any] = {
        "time": datetime.now(timezone.utc).isoformat(),
        "team": team,
        "key_prefix": key_prefix,
        "tool": tool,
        "query": query,
        "outcome": outcome,
    }
    if extra:
        entry["extra"] = extra

    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return entry
