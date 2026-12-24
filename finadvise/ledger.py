"""Expense arithmetic. Totals are computed here, never by the LLM."""
from collections import defaultdict


def make_expense(amount: float, category: str | None) -> dict:
    if amount <= 0:
        raise ValueError("Expense amount must be greater than zero")
    return {"amount": round(amount, 2), "category": (category or "other").strip().lower() or "other"}


def totals(expenses: list[dict]) -> dict[str, float]:
    by_category: dict[str, float] = defaultdict(float)
    for expense in expenses:
        by_category[expense["category"]] += expense["amount"]
    return {c: round(t, 2) for c, t in sorted(by_category.items(), key=lambda item: -item[1])}


def budget_table(expenses: list[dict], monthly_income: float | None = None) -> str:
    if not expenses:
        return "You haven't logged any expenses yet. Try: *Add $50 for groceries*"
    by_category = totals(expenses)
    spent = sum(by_category.values())
    lines = ["| Category | Spent | Share |", "|---|---:|---:|"]
    lines += [f"| {c.title()} | {t:,.2f} | {t / spent:.0%} |" for c, t in by_category.items()]
    lines.append(f"| **Total** | **{spent:,.2f}** | |")
    if monthly_income:
        lines.append(f"\nLeft from your monthly income of {monthly_income:,.2f}: **{monthly_income - spent:,.2f}**")
    return "\n".join(lines)
