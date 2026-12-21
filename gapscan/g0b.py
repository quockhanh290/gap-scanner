"""Deterministic rebuilding of the G0b paper book."""

import math

from .sessions import nth_session_after


def rebuild_book(
    bars_by_sym: dict[str, list[dict]], sessions: list[str], start: str, end: str,
    hold: int = 20, min_gap: float = 0.03, min_price: float = 10.0,
    fee: float = 0.003, cohort_usd: float = 500.0,
) -> dict:
    session_set = set(sessions)
    date_index = {date: i for i, date in enumerate(sessions)}
    maps = {symbol: {bar["date"]: bar for bar in bars} for symbol, bars in bars_by_sym.items()}
    entries_by_date: dict[str, int] = {}
    positions: list[dict] = []
    for date in sessions:
        if date < start or date > end:
            continue
        session_i = date_index[date]
        if session_i == 0:
            continue
        previous_date = sessions[session_i - 1]
        candidates: list[tuple[str, dict]] = []
        for symbol in sorted(maps):
            current = maps[symbol].get(date)
            previous = maps[symbol].get(previous_date)
            if not current or not previous or not previous.get("close"):
                continue
            gap = current["open"] / previous["close"] - 1
            if gap >= min_gap and current["close"] >= min_price:
                candidates.append((symbol, current))
        if not candidates:
            continue
        entries_by_date[date] = len(candidates)
        usd_per_name = cohort_usd / len(candidates)
        for symbol, current in candidates:
            entry_close = current["close"]
            positions.append({
                "symbol": symbol,
                "entry_date": date,
                "entry_close": entry_close,
                "shares": math.floor(usd_per_name / entry_close),
                "usd_per_name": usd_per_name,
            })

    opened, closed = [], []
    end_i = max((i for i, date in enumerate(sessions) if date <= end), default=-1)
    for position in positions:
        entry_date = position["entry_date"]
        exit_date = nth_session_after(sessions, entry_date, hold)
        if exit_date is not None and exit_date <= end:
            exit_bar = maps[position["symbol"]].get(exit_date)
            if exit_bar:
                closed.append({
                    **position,
                    "exit_date": exit_date,
                    "exit_close": exit_bar["close"],
                    "net_pct": exit_bar["close"] / position["entry_close"] - 1 - fee,
                })
                continue
        held = min(hold, max(0, end_i - date_index[entry_date]))
        open_position = {**position, "sessions_held": held}
        if exit_date is not None and exit_date <= end:
            open_position["note"] = "no_bar_at_exit"
        opened.append(open_position)
    key = lambda position: (position["entry_date"], position["symbol"])
    return {
        "open": sorted(opened, key=key),
        "closed": sorted(closed, key=key),
        "as_of": end,
        "entries_by_date": entries_by_date,
    }

