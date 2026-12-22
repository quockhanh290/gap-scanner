"""Persistent paper book for opening gap-down entries."""

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from . import calendar
from .reasons import validate


ET = ZoneInfo("America/New_York")
POSITION_USD = 7500.0
FINAL_FILL_VERDICTS = {"sure", "touch_only", "no_fill"}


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


def record_entries(home, open_result, alert_at=None, capacity=None):
    path = Path(home) / "reports" / "paper_open_book.json"
    if path.is_file():
        try:
            book = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise ValueError("paper_open_book.json is not valid JSON")
    else:
        book = {"entries": []}
    entries = _entries(book)
    by_id = {entry.get("id"): entry for entry in entries}
    hit_ids = {f"{open_result['date']}-{hit['symbol']}"
               for hit in open_result.get("hits", [])}
    occupied = sum(
        entry.get("B", {}).get("status") == "open"
        and entry.get("slot") != "full"
        and entry.get("id") not in hit_ids
        for entry in entries
    )
    for hit in open_result.get("hits", []):
        entry_id = f"{open_result['date']}-{hit['symbol']}"
        if entry_id in by_id:
            existing_entry = by_id[entry_id]
            if (capacity is not None and existing_entry.get("slot") == "in"
                    and existing_entry.get("B", {}).get("status") == "open"):
                occupied += 1
            continue
        entry, previous = hit["open"], hit["prev_close"]
        added = {"id": entry_id, "symbol": hit["symbol"], "date": open_result["date"],
                 "entry": entry, "prev_close": previous, "picked": False, "reason": None,
                 "A": {"status": "open"},
                 "B": {"status": "open", "tp": round(previous, 2),
                       "sl": round(entry * 0.90, 2)}}
        if alert_at is not None:
            added["fill"] = {"alert_at": alert_at.isoformat()}
        if capacity is not None:
            added["slot"] = "in" if occupied < capacity else "full"
            if added["slot"] == "in":
                occupied += 1
        entries.append(added)
        by_id[entry_id] = added
    entries.sort(key=lambda item: (item["date"], item["symbol"]))
    _save(path, book)
    return book


def _closed(entry, date, price, reason, fee, position_usd=POSITION_USD):
    net_pct = round((price / entry["entry"] - 1 - 2 * fee) * 100, 4)
    return {"status": "closed", "exit_date": date, "exit_price": price, "reason": reason,
            "net_pct": net_pct, "net_usd": round(position_usd * net_pct / 100, 2)}


def _fill_result(entry, minute_bars):
    fill = entry.get("fill")
    alert_value = fill.get("alert_at") if isinstance(fill, dict) else None
    assumed = alert_value is None
    if assumed:
        alert_at = dt.datetime.combine(dt.date.fromisoformat(entry["date"]), dt.time(9, 36), ET)
    else:
        alert_at = dt.datetime.fromisoformat(alert_value)
        if alert_at.tzinfo is None:
            alert_at = alert_at.replace(tzinfo=ET)
        alert_at = alert_at.astimezone(ET)

    result = {"alert_at": alert_at.isoformat()}
    if assumed:
        result["alert_assumed"] = True

    cutoff = alert_at.replace(second=0, microsecond=0)
    if alert_at != cutoff:
        cutoff += dt.timedelta(minutes=1)
    first_touch, low_after_alert, verdict = _price_check(entry["entry"], minute_bars, cutoff)
    result.update(first_touch=first_touch, low_after_alert=low_after_alert, verdict=verdict)
    return result


def _price_check(entry_price, minute_bars, cutoff):
    if cutoff is None:
        return None, None, "unknown"
    eligible = []
    for bar in minute_bars or []:
        bar_time = bar["time"]
        if bar_time.tzinfo is None:
            bar_time = bar_time.replace(tzinfo=ET)
        else:
            bar_time = bar_time.astimezone(ET)
        if bar_time >= cutoff:
            eligible.append((bar_time, bar))
    eligible.sort(key=lambda item: item[0])

    if not eligible:
        return None, None, "unknown"
    low_after = min(bar["low"] for _, bar in eligible)
    first_touch = next((bar_time.strftime("%H:%M") for bar_time, bar in eligible
                        if bar["low"] <= entry_price), None)
    verdict = ("sure" if low_after < entry_price else
               "touch_only" if low_after == entry_price else "no_fill")
    return first_touch, low_after, verdict


