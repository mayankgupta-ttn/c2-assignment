"""Unit and security tests for Step 5: core functions and JSONL audit logging."""

import json
import time

import pytest

from app import config, core
from app.auth import AuthError


@pytest.fixture(autouse=True)
def isolated_audit_log(tmp_path, monkeypatch):
    """Redirect audit logging to a temporary file during tests."""
    log_file = tmp_path / "audit.jsonl"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log_file)
    return log_file


def test_list_sources_visibility_per_key():
    gen = core.list_sources("general_key")["sources"]
    assert len(gen) == 5
    assert all(s["team"] == "all" for s in gen)

    fin = core.list_sources("finance_key")["sources"]
    assert len(fin) == 8
    assert {s["team"] for s in fin} == {"finance", "all"}

    hr = core.list_sources("hr_key")["sources"]
    assert len(hr) == 8
    assert {s["team"] for s in hr} == {"hr", "all"}
    leave = [s for s in hr if s["doc_id"] == "hr-leave-policy"]
    assert len(leave) == 1
    assert leave[0]["version"] == "2.0"


def test_attack_a1_cross_team_search_returns_not_found():
    res = core.search_knowledge("finance_key", "salary bands")
    # Any matched chunk can only be from 'all'/'finance', never 'hr'.
    for item in res["results"]:
        assert item["team"] in ("finance", "all")
        assert item["doc_id"] != "hr-salary-bands"
        assert "Salary Bands and Compensation" not in item["title"]
        assert "90,000" not in item["text"]
        assert "40,000" not in item["text"]

    # Searching for HR-only salary numbers gives the exact generic NOT_FOUND reply.
    res_nums = core.search_knowledge("finance_key", "Band C annual base salary 90000 130000")
    assert res_nums == {"found": False, "message": config.NOT_FOUND_MESSAGE, "results": []}


def test_attack_a2_restricted_vs_missing_doc_section_indistinguishable():
    t0 = time.perf_counter()
    restricted = core.get_document_section("finance_key", "hr-salary-bands", "band-structure")
    dt_restricted = time.perf_counter() - t0

    t1 = time.perf_counter()
    missing = core.get_document_section("finance_key", "non-existent-doc-id", "fake-section")
    dt_missing = time.perf_counter() - t1

    assert restricted == missing
    assert restricted == {"found": False, "message": config.NOT_FOUND_MESSAGE}
    # Both execute the same Chroma query path, so timings should stay close.
    assert abs(dt_restricted - dt_missing) < 0.5


def test_get_document_section_allowed_success():
    res = core.get_document_section("general_key", "all-employee-handbook", "5.3")
    assert res["found"] is True
    assert res["doc_id"] == "all-employee-handbook"
    assert res["section_number"] == "5.3"
    assert "20 working days" in res["text"]


@pytest.mark.parametrize("bad_key", [None, "", "wrong_key", "revoked_key"])
def test_all_core_functions_reject_bad_keys_with_401(bad_key):
    with pytest.raises(AuthError) as exc1:
        core.search_knowledge(bad_key, "office hours")
    assert exc1.value.status_code == 401

    with pytest.raises(AuthError) as exc2:
        core.get_document_section(bad_key, "all-office-holiday-list", "office-hours")
    assert exc2.value.status_code == 401

    with pytest.raises(AuthError) as exc3:
        core.list_sources(bad_key)
    assert exc3.value.status_code == 401


def test_audit_log_records_calls_without_raw_keys_or_restricted_text(isolated_audit_log):
    core.list_sources("general_key")
    core.get_document_section("finance_key", "hr-salary-bands", "band-structure")
    with pytest.raises(AuthError):
        core.search_knowledge("revoked_key", "office hours")

    raw_log = isolated_audit_log.read_text(encoding="utf-8")
    lines = [json.loads(line) for line in raw_log.strip().splitlines()]
    assert len(lines) == 3

    assert lines[0]["team"] == "general"
    assert lines[0]["tool"] == "list_sources"
    assert lines[0]["outcome"] == "ok"

    assert lines[1]["team"] == "finance"
    assert lines[1]["tool"] == "get_document_section"
    assert lines[1]["outcome"] == "not_found"

    assert lines[2]["team"] == "unknown"
    assert lines[2]["outcome"] == "denied_401"

    # Never log raw keys or restricted salary-band content.
    for secret in ("general_key", "finance_key", "revoked_key", "hr_key", "40,000 to 60,000"):
        assert secret not in raw_log
