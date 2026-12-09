"""Temporary AI usage page: token log, cost estimate, balance left."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app import llm_usage


@pytest.fixture
def files(migrated, tmp_path):
    migrated.config.update(
        LLM_USAGE_FILE=str(tmp_path / "usage.jsonl"),
        LLM_BUDGET_FILE=str(tmp_path / "budget.json"),
    )
    return tmp_path


def usage(i=1000, o=500, read=0, write=0):
    return SimpleNamespace(
        input_tokens=i,
        output_tokens=o,
        cache_read_input_tokens=read,
        cache_creation_input_tokens=write,
    )


def test_record_and_cost(files):
    llm_usage.record("claude-sonnet-5-5", usage(1_000_000, 100_000, 2_000_000, 400_000))
    llm_usage.record("claude-sonnet-5-5", None)  # a reply without usage is skipped
    [row] = llm_usage.rows()
    # 2 + 1 + 0.2 + 1 dollars
    assert llm_usage.cost(row) == pytest.approx(4.2)
    s = llm_usage.summary()
    assert s["totals"]["today"].calls == 1
    assert s["left"] is None


def test_unknown_model_counts_tokens_but_no_cost(files):
    llm_usage.record("some-other-model", usage())
    t = llm_usage.summary()["totals"]["all"]
    assert (t.calls, t.unpriced, t.cost) == (1, 1, 0)


def test_balance_subtracts_only_later_calls(files):
    old = datetime.now(UTC) - timedelta(days=40)
    (files / "usage.jsonl").write_text(
        json.dumps(
            {
                "at": old.isoformat(),
                "model": "claude-sonnet-5-5",
                "input_tokens": 1_000_000,
            }
        )
        + "\n"
        + "{broken\n"
    )
    llm_usage.set_budget(10.0)
    llm_usage.record("claude-sonnet-5-5", usage(1_000_000, 0))
    s = llm_usage.summary()
    assert s["left"] == pytest.approx(8.0)
    assert s["totals"]["all"].calls == 2 and s["totals"]["month"].calls == 1


def test_page_is_admin_only(files, make_client):
    assert make_client("viewer").get("/admin/ai-usage/").status_code in (302, 403)
    admin = make_client("admin")
    llm_usage.record("claude-sonnet-5-5", usage())
    page = admin.get("/admin/ai-usage/").get_data(as_text=True)
    assert (
        "Разход на изкуствения интелект" in page
        and "Не е въведен наличен кредит" in page
    )
    r = admin.post(
        "/admin/ai-usage/budget", data={"balance": "5,5"}, follow_redirects=True
    )
    assert "5.50 $" in r.get_data(as_text=True)
    r = admin.post(
        "/admin/ai-usage/budget", data={"balance": "abc"}, follow_redirects=True
    )
    assert "Въведете сума" in r.get_data(as_text=True)


def test_llm_call_is_recorded(files, monkeypatch):
    from app import llm

    reply = SimpleNamespace(stop_reason="refusal", content=[], usage=usage(10, 20))
    monkeypatch.setattr(
        llm,
        "_client",
        lambda: SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: reply)),
    )
    monkeypatch.setattr(llm, "_school_context", lambda school: "")
    with pytest.raises(llm.LlmError):  # refused, but the tokens were still spent
        llm._ask("x", {}, [])
    [row] = llm_usage.rows()
    assert (row["input_tokens"], row["output_tokens"]) == (10, 20)