def _real_result(entry, minute_bars, details):
    order_time = details["order_time"]
    previous = entry.get("real")
    if (isinstance(previous, dict) and previous.get("verdict") in FINAL_FILL_VERDICTS
            and previous.get("order_time") == order_time):
        first_touch = previous.get("first_touch")
        low_after_order = previous.get("low_after_order")
        verdict = previous["verdict"]
    else:
        cutoff = None
        if order_time is not None:
            parsed_time = dt.time.fromisoformat(order_time)
            cutoff = dt.datetime.combine(dt.date.fromisoformat(entry["date"]), parsed_time, ET)
            whole_minute = cutoff.replace(second=0, microsecond=0)
            cutoff = whole_minute if cutoff == whole_minute else whole_minute + dt.timedelta(minutes=1)
        first_touch, low_after_order, verdict = _price_check(entry["entry"], minute_bars, cutoff)
    price = details["price"]
    result = {"order_time": order_time, "price": price, "qty": details["qty"],
            "vs_entry_pct": round((price / entry["entry"] - 1) * 100, 4),
            "first_touch": first_touch, "low_after_order": low_after_order,
            "verdict": verdict}
    sold = details.get("sold")
    if sold is not None:
        sold_qty = sold["qty"]
        sold_price = sold["price_total"] / sold_qty
        if sold_qty > details["qty"]:
            realized_usd = realized_pct = None
            status = "oversold"
        else:
            realized_usd = round(
                sold_qty * (sold_price - price) - sold["fees"]
                - details["buy_fees"] * sold_qty / details["qty"],
                2,
            )
            realized_pct = round(realized_usd / (price * sold_qty) * 100, 4)
            status = "closed" if sold_qty == details["qty"] else "partial"
        result["sold"] = {
            "qty": sold_qty, "price": sold_price, "last_date": sold["last_date"],
            "status": status, "realized_usd": realized_usd,
            "realized_pct": realized_pct,
        }
    return result


def settle(entry, day0_minutes, later_days, fee=0.0015, position_usd=POSITION_USD) -> dict:
    days = sorted((bar for bar in later_days if bar.get("date", "") > entry["date"]),
                  key=lambda bar: bar["date"])
    a = (_closed(entry, days[4]["date"], days[4]["close"], "time", fee, position_usd)
         if len(days) >= 5 else {"status": "open"})
    if day0_minutes is None:
        return {"A": a, "B": {"status": "open", "note": "no_day0_minutes"}}
    tp, sl = entry["B"]["tp"], entry["B"]["sl"]
    for bar in sorted(day0_minutes, key=lambda item: item["time"]):
        if bar["low"] <= sl:
            return {"A": a, "B": _closed(entry, entry["date"], sl, "sl_d0", fee, position_usd)}
        if bar["high"] >= tp:
            return {"A": a, "B": _closed(entry, entry["date"], tp, "tp_d0", fee, position_usd)}
    for bar in days[:5]:
        if bar["open"] <= sl:
            b = _closed(entry, bar["date"], bar["open"], "sl_gap", fee, position_usd)
        elif bar["open"] >= tp:
            b = _closed(entry, bar["date"], bar["open"], "tp_gap", fee, position_usd)
        elif bar["low"] <= sl:
            b = _closed(entry, bar["date"], sl, "sl", fee, position_usd)
        elif bar["high"] >= tp:
            b = _closed(entry, bar["date"], tp, "tp", fee, position_usd)
        else:
            continue
        return {"A": a, "B": b}
    b = (_closed(entry, days[4]["date"], days[4]["close"], "time", fee, position_usd)
         if len(days) >= 5 else {"status": "open"})
    return {"A": a, "B": b}


def update_book(book, minutes_by_id, daily_by_symbol, reasons, picks, pick_details=None,
                position_usd=POSITION_USD):
    pick_details = pick_details or {}
    for entry in _entries(book):
        if entry["id"] in reasons:
            entry["reason"] = reasons[entry["id"]]
        if entry["id"] in picks:
            entry["picked"] = True
        if entry["id"] in pick_details:
            entry["real"] = _real_result(
                entry, minutes_by_id.get(entry["id"]), pick_details[entry["id"]]
            )
        else:
            entry.pop("real", None)
        fill = entry.get("fill")
        if not isinstance(fill, dict) or fill.get("verdict") not in FINAL_FILL_VERDICTS:
            entry["fill"] = _fill_result(entry, minutes_by_id.get(entry["id"]))
        if entry["A"].get("status") != "open" and entry["B"].get("status") != "open":
            for variant in ("A", "B"):
                for key in list(entry[variant]):
                    if key.startswith(("mark_", "unrealized_")):
                        del entry[variant][key]
            continue
        bars = sorted(daily_by_symbol.get(entry["symbol"], []), key=lambda bar: bar["date"])
        result = settle(entry, minutes_by_id.get(entry["id"]),
                        [bar for bar in bars if bar["date"] > entry["date"]],
                        position_usd=position_usd)
        for variant in ("A", "B"):
            if entry[variant].get("status") == "open":
                if result[variant].get("status") == "open":
                    entry[variant].update(result[variant])
                else:
                    entry[variant] = result[variant]
            if entry[variant].get("status") == "closed":
                for key in list(entry[variant]):
                    if key.startswith(("mark_", "unrealized_")):
                        del entry[variant][key]

        mark_bars = [bar for bar in bars if bar["date"] >= entry["date"]]
        if mark_bars:
            mark = mark_bars[-1]
            unrealized_pct = round((mark["close"] / entry["entry"] - 1 - 2 * 0.0015) * 100, 4)
            for variant in ("A", "B"):
                if entry[variant].get("status") == "open":
                    entry[variant].update(
                        mark_date=mark["date"], mark_close=mark["close"],
                        unrealized_pct=unrealized_pct,
                        unrealized_usd=round(position_usd * unrealized_pct / 100, 2),
                    )
    return book


