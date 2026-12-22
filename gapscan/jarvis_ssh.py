"""Constrained SSH command dispatcher for Jarvis."""

import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from zoneinfo import ZoneInfo

from .config import load_config
from . import reasons


ET = ZoneInfo("America/New_York")
SYMBOL = re.compile(r"^[A-Z][A-Z.]{0,5}$")
REASON_ID = re.compile(r"^(\d{4}-\d{2}-\d{2})-([A-Z][A-Z.]{0,5})$")
MAX_STDIN = 65536
ORDER_TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$")


def _result(status: str, **values) -> tuple[int, dict]:
    value = {"status": status, **values}
    return (0 if status == "ok" else 2 if status in {"invalid", "forbidden"} else 1), value


def _code_for(value: dict) -> int:
    status = value.get("status") if isinstance(value, dict) else None
    return 0 if status == "ok" else 2 if status in {"invalid", "forbidden"} else 1


def _read_json(stdin_bytes: bytes):
    if len(stdin_bytes) > MAX_STDIN:
        raise ValueError("input exceeds 65536 bytes")
    try:
        text = stdin_bytes.decode("utf-8")
        return json.loads(text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("invalid JSON") from exc


def _valid_date(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _valid_reason_id(value) -> bool:
    if not isinstance(value, str):
        return False
    match = REASON_ID.fullmatch(value)
    return bool(match and _valid_date(match.group(1)))


def _number(value, *, positive: bool) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if not math.isfinite(value):
        return False
    return value > 0 if positive else value >= 0


def _atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(value, handle, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def _reason(stdin_bytes: bytes, home: Path, now_et: dt.datetime) -> tuple[int, dict]:
    try:
        payload = _read_json(stdin_bytes)
    except ValueError:
        return _result("invalid")

    items = payload if isinstance(payload, list) else [payload]
    if not items or len(items) > 20 or not isinstance(payload, (dict, list)):
        return _result("invalid")

    errors = []
    for index, item in enumerate(items):
        valid, error = reasons.validate(item)
        if not valid:
            errors.append({"index": index, "error": error})
        elif not _valid_reason_id(item.get("id")):
            errors.append({"index": index, "error": "invalid id"})
    if errors:
        return _result("invalid", errors=errors)

    try:
        directory = home / "inbox" / "reasons"
        received = now_et.isoformat()
        for item in items:
            stored = {**item, "received_et": received}
            _atomic_json(directory / f"{item['id']}.json", stored)
    except OSError as exc:
        return _result("error", error=str(exc) or type(exc).__name__)
    return _result("ok", written=[item["id"] for item in items])


def _normalise_fill(fill):
    if not isinstance(fill, dict):
        return None, "fill must be an object"
    if not _valid_date(fill.get("date")):
        return None, "invalid date"
    symbol = fill.get("symbol")
    if not isinstance(symbol, str) or not SYMBOL.fullmatch(symbol):
        return None, "invalid symbol"
    side = fill.get("side")
    if not isinstance(side, str) or side.lower() not in {"buy", "sell"}:
        return None, "invalid side"
    if not _number(fill.get("qty"), positive=True):
        return None, "invalid qty"
    if not _number(fill.get("price"), positive=True):
        return None, "invalid price"
    if "fee" in fill and not _number(fill["fee"], positive=False):
        return None, "invalid fee"
    if "order_time" in fill:
        order_time = fill["order_time"]
        if not isinstance(order_time, str) or not ORDER_TIME.fullmatch(order_time):
            return None, "invalid order_time"

    normalised = {
        "date": fill["date"],
        "symbol": symbol,
        "side": side.title(),
        "qty": fill["qty"],
        "price": fill["price"],
    }
    if "fee" in fill:
        normalised["fee"] = fill["fee"]
    if "order_time" in fill:
        normalised["order_time"] = fill["order_time"]
    return normalised, None


def _picks(stdin_bytes: bytes, home: Path) -> tuple[int, dict]:
    try:
        payload = _read_json(stdin_bytes)
    except ValueError:
        return _result("invalid")
    if not isinstance(payload, dict) or not isinstance(payload.get("fills"), list):
        return _result("invalid")
    fills = payload["fills"]
    if not 1 <= len(fills) <= 50:
        return _result("invalid")

    normalised = []
    errors = []
    for index, fill in enumerate(fills):
        value, error = _normalise_fill(fill)
        if error is not None:
            errors.append({"index": index, "error": error})
        else:
            normalised.append(value)
    if errors:
        return _result("invalid", errors=errors)

    by_date = {}
    for fill in normalised:
        by_date.setdefault(fill["date"], []).append(fill)

    try:
        directory = home / "inbox" / "picks"
        for date in sorted(by_date):
            path = directory / f"{date}.json"
            if path.is_file():
                existing = json.loads(path.read_text(encoding="utf-8"))
                existing_ids = existing.get("ids", [])
                existing_fills = existing.get("fills", [])
            else:
                existing_ids, existing_fills = [], []
            new_fills = list(existing_fills)
            for fill in by_date[date]:
                if fill not in new_fills:
                    new_fills.append(fill)
            buy_ids = {
                f"{date}-{fill['symbol']}" for fill in by_date[date] if fill["side"] == "Buy"
            }
            stored = {"date": date, "ids": sorted(set(existing_ids) | buy_ids), "fills": new_fills}
            _atomic_json(path, stored)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        return _result("error", error=str(exc) or type(exc).__name__)
    return _result("ok", dates=sorted(by_date))


def _book(home: Path) -> tuple[int, dict]:
    reports = home / "reports"
    book_path = reports / "paper_open_book.json"
    try:
        if book_path.is_file():
            book = json.loads(book_path.read_text(encoding="utf-8"))
            entries = book.get("entries", []) if isinstance(book, dict) else book
            unmatched = book.get("unmatched_sells", []) if isinstance(book, dict) else []
            if not isinstance(entries, list):
                raise ValueError("paper_open_book.json entries must be a list")
        else:
            entries, unmatched = [], []
        close_path = reports / ".gapscan_last_close"
        last_close = close_path.read_text(encoding="utf-8").strip() if close_path.is_file() else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        return _result("error", error=str(exc) or type(exc).__name__)
    return _result("ok", entries=entries, last_close=last_close, unmatched_sells=unmatched)


def dispatch(role: str, command: str, stdin_bytes: bytes, cfg, news_fn=None, now_et=None) -> tuple[int, dict]:
    """Validate and run one command from a forced SSH key."""
    if role not in {"read", "write"}:
        return _result("invalid")
    tokens = command.split()
    if not tokens or tokens[0] not in {"ping", "news", "reason", "picks", "book"}:
        return _result("invalid")
    expected = {"ping": 1, "news": 3, "reason": 1, "picks": 1, "book": 1}
    if len(tokens) != expected[tokens[0]]:
        return _result("invalid")

    name = tokens[0]
    allowed = {"ping": {"read", "write"}, "news": {"read"}, "reason": {"write"},
               "picks": {"write"}, "book": {"read"}}
    if role not in allowed[name]:
        return _result("forbidden")
    current = now_et or dt.datetime.now(ET)

    if name == "ping":
        return _result("ok", role=role, et=current.isoformat())
    if name == "book":
        return _book(Path(cfg.home))
    if name == "news":
        symbol, level = tokens[1:]
        if not SYMBOL.fullmatch(symbol) or level not in {"body", "back3d"}:
            return _result("invalid")
        if news_fn is None:
            from . import more_news

            news_fn = more_news.run_more_news
        value = news_fn(cfg, symbol, level)
        return _code_for(value), value
    if name == "reason":
        return _reason(stdin_bytes, Path(cfg.home), current)
    return _picks(stdin_bytes, Path(cfg.home))


def main() -> None:
    role = sys.argv[1] if len(sys.argv) > 1 else ""
    command = os.environ.get("SSH_ORIGINAL_COMMAND", "")
    tokens = command.split()
    stdin_bytes = sys.stdin.buffer.read(MAX_STDIN + 1) if tokens in (["reason"], ["picks"]) else b""
    code, result = dispatch(role, command, stdin_bytes, load_config())
    print(json.dumps(result, sort_keys=True))
    sys.exit(code)


if __name__ == "__main__":
    main()
