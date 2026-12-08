"""MCP server exposing the 3 knowledge tools over Streamable HTTP (or local stdio).

Uses the official `mcp` Python SDK (v2 `MCPServer`, formerly `FastMCP`).
Security rules:
- Calls ONLY `app.core` functions (no LLM calls in the MCP server).
- Over Streamable HTTP, every request must send `Authorization: Bearer <api_key>`;
  missing, wrong, or revoked keys are rejected with HTTP 401.
- Over local stdio (Claude Desktop), reads `MCP_API_KEY` from the environment.
"""

import argparse
import os

from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import Context, MCPServer
from pydantic import AnyHttpUrl
from starlette.middleware.cors import CORSMiddleware
import uvicorn

from app import audit, auth, config, core


class ApiKeyTokenVerifier(TokenVerifier):
    """Validates Bearer tokens against our SHA-256 API key table."""

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            team = auth.resolve_team(token)
        except auth.AuthError:
            audit.log_event(
                team="unknown",
                key_prefix=auth.key_prefix(token),
                tool="mcp_auth",
                query="",
                outcome="denied_401",
            )
            return None

        return AccessToken(
            token=token,
            client_id=auth.key_prefix(token),
            scopes=[team],
        )


def _build_auth_settings() -> AuthSettings:
    base_url = AnyHttpUrl(f"http://127.0.0.1:{config.MCP_PORT}")
    return AuthSettings(
        issuer_url=base_url,
        resource_server_url=base_url,
        validate_token_resource=False,
    )


mcp = MCPServer(
    name="Secure Knowledge Assistant",
    instructions="Search and read company documents your team is authorized to access.",
    token_verifier=ApiKeyTokenVerifier(),
    auth=_build_auth_settings(),
)


def _extract_api_key(ctx: Context) -> str | None:
    """Read Bearer token from HTTP headers, or MCP_API_KEY when running over stdio."""
    headers = ctx.headers
    if headers is not None:
        auth_header = next(
            (headers[k] for k in headers if k.lower() == "authorization"),
            "",
        )
        if auth_header.lower().startswith("bearer "):
            return auth_header[7:].strip()
        return None

    # Only used when there are no HTTP headers (local stdio transport).
    return os.getenv("MCP_API_KEY") or config.MCP_API_KEY or None


@mcp.tool()
def search_knowledge(query: str, ctx: Context) -> dict:
    """Search company documents accessible to the caller's team."""
    return core.search_knowledge(_extract_api_key(ctx), query)


@mcp.tool()
def get_document_section(doc_id: str, section: str, ctx: Context) -> dict:
    """Fetch a specific section from a document if visible to the caller's team."""
    return core.get_document_section(_extract_api_key(ctx), doc_id, section)


@mcp.tool()
def list_sources(ctx: Context) -> dict:
    """List documents visible to the caller's team."""
    return core.list_sources(_extract_api_key(ctx))


class _MissingHeaderAuditMiddleware:
    """ASGI wrapper that logs HTTP 401 rejections when no Authorization header was sent."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        has_bearer = b"authorization" in headers and headers[b"authorization"].lower().startswith(b"bearer ")

        async def _send_wrapper(message):
            if message["type"] == "http.response.start" and message.get("status") == 401 and not has_bearer:
                audit.log_event(
                    team="unknown",
                    key_prefix="none",
                    tool="mcp_auth",
                    query=scope.get("path", "/mcp"),
                    outcome="denied_401",
                )
            await send(message)

        await self.app(scope, receive, _send_wrapper)


def create_http_app(host: str | None = None):
    """Build the Streamable HTTP ASGI app with Bearer 401 enforcement, CORS, and audit logging."""
    bind_host = host or config.MCP_HOST
    starlette_app = mcp.streamable_http_app(host=bind_host, streamable_http_path="/mcp")
    audited_app = _MissingHeaderAuditMiddleware(starlette_app)
    # Allow browser-based MCP clients (like MCP Inspector) to complete CORS OPTIONS preflight
    # and read the Mcp-Session-Id response header while keeping 401 on GET/POST/DELETE.
    return CORSMiddleware(
        app=audited_app,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Secure Knowledge Assistant MCP server.")
    parser.add_argument(
        "--transport",
        choices=["streamable-http", "stdio"],
        default="streamable-http",
        help="Transport mode: 'streamable-http' (default) or 'stdio' (for local Claude Desktop).",
    )
    parser.add_argument("--host", default=config.MCP_HOST)
    parser.add_argument("--port", type=int, default=config.MCP_PORT)
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        uvicorn.run(
            create_http_app(host=args.host),
            host=args.host,
            port=args.port,
            log_level="info",
        )


if __name__ == "__main__":
    main()
