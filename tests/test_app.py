"""Drives the Streamlit UI with a scripted model."""
from pathlib import Path

import langchain_groq
from streamlit.testing.v1 import AppTest
from test_finadvise import FakeLLM

from finadvise.graph import Route

APP = str(Path(__file__).parent.parent / "app.py")


def start(monkeypatch, *routes):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(langchain_groq, "ChatGroq", lambda **kwargs: FakeLLM(*routes))
    return AppTest.from_file(APP, default_timeout=30).run()


def test_missing_key_shows_setup_help(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception and "GROQ_API_KEY" in app.info[0].value


def test_expense_appears_in_chat(monkeypatch):
    app = start(monkeypatch, Route(intent="expense", amount=50, category="groceries"))
    app.chat_input[0].set_value("Add $50 for groceries").run()
    assert not app.exception and "50.00" in app.chat_message[1].markdown[0].value


def test_high_risk_buttons(monkeypatch):
    app = start(monkeypatch, Route(intent="advice"))
    app.chat_input[0].set_value("Should I invest all my savings?").run()
    assert app.warning and app.chat_input[0].disabled
    app.button[1].click().run()
    assert not app.exception and not app.warning and "I stopped there" in app.chat_message[1].markdown[0].value


def test_model_failure_is_reported(monkeypatch):
    app = start(monkeypatch)  # no scripted route, so the model call raises
    app.chat_input[0].set_value("hello").run()
    assert not app.exception and "Something went wrong" in app.chat_message[1].markdown[0].value
