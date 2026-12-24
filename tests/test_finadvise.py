from types import SimpleNamespace

import pytest
import requests
from langgraph.types import Command

from finadvise import ledger, market
from finadvise.graph import Route, build_graph


class FakeLLM:
    """Returns scripted routes and records the prompts it receives."""

    def __init__(self, *routes):
        self.routes = list(routes)
        self.prompts = []

    def with_structured_output(self, _schema):
        return SimpleNamespace(invoke=self._route)

    def _route(self, prompt):
        self.prompts.append(prompt)
        return self.routes.pop(0)

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return SimpleNamespace(content="ADVICE")


def chat(*routes):
    llm = FakeLLM(*routes)
    graph = build_graph(llm)
    config = {"configurable": {"thread_id": "t"}}
    return llm, lambda value: graph.invoke(value if isinstance(value, Command) else {"user_input": value}, config)


def test_budget_adds_up_real_expenses_across_turns():
    _, say = chat(
        Route(intent="expense", amount=50, category="Groceries"),
        Route(intent="expense", amount=25.5, category="groceries"),
        Route(intent="expense", amount=100, category="rent", monthly_income=1000),
        Route(intent="budget"),
    )
    say("Add $50 for groceries")
    assert "75.50" in say("and 25.50 more")["reply"]
    say("100 rent, I earn 1000 a month")
    reply = say("show my budget")["reply"]
    assert "175.50" in reply and "824.50" in reply


def test_expense_without_amount_is_not_saved():
    _, say = chat(Route(intent="expense", category="food"))
    result = say("add food")
    assert "How much" in result["reply"] and not result.get("expenses")


def test_profile_is_remembered_and_reaches_advice():
    llm, say = chat(Route(intent="profile", age=30, risk_tolerance="low"), Route(intent="profile", goals="a house"),
                    Route(intent="advice"))
    say("I am 30 and cautious")
    assert say("saving for a house")["profile"] == {"age": 30, "risk_tolerance": "low", "goals": "a house"}
    say("how should I save?")
    assert "a house" in llm.prompts[-1] and "I am 30 and cautious" in llm.prompts[-1]


@pytest.mark.parametrize("approve, expected", [(True, "ADVICE"), (False, "I stopped there")])
def test_high_risk_question_waits_for_the_user(approve, expected):
    llm, say = chat(Route(intent="advice"))
    assert say("Should I put all my savings in one stock?")["__interrupt__"]
    assert len(llm.prompts) == 1  # no advice generated before the decision
    assert expected in say(Command(resume=approve))["reply"]


def test_new_message_after_unanswered_confirmation_starts_fresh():
    _, say = chat(Route(intent="advice"), Route(intent="budget"))
    say("Should I invest my life savings?")
    result = say("show my budget")
    assert "__interrupt__" not in result and "haven't logged" in result["reply"]


def test_unknown_message_gets_help():
    _, say = chat(Route(intent="unknown"))
    assert "I can help" in say("asdf")["reply"]


def fake_get(payload):
    return lambda *a, **k: SimpleNamespace(raise_for_status=lambda: None, json=lambda: payload)


def test_latest_close_uses_newest_date(monkeypatch):
    series = {"2026-01-02": {"4. close": "10"}, "2026-01-05": {"4. close": "12.5"}}
    monkeypatch.setattr(requests, "get", fake_get({"Time Series (Daily)": series}))
    assert market.latest_close("brk.b", "k") == ("BRK.B", 12.5, "2026-01-05")


@pytest.mark.parametrize("payload, text", [({"Information": "x"}, "limit"), ({"Note": "x"}, "limit"),
                                           ({"Error Message": "x"}, "No price data")])
def test_market_refusals(monkeypatch, payload, text):
    monkeypatch.setattr(requests, "get", fake_get(payload))
    with pytest.raises(market.MarketError, match=text):
        market.latest_close("AAPL", "k")


def test_network_error_never_reveals_the_api_key(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("https://host/query?apikey=SECRET")

    monkeypatch.setattr(requests, "get", fail)
    with pytest.raises(market.MarketError) as error:
        market.latest_close("AAPL", "SECRET")
    assert "SECRET" not in str(error.value) and error.value.__suppress_context__


@pytest.mark.parametrize("symbol", [None, "", "not a ticker", "A&apikey=x"])
def test_bad_symbols_are_rejected(symbol):
    with pytest.raises(market.MarketError, match="ticker"):
        market.latest_close(symbol, "k")


def test_negative_expense_is_rejected():
    with pytest.raises(ValueError):
        ledger.make_expense(-5, "food")
