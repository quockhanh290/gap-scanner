"""Paced, incremental Yahoo chart API client for daily bars."""

import datetime as dt
import json
import logging
from pathlib import Path
import time
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

ET = ZoneInfo("America/New_York")
LOG = logging.getLogger(__name__)
_last_request_at = 0.0


def spy_traded_today(now_et: dt.datetime, http=requests) -> bool | None:
    """Confirm the current US trading session from Yahoo's SPY minute chart."""
    try:
        if now_et.tzinfo is None:
            raise ValueError("now_et must be timezone-aware")
        now_et = now_et.astimezone(ET)
        url = "https://query2.finance.yahoo.com/v8/finance/chart/SPY"
        response = http.get(
            url,
            params={"range": "1d", "interval": "1m"},
            headers={"User-Agent": "gap-scanner/1.0"},
            timeout=10,
        )
        response.raise_for_status()
        result = ((response.json().get("chart") or {}).get("result") or [None])[0]
        timestamps = result.get("timestamp") if isinstance(result, dict) else None
        if not timestamps:
            return None
        last_bar = dt.datetime.fromtimestamp(timestamps[-1], ET)
        return last_bar.date() == now_et.date() and last_bar.time() >= dt.time(9, 30)
    except Exception:
        return None


def _epoch(date: dt.date) -> int:
    return int(dt.datetime.combine(date, dt.time(), tzinfo=ET).timestamp())


def _request(symbol: str, start: dt.date, end: dt.date, http=requests) -> tuple[list[dict], str | None]:
    global _last_request_at
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{quote(symbol.replace('.', '-'))}"
    params = {"period1": _epoch(start), "period2": _epoch(end + dt.timedelta(days=1)), "interval": "1d"}
    error = None
    for attempt in range(3):
        delay = 0.4 - (time.monotonic() - _last_request_at)
        if delay > 0:
            time.sleep(delay)
        try:
            _last_request_at = time.monotonic()
            response = http.get(url, params=params, headers={"User-Agent": "gap-scanner/1.0"}, timeout=30)
            if response.status_code == 429 or response.status_code >= 500:
                error = f"Yahoo HTTP {response.status_code} for {symbol}"
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                return [], error
            response.raise_for_status()
            result = ((response.json().get("chart") or {}).get("result") or [None])[0]
            if not result:
                return [], f"Yahoo returned no chart data for {symbol}"
            timestamps = result.get("timestamp") or []
            quote_data = (((result.get("indicators") or {}).get("quote") or [{}])[0])
            bars = []
            for i, stamp in enumerate(timestamps):
                try:
                    values = [quote_data[name][i] for name in ("open", "high", "low", "close")]
                    volume = quote_data.get("volume", [None] * len(timestamps))[i]
                except (IndexError, KeyError):
                    continue
                if any(value is None for value in values):
                    continue
                bars.append({"date": dt.datetime.fromtimestamp(stamp, ET).date().isoformat(),
                             "open": values[0], "high": values[1], "low": values[2],
                             "close": values[3], "volume": volume})
            return sorted(bars, key=lambda bar: bar["date"]), None
        except (requests.RequestException, ValueError) as exc:
            error = f"Yahoo request failed for {symbol}: {exc}"
            if attempt < 2:
                time.sleep(2 ** attempt)
    return [], error


def fetch_bars(symbol: str, start: str, end: str, home: str | Path, http=requests) -> tuple[list[dict], str | None]:
    """Return cached plus newly fetched bars for the inclusive date range."""
    cache_dir = Path(home) / "data" / "yahoo"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{symbol}.json"
    cached: list[dict] = []
    if cache_path.is_file():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return [], f"Cannot read Yahoo cache for {symbol}: {exc}"
    requested_start, requested_end = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    fetch_start = requested_start
    if cached:
        fetch_start = max(requested_start, dt.date.fromisoformat(max(bar["date"] for bar in cached)) + dt.timedelta(days=1))
    new_bars: list[dict] = []
    if fetch_start <= requested_end:
        new_bars, error = _request(symbol, fetch_start, requested_end, http=http)
        if error:
            return [bar for bar in cached if start <= bar["date"] <= end], error
    merged = {bar["date"]: bar for bar in cached}
    merged.update({bar["date"]: bar for bar in new_bars})
    all_bars = sorted(merged.values(), key=lambda bar: bar["date"])
    if new_bars:
        temporary = cache_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(all_bars, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(cache_path)
    return [bar for bar in all_bars if start <= bar["date"] <= end], None
