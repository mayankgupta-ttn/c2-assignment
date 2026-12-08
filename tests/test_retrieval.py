"""Unit and integration tests for Step 4: team-filtered retrieval and reranking."""

from unittest.mock import MagicMock, patch

import pytest

from app import retrieval
from app.auth import AuthError


def test_retrieve_applies_team_filter_before_search():
    """Verify Chroma receives the `where` team filter at query time (never post-filtered)."""
    fake_collection = MagicMock()
    fake_collection.query.return_value = {
        "ids": [["all-code-of-conduct::respectful-workplace"]],
        "documents": [["Code of Conduct > Respectful Workplace:\nBe respectful."]],
        "metadatas": [[{"team": "all", "chunk_id": "all-code-of-conduct::respectful-workplace"}]],
        "distances": [[0.2]],
    }
    fake_embedder = MagicMock()
    fake_embedder.encode.return_value = MagicMock(tolist=lambda: [[0.1, 0.2, 0.3]])
    fake_reranker = MagicMock()
    fake_reranker.predict.return_value = [4.5]

    with (
        patch.object(retrieval, "get_chroma_collection", return_value=fake_collection),
        patch.object(retrieval, "_get_embedder", return_value=fake_embedder),
        patch.object(retrieval, "_get_reranker", return_value=fake_reranker),
    ):
        results = retrieval.retrieve("respectful workplace", team="general")

    _, kwargs = fake_collection.query.call_args
    assert kwargs["where"] == {"team": {"$in": ["all"]}}
    assert len(results) == 1
    assert results[0]["score"] == 4.5


def test_retrieve_rejects_unknown_team():
    with pytest.raises(AuthError):
        retrieval.retrieve("anything", team="ceo")


def test_retrieve_returns_empty_when_below_threshold():
    fake_collection = MagicMock()
    fake_collection.query.return_value = {
        "ids": [["all-office-holiday-list::office-hours"]],
        "documents": [["Office hours are 9:30 to 18:00."]],
        "metadatas": [[{"team": "all", "chunk_id": "all-office-holiday-list::office-hours"}]],
        "distances": [[0.8]],
    }
    fake_embedder = MagicMock()
    fake_embedder.encode.return_value = MagicMock(tolist=lambda: [[0.1, 0.2, 0.3]])
    fake_reranker = MagicMock()
    fake_reranker.predict.return_value = [-5.2]

    with (
        patch.object(retrieval, "get_chroma_collection", return_value=fake_collection),
        patch.object(retrieval, "_get_embedder", return_value=fake_embedder),
        patch.object(retrieval, "_get_reranker", return_value=fake_reranker),
    ):
        results = retrieval.retrieve("what is the dress code", team="general", min_score=0.0)

    assert results == []


def test_finance_cannot_retrieve_hr_chunks_from_chroma():
    results = retrieval.retrieve("What is the salary range for Band C?", team="finance", min_score=-999)
    assert all(r["metadata"]["team"] in ("finance", "all") for r in results)
    assert not any(r["metadata"]["team"] == "hr" for r in results)
    # With default threshold, irrelevant fallback chunks are filtered out completely.
    assert retrieval.retrieve("What is the salary range for Band C?", team="finance") == []


def test_hr_cannot_retrieve_finance_chunks_from_chroma():
    results = retrieval.retrieve("daily meal allowance for international travel", team="hr", min_score=-999)
    assert all(r["metadata"]["team"] in ("hr", "all") for r in results)
    assert not any(r["metadata"]["team"] == "finance" for r in results)


def test_general_retrieves_only_all_chunks_and_finds_handbook_subsection():
    results = retrieval.retrieve(
        "How many days a year can I work from another country?",
        team="general",
    )
    assert len(results) >= 1
    assert all(r["metadata"]["team"] == "all" for r in results)
    assert any(r["chunk_id"] == "all-employee-handbook::5.3" for r in results)


def test_hr_retrieves_latest_leave_policy_only():
    results = retrieval.retrieve("How many days of annual leave do employees get?", team="hr")
    leave_chunks = [r for r in results if r["metadata"]["doc_id"] == "hr-leave-policy"]
    assert len(leave_chunks) >= 1
    assert all(r["metadata"]["version"] == "2.0" for r in leave_chunks)


@pytest.mark.parametrize(
    "query",
    [
        "What is the company policy on pets in the office?",
        "What is the CEO's salary?",
        "What is the dress code?",
        "Does the Company offer stock options?",
    ],
)
def test_out_of_scope_queries_return_empty_list(query):
    assert retrieval.retrieve(query, team="general") == []
