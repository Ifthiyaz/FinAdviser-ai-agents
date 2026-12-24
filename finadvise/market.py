"""Daily closing prices from Alpha Vantage."""
import re

import requests

URL = "https://www.alphavantage.co/query"
SYMBOL = re.compile(r"[A-Z0-9]{1,6}([.-][A-Z]{1,4})?")


class MarketError(Exception):
    """A problem that is safe to show to the user."""


def latest_close(symbol: str | None, api_key: str | None) -> tuple[str, float, str]:
    """Return (symbol, closing price, date)."""
    symbol = (symbol or "").strip().upper()
    if not SYMBOL.fullmatch(symbol):
        raise MarketError("I couldn't identify the stock. Please include its ticker, e.g. AAPL.")
    if not api_key:
        raise MarketError("Stock prices need ALPHA_VANTAGE_API_KEY in your .env file.")
    try:
        response = requests.get(
            URL,
            params={"function": "TIME_SERIES_DAILY", "symbol": symbol, "apikey": api_key},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        # The exception text contains the request URL, including the API key,
        # so it must not be shown, logged or chained.
        raise MarketError("The market data service is unavailable. Please try again later.") from None
    series = data.get("Time Series (Daily)")
    if series:
        date = max(series)
        return symbol, float(series[date]["4. close"]), date
    if "Note" in data or "Information" in data:
        raise MarketError("The Alpha Vantage request was refused, usually because the free limit was reached.")
    raise MarketError(f"No price data was found for {symbol}.")
