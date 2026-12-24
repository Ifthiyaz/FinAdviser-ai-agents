"""Streamlit chat UI for FinAdvise."""
import logging
import os
import uuid

import streamlit as st
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.types import Command

from finadvise import ledger
from finadvise.graph import build_graph

load_dotenv()
DEFAULT_MODEL = "openai/gpt-oss-120b"

st.set_page_config(page_title="FinAdvise", page_icon="💸", layout="centered")
st.title("💸 FinAdvise")
st.caption("Track spending, check stock prices and ask money questions. Educational use only, not financial advice.")

if not os.getenv("GROQ_API_KEY"):
    st.info("Add your free Groq key to finish setup: copy `.env.example` to `.env`, fill in `GROQ_API_KEY`, then restart.")
    st.stop()

session = st.session_state
if "graph" not in session:
    llm = ChatGroq(model=os.getenv("GROQ_MODEL") or DEFAULT_MODEL, temperature=0)
    session.graph = build_graph(llm, os.getenv("ALPHA_VANTAGE_API_KEY"))
    session.config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    session.messages = []
    session.pending = None


def run(graph_input) -> None:
    """Run or resume the graph, then store the reply or the pending confirmation."""
    try:
        with st.spinner("Thinking..."):
            result = session.graph.invoke(graph_input, session.config)
    except Exception:
        logging.exception("Graph run failed")
        session.pending = None
        reply = "Something went wrong while contacting the AI model. Check your key and model name, then try again."
    else:
        interrupts = result.get("__interrupt__")
        session.pending = interrupts[0].value if interrupts else None
        reply = None if interrupts else result["reply"]
    if reply:
        session.messages.append(("assistant", reply))


for role, content in session.messages:
    with st.chat_message(role):
        # Escape $ so amounts are not rendered as LaTeX.
        st.markdown(content.replace("$", r"\$"))

if session.pending:
    st.warning(f"{session.pending} Do you want general information about it anyway?")
    yes, no, _ = st.columns([1, 1, 3])
    if yes.button("Continue"):
        run(Command(resume=True))
        st.rerun()
    if no.button("Stop"):
        run(Command(resume=False))
        st.rerun()

if text := st.chat_input("Try: Add $50 for groceries", disabled=bool(session.pending)):
    session.messages.append(("user", text))
    with st.chat_message("user"):
        st.markdown(text.replace("$", r"\$"))
    run({"user_input": text})
    st.rerun()

with st.sidebar:
    values = session.graph.get_state(session.config).values
    st.subheader("Spending")
    spending = ledger.totals(values.get("expenses", []))
    for category, amount in spending.items():
        st.progress(amount / sum(spending.values()), text=f"{category.title()}: {amount:,.2f}")
    if not spending:
        st.caption("Nothing logged yet.")
    st.subheader("Your profile")
    for key, value in values.get("profile", {}).items():
        st.write(f"**{key.replace('_', ' ').capitalize()}:** {f'{value:,.2f}' if isinstance(value, float) else value}")
    st.caption("Kept in memory for this session only.")