def settle_from_disk(home, today, minute_fetch, daily_fetch, position_usd=POSITION_USD):
    home, path = Path(home), Path(home) / "reports" / "paper_open_book.json"
    if not path.is_file():
        return {"entries": []}
    book = json.loads(path.read_text(encoding="utf-8"))
    entries = _entries(book)
    symbols = {entry["symbol"] for entry in entries
               if entry["A"].get("status") == "open" or entry["B"].get("status") == "open"}
    daily = {symbol: daily_fetch(symbol) for symbol in symbols}
    reason_map = {}
    for file in sorted((home / "inbox" / "reasons").glob("*.json")):
        try:
            obj = json.loads(file.read_text(encoding="utf-8"))
            if validate(obj)[0]:
                reason_map[obj["id"]] = obj
        except (OSError, json.JSONDecodeError):
            continue
    picks, pick_details, sell_fills = set(), {}, []
    for file in sorted((home / "inbox" / "picks").glob("*.json")):
        try:
            obj = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(obj.get("ids"), list):
                picks.update(value for value in obj["ids"] if isinstance(value, str))
            for fill in obj.get("fills", []):
                if not isinstance(fill, dict):
                    continue
                side = str(fill.get("side", "")).lower()
                if side == "sell":
                    sell_fills.append(fill)
                    continue
                if side != "buy":
                    continue
                entry_id = f"{fill['date']}-{fill['symbol']}"
                qty, price = fill["qty"], fill["price"]
                detail = pick_details.setdefault(
                    entry_id, {"order_time": None, "price_total": 0.0, "qty": 0,
                               "buy_fees": 0.0}
                )
                detail["price_total"] += qty * price
                detail["qty"] += qty
                detail["buy_fees"] += fill.get("fee", 0.0)
                order_time = fill.get("order_time")
                if order_time is not None and (detail["order_time"] is None or
                                               dt.time.fromisoformat(order_time) <
                                               dt.time.fromisoformat(detail["order_time"])):
                    detail["order_time"] = order_time
        except (OSError, json.JSONDecodeError, AttributeError):
            continue
    entry_by_id = {entry["id"]: entry for entry in entries}
    bought_entries = [entry_by_id[entry_id] for entry_id in pick_details
                      if entry_id in entry_by_id]
    unmatched_sells = []
    for fill in sell_fills:
        candidates = [entry for entry in bought_entries
                      if entry["symbol"] == fill["symbol"] and entry["date"] <= fill["date"]]
        if not candidates:
            unmatched_sells.append({key: fill[key] for key in ("date", "symbol", "qty", "price")})
            continue
        matched = max(candidates, key=lambda entry: entry["date"])
        sold = pick_details[matched["id"]].setdefault(
            "sold", {"qty": 0, "price_total": 0.0, "fees": 0.0,
                     "last_date": fill["date"]}
        )
        sold["qty"] += fill["qty"]
        sold["price_total"] += fill["qty"] * fill["price"]
        sold["fees"] += fill.get("fee", 0.0)
        sold["last_date"] = max(sold["last_date"], fill["date"])
    book["unmatched_sells"] = unmatched_sells
    for detail in pick_details.values():
        detail["price"] = detail.pop("price_total") / detail["qty"]
    minutes = {}
    for entry in entries:
        fill = entry.get("fill")
        fill_is_final = isinstance(fill, dict) and fill.get("verdict") in FINAL_FILL_VERDICTS
        detail = pick_details.get(entry["id"])
        real = entry.get("real")
        real_needs_check = bool(
            detail and detail["order_time"] is not None and
            (not isinstance(real, dict) or real.get("verdict") not in FINAL_FILL_VERDICTS or
             real.get("order_time") != detail["order_time"])
        )
        if entry["B"].get("status") == "open" or not fill_is_final or real_needs_check:
            minutes[entry["id"]] = minute_fetch(entry["symbol"], entry["date"])
    update_book(book, minutes, daily, reason_map, picks, pick_details,
                position_usd=position_usd)
    _save(path, book)
    return book
