"""The LangGraph workflow: route -> (confirm) -> one specialist node."""
from typing import Literal, Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from . import ledger, market

HIGH_RISK = ("liquidate", "all my savings", "life savings", "entire portfolio", "all my retirement", "loan to invest")
HISTORY_LIMIT = 10
PROFILE_FIELDS = ("age", "monthly_income", "goals", "risk_tolerance")


class Route(BaseModel):
    """What the user wants, plus any facts stated in the message."""

    intent: Literal["profile", "stock", "expense", "budget", "advice", "unknown"]
    ticker: Optional[str] = Field(None, description="Stock ticker, e.g. AAPL for Apple")
    amount: Optional[float] = Field(None, description="Expense amount, number only")
    category: Optional[str] = Field(None, description="Expense category, e.g. groceries")
    age: Optional[int] = None
    monthly_income: Optional[float] = Field(None, description="Income per month; divide yearly income by 12")
    goals: Optional[str] = None
    risk_tolerance: Optional[Literal["low", "medium", "high"]] = None


class State(TypedDict, total=False):
    user_input: str
    route: dict
    profile: dict
    expenses: list[dict]
    history: list[str]
    approved: bool
    reply: str


def is_high_risk(text: str) -> bool:
    return any(phrase in text.lower() for phrase in HIGH_RISK)


def build_graph(llm, stock_api_key: str | None = None, checkpointer=None):
    router = llm.with_structured_output(Route)

    def route(state: State) -> State:
        recent = "\n".join(state.get("history", []))
        result = router.invoke(
            "Classify the last message of a personal finance chat and extract only facts it states. "
            "Leave every other field empty.\n"
            "profile = shares personal details; stock = asks for a price; expense = logs spending; "
            "budget = asks for a spending summary; advice = asks a money question; unknown = anything else.\n"
            f"Recent chat:\n{recent or '(none)'}\n\nLast message: {state['user_input']}"
        ).model_dump()
        known = {f: result[f] for f in PROFILE_FIELDS if result[f] is not None}
        return {"route": result, "profile": {**state.get("profile", {}), **known}, "approved": False}

    def confirm(state: State) -> State:
        # Pauses the graph until the app resumes it with the user's decision.
        return {"approved": bool(interrupt("This could affect a large part of your savings."))}

    def cancelled(state: State) -> State:
        return {"reply": "Okay, I stopped there. For a decision this size, consider a licensed financial adviser."}

    def profile(state: State) -> State:
        saved = state["profile"]
        missing = [f.replace("_", " ") for f in PROFILE_FIELDS if f not in saved]
        facts = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in saved.items())
        reply = f"Saved. {facts}." if facts else "I don't know anything about you yet."
        return {"reply": reply + (f" You can also tell me your {', '.join(missing)}." if missing else "")}

    def stock(state: State) -> State:
        try:
            symbol, price, date = market.latest_close(state["route"]["ticker"], stock_api_key)
        except market.MarketError as error:
            return {"reply": str(error)}
        return {"reply": f"**{symbol}** closed at **{price:,.2f}** on {date}."}

    def expense(state: State) -> State:
        try:
            item = ledger.make_expense(state["route"]["amount"] or 0, state["route"]["category"])
        except ValueError:
            return {"reply": "How much did you spend? For example: *Add $50 for groceries*"}
        expenses = [*state.get("expenses", []), item]
        total = ledger.totals(expenses)[item["category"]]
        return {
            "expenses": expenses,
            "reply": f"Added **{item['amount']:,.2f}** to {item['category']}. Category total: {total:,.2f}.",
        }

    def budget(state: State) -> State:
        return {"reply": ledger.budget_table(state.get("expenses", []), state["profile"].get("monthly_income"))}

    def advice(state: State) -> State:
        warning = "The user confirmed a high-risk question. Lead with the downsides. " if state["approved"] else ""
        response = llm.invoke(
            "You are a careful personal finance educator. Give general education in plain language, "
            "not personalised investment advice. Never invent figures. " + warning +
            f"\nUser profile: {state['profile'] or 'unknown'}"
            f"\nSpending by category: {ledger.totals(state.get('expenses', [])) or 'none logged'}"
            f"\nRecent chat: {state.get('history', [])}\nQuestion: {state['user_input']}"
        )
        return {"reply": response.content}

    def fallback(state: State) -> State:
        return {"reply": "I can help with stock prices, expenses, budgets and money questions. What would you like?"}

    def remember(state: State) -> State:
        turn = [f"User: {state['user_input']}", f"Assistant: {state['reply']}"]
        return {"history": [*state.get("history", []), *turn][-HISTORY_LIMIT:]}

    def after_route(state: State) -> str:
        intent = state["route"]["intent"]
        if intent in ("advice", "unknown") and is_high_risk(state["user_input"]):
            return "confirm"
        return "fallback" if intent == "unknown" else intent

    builder = StateGraph(State)
    specialists = {
        "profile": profile, "stock": stock, "expense": expense, "budget": budget,
        "advice": advice, "fallback": fallback, "cancelled": cancelled,
    }
    for name, node in {"router_node": route, "confirm": confirm, "remember": remember}.items():
        builder.add_node(name, node)
    for name, node in specialists.items():
        # Node names must not clash with state keys such as "profile".
        builder.add_node(f"{name}_node", node)
        builder.add_edge(f"{name}_node", "remember")
    targets = {name: f"{name}_node" for name in specialists if name != "cancelled"}
    builder.add_edge(START, "router_node")
    builder.add_edge("remember", END)
    builder.add_conditional_edges("router_node", after_route, {**targets, "confirm": "confirm"})
    builder.add_conditional_edges("confirm", lambda s: "advice_node" if s["approved"] else "cancelled_node",
                                  ["advice_node", "cancelled_node"])
    return builder.compile(checkpointer=checkpointer or InMemorySaver())
