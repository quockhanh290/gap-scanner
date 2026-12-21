"""Persistent paper book for opening gap-down entries."""

import json
from pathlib import Path

from . import calendar
from .reasons import validate


def _entries(book):
    return book.setdefault("entries", []) if isinstance(book, dict) else book


def _save(path: Path, book) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(book, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def exits_due(book, today) -> list:
    entries = book.get("entries", []) if isinstance(book, dict) else (book or [])
    today = today.isoformat() if hasattr(today, "isoformat") else today
    due = [
        {"id": entry["id"], "symbol": entry["symbol"], "date": entry["date"],
         "entry": entry["entry"], "picked": entry["picked"],
         "B_status": entry["B"]["status"]}
        for entry in entries
        if calendar.nth_session_after(entry["date"], 5) == today
    ]
    return sorted(due, key=lambda entry: (not entry["picked"], entry["symbol"]))


def record_entries(home, open_result):
    path = Path(home) / "reports" / "paper_open_book.json"
    if path.is_file():
        try:
            book = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise ValueError("paper_open_book.json is not valid JSON")
    else:
        book = {"entries": []}
    entries = _entries(book)
    existing = {entry.get("id") for entry in entries}
    for hit in open_result.get("hits", []):
        entry_id = f"{open_result['date']}-{hit['symbol']}"
        if entry_id in existing:
            continue
        entry, previous = hit["open"], hit["prev_close"]
        entries.append({"id": entry_id, "symbol": hit["symbol"], "date": open_result["date"],
                        "entry": entry, "prev_close": previous, "picked": False, "reason": None,
                        "A": {"status": "open"},
                        "B": {"status": "open", "tp": round(previous, 2),
                              "sl": round(entry * 0.90, 2)}})
        existing.add(entry_id)
    entries.sort(key=lambda item: (item["date"], item["symbol"]))
    _save(path, book)
    return book


def _closed(entry, date, price, reason, fee):
    return {"status": "closed", "exit_date": date, "exit_price": price, "reason": reason,
            "net_pct": round((price / entry["entry"] - 1 - 2 * fee) * 100, 4)}


def settle(entry, day0_minutes, later_days, fee=0.0015) -> dict:
    days = sorted((bar for bar in later_days if bar.get("date", "") > entry["date"]),
                  key=lambda bar: bar["date"])
    a = (_closed(entry, days[4]["date"], days[4]["close"], "time", fee)
         if len(days) >= 5 else {"status": "open"})
    if day0_minutes is None:
        return {"A": a, "B": {"status": "open", "note": "no_day0_minutes"}}
    tp, sl = entry["B"]["tp"], entry["B"]["sl"]
    for bar in sorted(day0_minutes, key=lambda item: item["time"]):
        if bar["low"] <= sl:
            return {"A": a, "B": _closed(entry, entry["date"], sl, "sl_d0", fee)}
        if bar["high"] >= tp:
            return {"A": a, "B": _closed(entry, entry["date"], tp, "tp_d0", fee)}
    for bar in days[:5]:
        if bar["open"] <= sl:
            b = _closed(entry, bar["date"], bar["open"], "sl_gap", fee)
        elif bar["open"] >= tp:
            b = _closed(entry, bar["date"], bar["open"], "tp_gap", fee)
        elif bar["low"] <= sl:
            b = _closed(entry, bar["date"], sl, "sl", fee)
        elif bar["high"] >= tp:
            b = _closed(entry, bar["date"], tp, "tp", fee)
        else:
            continue
        return {"A": a, "B": b}
    b = (_closed(entry, days[4]["date"], days[4]["close"], "time", fee)
         if len(days) >= 5 else {"status": "open"})
    return {"A": a, "B": b}


def update_book(book, minutes_by_id, daily_by_symbol, reasons, picks):
    for entry in _entries(book):
        if entry["id"] in reasons:
            entry["reason"] = reasons[entry["id"]]
        if entry["id"] in picks:
            entry["picked"] = True
        if entry["A"].get("status") != "open" and entry["B"].get("status") != "open":
            continue
        bars = sorted(daily_by_symbol.get(entry["symbol"], []), key=lambda bar: bar["date"])
        result = settle(entry, minutes_by_id.get(entry["id"]),
                        [bar for bar in bars if bar["date"] > entry["date"]])
        for variant in ("A", "B"):
            if entry[variant].get("status") == "open":
                entry[variant] = result[variant]
    return book


def settle_from_disk(home, today, minute_fetch, daily_fetch):
    home, path = Path(home), Path(home) / "reports" / "paper_open_book.json"
    if not path.is_file():
        return {"entries": []}
    book = json.loads(path.read_text(encoding="utf-8"))
    entries = _entries(book)
    symbols = {entry["symbol"] for entry in entries
               if entry["A"].get("status") == "open" or entry["B"].get("status") == "open"}
    daily = {symbol: daily_fetch(symbol) for symbol in symbols}
    minutes = {}
    for entry in entries:
        if entry["B"].get("status") == "open":
            minutes[entry["id"]] = minute_fetch(entry["symbol"], entry["date"])
    reason_map = {}
    for file in sorted((home / "inbox" / "reasons").glob("*.json")):
        try:
            obj = json.loads(file.read_text(encoding="utf-8"))
            if validate(obj)[0]:
                reason_map[obj["id"]] = obj
        except (OSError, json.JSONDecodeError):
            continue
    picks = set()
    for file in sorted((home / "inbox" / "picks").glob("*.json")):
        try:
            obj = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(obj.get("ids"), list):
                picks.update(value for value in obj["ids"] if isinstance(value, str))
        except (OSError, json.JSONDecodeError, AttributeError):
            continue
    update_book(book, minutes, daily, reason_map, picks)
    _save(path, book)
    return book
