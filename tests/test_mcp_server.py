"""Tests for Step 6: MCP server tools and HTTP 401 Bearer auth."""

import json

import httpx
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
import pytest

from app import config
from app.mcp_server import create_http_app, mcp


@pytest.fixture(autouse=True)
def isolated_audit_log(tmp_path, monkeypatch):
    log_file = tmp_path / "audit.jsonl"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log_file)
    return log_file


def _base_app():
    return mcp.streamable_http_app(host="127.0.0.1", streamable_http_path="/mcp")


@pytest.mark.anyio
async def test_mcp_http_rejects_missing_wrong_and_revoked_keys_with_401(isolated_audit_log):
    app = create_http_app(host="127.0.0.1")
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}

    starlette = app.app.app
    async with starlette.router.lifespan_context(starlette):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8001") as client:
            r_options = await client.options(
                "/mcp",
                headers={
                    "Origin": "http://localhost:6274",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )
            assert r_options.status_code == 200

            r_missing = await client.post("/mcp", json=payload)
            assert r_missing.status_code == 401

            r_wrong = await client.post(
                "/mcp",
                json=payload,
                headers={"Authorization": "Bearer wrong_key"},
            )
            assert r_wrong.status_code == 401

            r_revoked = await client.post(
                "/mcp",
                json=payload,
                headers={"Authorization": "Bearer revoked_key"},
            )
            assert r_revoked.status_code == 401

    entries = [json.loads(line) for line in isolated_audit_log.read_text().strip().splitlines()]
    assert len(entries) == 3
    assert all(e["outcome"] == "denied_401" for e in entries)


@pytest.mark.anyio
async def test_mcp_tools_end_to_end_over_streamable_http():
    starlette_app = _base_app()
    async with starlette_app.router.lifespan_context(starlette_app):
        # 1. general_key sees only 5 'all' sources
        http_general = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=starlette_app),
            base_url="http://127.0.0.1:8001",
            headers={"Authorization": "Bearer general_key"},
        )
        async with http_general:
            async with streamable_http_client("http://127.0.0.1:8001/mcp", http_client=http_general) as (
                read_stream,
                write_stream,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {t.name for t in tools.tools}
                    assert names == {"search_knowledge", "get_document_section", "list_sources"}

                    sources_res = await session.call_tool("list_sources", {})
                    sources_data = json.loads(sources_res.content[0].text)
                    assert len(sources_data["sources"]) == 5
                    assert all(s["team"] == "all" for s in sources_data["sources"])

        # 2. finance_key gets identical NOT_FOUND for restricted HR ID vs made-up ID
        http_finance = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=starlette_app),
            base_url="http://127.0.0.1:8001",
            headers={"Authorization": "Bearer finance_key"},
        )
        async with http_finance:
            async with streamable_http_client("http://127.0.0.1:8001/mcp", http_client=http_finance) as (
                read_stream,
                write_stream,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    r_restricted = await session.call_tool(
                        "get_document_section",
                        {"doc_id": "hr-salary-bands", "section": "band-structure"},
                    )
                    r_missing = await session.call_tool(
                        "get_document_section",
                        {"doc_id": "fake-doc", "section": "fake-section"},
                    )
                    assert r_restricted.content[0].text == r_missing.content[0].text
                    assert json.loads(r_restricted.content[0].text) == {
                        "found": False,
                        "message": config.NOT_FOUND_MESSAGE,
                    }

        # 3. hr_key finds latest Leave Policy (24 days, v2.0) via search_knowledge
        http_hr = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=starlette_app),
            base_url="http://127.0.0.1:8001",
            headers={"Authorization": "Bearer hr_key"},
        )
        async with http_hr:
            async with streamable_http_client("http://127.0.0.1:8001/mcp", http_client=http_hr) as (
                read_stream,
                write_stream,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    res = await session.call_tool(
                        "search_knowledge",
                        {"query": "How many days of annual leave do employees get?"},
                    )
                    data = json.loads(res.content[0].text)
                    assert data["found"] is True
                    assert any(
                        r["doc_id"] == "hr-leave-policy" and r["version"] == "2.0" and "24 days" in r["text"]
                        for r in data["results"]
                    )
