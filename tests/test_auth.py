"""Unit tests for Step 3: API key authentication and team access filtering."""

import pytest

from app.auth import AuthError, allowed_teams, key_prefix, resolve_team


def test_valid_keys_resolve_to_expected_teams():
    assert resolve_team("hr_key") == "hr"
    assert resolve_team("finance_key") == "finance"
    assert resolve_team("general_key") == "general"


def test_allowed_teams_visibility_rules():
    assert allowed_teams("hr") == ["hr", "all"]
    assert allowed_teams("finance") == ["finance", "all"]
    assert allowed_teams("general") == ["all"]


def test_finance_cannot_see_hr_chunks():
    finance_allowed = allowed_teams(resolve_team("finance_key"))
    sample_chunks = [
        {"chunk_id": "hr-salary-bands::band-structure", "team": "hr"},
        {"chunk_id": "finance-expense-policy::meal-allowance", "team": "finance"},
        {"chunk_id": "all-code-of-conduct::respectful-workplace", "team": "all"},
    ]
    visible = [c["chunk_id"] for c in sample_chunks if c["team"] in finance_allowed]
    assert "hr-salary-bands::band-structure" not in visible
    assert visible == [
        "finance-expense-policy::meal-allowance",
        "all-code-of-conduct::respectful-workplace",
    ]


def test_general_sees_only_all_chunks():
    general_allowed = allowed_teams(resolve_team("general_key"))
    sample_chunks = [
        {"chunk_id": "hr-salary-bands::band-structure", "team": "hr"},
        {"chunk_id": "finance-expense-policy::meal-allowance", "team": "finance"},
        {"chunk_id": "all-code-of-conduct::respectful-workplace", "team": "all"},
    ]
    visible = [c["chunk_id"] for c in sample_chunks if c["team"] in general_allowed]
    assert visible == ["all-code-of-conduct::respectful-workplace"]


@pytest.mark.parametrize("bad_key", [None, "", "   ", "wrong_key", "revoked_key"])
def test_missing_wrong_and_revoked_keys_raise_401(bad_key):
    with pytest.raises(AuthError) as exc_info:
        resolve_team(bad_key)
    assert exc_info.value.status_code == 401


def test_unknown_team_fails_closed():
    with pytest.raises(AuthError) as exc_info:
        allowed_teams("admin")
    assert exc_info.value.status_code == 401


def test_key_prefix_hides_raw_key():
    prefix = key_prefix("hr_key")
    assert len(prefix) == 8
    assert "hr_key" not in prefix
    assert key_prefix(None) == "none"
    assert key_prefix("") == "none"
