# 💸 FinAdvise

[![tests](https://github.com/Ifthiyaz/FinAdviser-ai-agents/actions/workflows/tests.yml/badge.svg)](https://github.com/Ifthiyaz/FinAdviser-ai-agents/actions/workflows/tests.yml)

A small, readable **LangGraph** project: a personal finance chat assistant that logs spending, checks stock prices, answers money questions, and pauses for your confirmation before high-risk topics.

![FinAdvise showing a budget table and spending by category](docs/screenshot.jpg)

*Screenshot taken with sample data and a scripted model.*

## What it shows

- **Structured routing:** one LLM call returns a typed intent plus the ticker, amount or profile facts.
- **Code does the maths:** expenses and budgets are calculated in Python, so the LLM can't invent totals.
- **Human in the loop:** risky questions stop at a LangGraph `interrupt()` until you choose Continue or Stop.
- **Memory:** a checkpointer keeps your profile, expenses and recent chat for the session.
- **Tested without API keys:** the graph and the Streamlit UI run against a scripted model.

```mermaid
flowchart LR
    A[Message] --> R[Router LLM]
    R --> P[Profile]
    R --> S[Stock price]
    R --> E[Log expense]
    R --> B[Budget]
    R --> F[Help]
    R --> D[Advice LLM]
    R -->|high risk| C{You confirm?}
    C -->|Continue| D
    C -->|Stop| X[Stopped]
```

## Run it

You need Python 3.10+ and a [Groq API key](https://console.groq.com/keys). Stock prices also need an [Alpha Vantage key](https://www.alphavantage.co/support/#api-key).

```bash
git clone https://github.com/Ifthiyaz/FinAdviser-ai-agents
cd FinAdviser-ai-agents
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
streamlit run app.py
```

Add your keys to `.env` before the last step. Never commit that file.

## Try asking

- `I earn 4000 a month and I'm saving for a house`
- `Add $50 for groceries`
- `Show my budget`
- `What is Apple's stock price?`
- `Should I put all my savings in one stock?`

## Code map

| File | Purpose |
|---|---|
| `finadvise/graph.py` | LangGraph workflow, routing, memory and confirmation |
| `finadvise/ledger.py` | Expense and budget calculations |
| `finadvise/market.py` | Alpha Vantage prices and error handling |
| `app.py` | Streamlit interface |
| `tests/` | Run with `pip install pytest` then `pytest` |

## Limits

- Data lasts for the browser session only; nothing is saved to disk.
- Your messages are sent to Groq to generate answers.
- Amounts have no currency conversion.
- For education only. This is not financial advice.

## More

- [How I built it (Medium)](https://medium.com/@Ifthiyaz_Ahamed/building-finadvise-an-ai-powered-personal-finance-assistant-using-langgraph-llms-3bacc92b379c)
- [LinkedIn](https://www.linkedin.com/in/ifthiyazahamed) · [Website](https://ifthiyaz.com)

If this helped you learn LangGraph, a ⭐ helps others find it.
