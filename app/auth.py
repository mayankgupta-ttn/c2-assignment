"""Authentication and team-based access control helpers."""

from app import config

# Maps each valid user team to the document team tags they are allowed to read.
_TEAM_ACCESS: dict[str, list[str]] = {
    "hr": ["hr", "all"],
    "finance": ["finance", "all"],
    "general": ["all"],
}


class AuthError(Exception):
    """Raised when an API key is missing, invalid, or revoked (HTTP 401)."""

    def __init__(self, message: str = "Invalid, missing, or revoked API key.", status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def resolve_team(api_key: str | None) -> str:
    """Validate an API key and return its team ('hr', 'finance', or 'general').

    Security rules:
    - The team comes ONLY from the hashed API key table, never from user text.
    - Missing, blank, wrong, or revoked keys all raise AuthError (401).
    """
    if not api_key or not isinstance(api_key, str) or not api_key.strip():
        raise AuthError("Invalid, missing, or revoked API key.")

    digest = config.hash_api_key(api_key.strip())

    # Reject revoked keys even if their hash still exists in API_KEY_HASHES.
    if digest in config.REVOKED_KEY_HASHES:
        raise AuthError("Invalid, missing, or revoked API key.")

    team = config.API_KEY_HASHES.get(digest)
    if not team:
        raise AuthError("Invalid, missing, or revoked API key.")

    return team


def allowed_teams(team: str) -> list[str]:
    """Return the document team tags a caller's team is allowed to read.

    - 'hr'      -> ['hr', 'all']
    - 'finance' -> ['finance', 'all']
    - 'general' -> ['all']
    """
    if team not in _TEAM_ACCESS:
        raise AuthError("Unknown team.", status_code=401)
    return list(_TEAM_ACCESS[team])


def key_prefix(api_key: str | None) -> str:
    """Return a short 8-char SHA-256 hash prefix for safe audit logging."""
    if not api_key or not isinstance(api_key, str) or not api_key.strip():
        return "none"
    return config.hash_api_key(api_key.strip())[:8]
