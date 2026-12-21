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


def _raw(value):
    return value.get("raw") if isinstance(value, dict) else value


def pm_dollar_volume(symbol: str, today: str | dt.date, http=requests) -> float | None:
    """Sum pre-market one-minute dollar volume for an ET date."""
    try:
        day = dt.date.fromisoformat(today) if isinstance(today, str) else today
        url = f"https://query2.finance.yahoo.com/v8/finance/chart/{quote(symbol.replace('.', '-'))}"
        response = http.get(url, params={"range": "1d", "interval": "1m", "includePrePost": "true"},
                            headers={"User-Agent": "gap-scanner/1.0"}, timeout=20)
        response.raise_for_status()
        result = ((response.json().get("chart") or {}).get("result") or [None])[0]
        timestamps = result.get("timestamp") if isinstance(result, dict) else None
        data = (((result.get("indicators") or {}).get("quote") or [{}])[0]) if result else {}
        if not timestamps:
            return None
        closes, volumes = data.get("close") or [], data.get("volume") or []
        total = 0.0
        for index, stamp in enumerate(timestamps):
            when = dt.datetime.fromtimestamp(stamp, ET)
            if when.date() == day and dt.time(4) <= when.time() <= dt.time(9, 29):
                close, volume = closes[index], volumes[index]
                if close is not None and volume is not None:
                    total += close * volume
        return total
    except Exception:
        return None


def consensus(symbol: str, http=requests) -> dict | None:
    """Return Yahoo analyst consensus, or None when its unofficial API changes."""
    try:
        session = http.Session() if hasattr(http, "Session") else http
        headers = {"User-Agent": "Mozilla/5.0 gap-scanner/1.0"}
        cookie_response = session.get("https://fc.yahoo.com", headers=headers, timeout=10)
        cookie_response.raise_for_status()
        crumb_response = session.get("https://query1.finance.yahoo.com/v1/test/getcrumb",
                                     headers=headers, timeout=10)
        crumb_response.raise_for_status()
        crumb = crumb_response.text.strip()
        if not crumb:
            return None
        url = f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{quote(symbol.replace('.', '-'))}"
        response = session.get(url, params={"modules": "recommendationTrend,financialData", "crumb": crumb},
                               headers=headers, timeout=15)
        response.raise_for_status()
        result = (((response.json().get("quoteSummary") or {}).get("result") or [None])[0])
        if not isinstance(result, dict):
            return None
        financial = result.get("financialData") or {}
        trends = (result.get("recommendationTrend") or {}).get("trend") or []
        by_period = {row.get("period"): {key: row.get(key) for key in
                     ("strongBuy", "buy", "hold", "sell", "strongSell")} for row in trends}
        return {"key": _raw(financial.get("recommendationKey")),
                "mean": _raw(financial.get("recommendationMean")),
                "n": _raw(financial.get("numberOfAnalystOpinions")),
                "target_mean": _raw(financial.get("targetMeanPrice")),
                "now": by_period.get("0m", {}), "prev": by_period.get("-1m", {})}
    except Exception:
        return None


def minute_bars(symbol: str, date: str, http=requests) -> list[dict] | None:
    """Fetch regular-session one-minute Yahoo bars for paper settlement."""
    try:
        day = dt.date.fromisoformat(date)
        url = f"https://query2.finance.yahoo.com/v8/finance/chart/{quote(symbol.replace('.', '-'))}"
        response = http.get(url, params={"period1": _epoch(day), "period2": _epoch(day + dt.timedelta(days=1)),
                                         "interval": "1m", "includePrePost": "false"},
                            headers={"User-Agent": "gap-scanner/1.0"}, timeout=30)
        response.raise_for_status()
        result = ((response.json().get("chart") or {}).get("result") or [None])[0]
        if not result:
            return None
        timestamps = result.get("timestamp") or []
        data = (((result.get("indicators") or {}).get("quote") or [{}])[0])
        bars = []
        for index, stamp in enumerate(timestamps):
            when = dt.datetime.fromtimestamp(stamp, ET)
            if when.date() != day or not (dt.time(9, 30) <= when.time() <= dt.time(15, 59)):
                continue
            try:
                high, low, close = (data[key][index] for key in ("high", "low", "close"))
            except (KeyError, IndexError):
                continue
            if None not in (high, low, close):
                bars.append({"time": when, "high": high, "low": low, "close": close})
        return bars or None
    except Exception:
        return None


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
