"""X2G1 feature calculation and close screen."""

import statistics

from .sessions import sessions_from_bars


def event_features(bars: list[dict], i: int) -> dict | None:
    if i < 1 or i >= len(bars):
        return None
    prev, cur = bars[i - 1], bars[i]
    prev_close = prev.get("close")
    if not prev_close:
        return None
    open_, close = cur["open"], cur["close"]
    gap_pct = (open_ / prev_close - 1) * 100
    gap_filled_pct = (close - open_) / abs(open_ - prev_close) * 100 if open_ != prev_close else 0.0
    spread = cur["high"] - cur["low"]
    close_position = (close - cur["low"]) / spread if spread else 0.5
    volumes = [bar.get("volume") for bar in bars[max(0, i - 10):i]]
    nonzero = [volume for volume in volumes if volume]
    avg_volume = statistics.mean(nonzero) if nonzero else None
    volume = cur.get("volume")
    rel_volume = volume / avg_volume if avg_volume and volume else None
    distance = None
    if i >= 30:
        high60 = max(bar["high"] for bar in bars[max(0, i - 60):i])
        distance = (prev_close / high60 - 1) * 100 if high60 else None
    return {
        "gap_pct": gap_pct,
        "gap_filled_pct": gap_filled_pct,
        "close_position": close_position,
        "rel_volume": rel_volume,
        "distance_from_high60_pct": distance,
        "close": close,
    }


def _gates(ev: dict) -> list[bool]:
    return [
        ev.get("close", 0) >= 10,
        -10.0 <= round(ev["gap_pct"], 2) <= -3.0,
        ev["gap_filled_pct"] >= 30.0,
        ev["close_position"] >= 0.6,
        ev["rel_volume"] is not None and ev["rel_volume"] <= 1.5,
        ev["distance_from_high60_pct"] is not None and ev["distance_from_high60_pct"] <= -10.0,
    ]


def x2g1_signal(ev: dict) -> bool:
    return all(_gates(ev))


def g1_blocked(spy_bars: list[dict], date: str) -> bool:
    index_by_date = {bar["date"]: i for i, bar in enumerate(spy_bars)}
    if date not in index_by_date:
        raise ValueError(f"{date} is not present in SPY bars")
    j = index_by_date[date]
    if j < 200:
        return False
    closes = [bar["close"] for bar in spy_bars]
    return closes[j] < statistics.mean(closes[j - 199:j + 1]) and closes[j] / closes[j - 20] - 1 < -0.08


def screen_session(bars_by_sym: dict[str, list[dict]], date: str, spy_bars: list[dict]) -> dict:
    sessions = sessions_from_bars(spy_bars)
    try:
        position = sessions.index(date)
    except ValueError as exc:
        raise ValueError(f"{date} is not a SPY session") from exc
    previous_session = sessions[position - 1] if position else None
    passed, near, skipped = [], [], []
    checked = 0
    for symbol in sorted(bars_by_sym):
        bars = bars_by_sym[symbol]
        by_date = {bar["date"]: i for i, bar in enumerate(bars)}
        i = by_date.get(date)
        if i is None:
            continue
        if previous_session is None or i < 1 or bars[i - 1]["date"] != previous_session:
            skipped.append(symbol)
            continue
        features = event_features(bars, i)
        if features is None:
            continue
        checked += 1
        event = {
            "symbol": symbol,
            "close": bars[i]["close"],
            "prev_close": bars[i - 1]["close"],
            **{key: features[key] for key in (
                "gap_pct", "gap_filled_pct", "close_position", "rel_volume", "distance_from_high60_pct"
            )},
        }
        gates = _gates(event)
        if all(gates):
            passed.append(event)
        elif gates.count(False) == 1:
            near.append(event)
    passed.sort(key=lambda event: (-event["gap_filled_pct"], event["symbol"]))
    near.sort(key=lambda event: (-event["gap_filled_pct"], event["symbol"]))
    blocked = g1_blocked(spy_bars, date)
    return {
        "date": date,
        "g1_blocked": blocked,
        "passed": passed,
        "top3": [] if blocked else passed[:3],
        "near": near,
        "checked": checked,
        "skipped_no_prev": skipped,
    }

