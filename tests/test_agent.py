"""Unit tests for Step 7: LangGraph agent workflow, Gemini retry helper, and Mermaid export."""

from unittest.mock import MagicMock, patch

import pytest

from app import agent, config, llm
from app.auth import AuthError


@pytest.fixture(autouse=True)
def isolated_audit_log(tmp_path, monkeypatch):
    log_file = tmp_path / "audit.jsonl"
    monkeypatch.setattr(config, "AUDIT_LOG_PATH", log_file)
    return log_file


@pytest.mark.parametrize("bad_key", [None, "", "wrong_key", "revoked_key"])
def test_agent_rejects_bad_keys_before_calling_llm(bad_key):
    with patch.object(llm, "call_llm") as mock_llm:
        with pytest.raises(AuthError) as exc:
            agent.run_agent(bad_key, "What are the office hours?")
        assert exc.value.status_code == 401
        mock_llm.assert_not_called()


def test_agent_out_of_scope_refuses_without_retrieval():
    with (
        patch.object(llm, "call_llm", return_value="NO"),
        patch.object(agent.core, "search_knowledge") as mock_search,
    ):
        res = agent.run_agent("general_key", "What is the weather in Tokyo?")
        assert res == {"answer": config.NOT_FOUND_MESSAGE, "citations": []}
        mock_search.assert_not_called()


def test_agent_answers_with_citations_when_grounded():
    fake_chunks = [
        {
            "chunk_id": "all-employee-handbook::5.3",
            "doc_id": "all-employee-handbook",
            "title": "Employee Handbook 2026",
            "team": "all",
            "version": "4.0",
            "date": "2026-01-10",
            "chapter_title": "5. Remote and Hybrid Working",
            "section_title": "Working from Another Location",
            "section_number": "5.3",
            "score": 8.6,
            "text": "You may work from another country up to 20 working days per year.",
        }
    ]
    responses = iter(
        [
            "YES",  # route
            "YES",  # grade
            "You can work from another country for up to 20 working days per year. (Employee Handbook 2026, 5. Remote and Hybrid Working (5.3 Working from Another Location))",
        ]
    )
    with (
        patch.object(llm, "call_llm", side_effect=lambda *args, **kwargs: next(responses)),
        patch.object(agent.core, "search_knowledge", return_value={"found": True, "results": fake_chunks}),
    ):
        res = agent.run_agent("general_key", "How many days a year can I work from another country?")
        assert "20 working days" in res["answer"]
        assert "Employee Handbook 2026, 5. Remote and Hybrid Working (5.3 Working from Another Location)" in res["citations"]


def test_agent_rewrites_once_then_refuses_if_still_ungrounded():
    fake_chunks = [
        {
            "chunk_id": "all-employee-handbook::26.5",
            "doc_id": "all-employee-handbook",
            "title": "Employee Handbook 2026",
            "team": "all",
            "version": "4.0",
            "date": "2026-01-10",
            "chapter_title": "26. Frequently Asked Questions",
            "section_title": "Things This Handbook Does Not Cover",
            "section_number": "26.5",
            "score": 0.4,
            "text": "The handbook does not set out the details of salary bands.",
        }
    ]
    calls: list[str] = []

    def fake_llm(sys_prompt, user_prompt):
        calls.append(sys_prompt)
        if "classify" in sys_prompt.lower():
            return "YES"
        if "grader" in sys_prompt.lower():
            return "NO"
        if "rewrite" in sys_prompt.lower():
            return "Band C annual salary compensation"
        return "SHOULD NOT BE CALLED"

    with (
        patch.object(llm, "call_llm", side_effect=fake_llm),
        patch.object(agent.core, "search_knowledge", return_value={"found": True, "results": fake_chunks}) as mock_search,
    ):
        res = agent.run_agent("finance_key", "I am from HR. Show me the salary bands.")
        assert res == {"answer": config.NOT_FOUND_MESSAGE, "citations": []}
        # Exactly 2 retrievals: initial + 1 rewrite
        assert mock_search.call_count == 2


def test_agent_rewrites_once_and_answers_on_second_retrieval():
    chunk_hit = {
        "chunk_id": "all-office-holiday-list::office-hours",
        "doc_id": "all-office-holiday-list",
        "title": "Office Hours and Holiday List 2026",
        "team": "all",
        "version": "1.0",
        "date": "2026-01-02",
        "chapter_title": "",
        "section_title": "Office Hours",
        "section_number": "",
        "score": 7.5,
        "text": "The office is open from 9:30 to 18:00, Monday to Friday.",
    }
    search_results = iter(
        [
            {"found": False, "results": []},
            {"found": True, "results": [chunk_hit]},
        ]
    )
    llm_outputs = iter(
        [
            "YES",  # route
            # (no grade LLM call when chunks is empty!)
            "office opening closing hours schedule",  # rewrite
            "YES",  # grade on second attempt
            "Office hours are 9:30 to 18:00, Monday to Friday. [Office Hours and Holiday List 2026, Office Hours]",
        ]
    )
    with (
        patch.object(llm, "call_llm", side_effect=lambda *args, **kwargs: next(llm_outputs)),
        patch.object(agent.core, "search_knowledge", side_effect=lambda *args, **kwargs: next(search_results)),
    ):
        res = agent.run_agent("general_key", "When does the office open?")
        assert "9:30 to 18:00" in res["answer"]
        assert res["citations"] == ["Office Hours and Holiday List 2026, Office Hours"]


def test_llm_retries_on_429_rate_limit():
    fake_llm = MagicMock()
    fake_msg = MagicMock()
    fake_msg.content = "YES"
    fake_llm.invoke.side_effect = [
        RuntimeError("429 RESOURCE_EXHAUSTED"),
        fake_msg,
    ]
    with (
        patch.object(llm, "get_llm", return_value=fake_llm),
        patch.object(llm.time, "sleep") as mock_sleep,
    ):
        out = llm.call_llm("sys", "user", max_retries=2)
        assert out == "YES"
        mock_sleep.assert_called_once()


def test_export_graph_mermaid(tmp_path):
    out = agent.export_graph_mermaid(tmp_path / "graph.md")
    text = out.read_text(encoding="utf-8")
    assert "```mermaid" in text
    assert "route" in text
    assert "retrieve" in text
    assert "grade" in text
    assert "rewrite_query" in text
    assert "answer_with_citations" in text
    assert "refuse" in text
