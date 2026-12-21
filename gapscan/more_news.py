"""Constrained on-demand IBKR news lookup for Jarvis."""

import argparse
import datetime as dt
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from ib_async import IB, Stock

from .config import load_config
from . import news

ET = ZoneInfo("America/New_York")
TOKYO = ZoneInfo("Asia/Tokyo")
UTC = dt.timezone.utc
SYMBOL = re.compile(r"^[A-Z][A-Z.]{0,5}$")


def blocked(now_et) -> str | None:
    now_et = now_et.astimezone(ET)
    now = now_et.time()
    windows = ((dt.time(9, 29), dt.time(9, 36)), (dt.time(9, 58), dt.time(10, 5)),
               (dt.time(10, 18), dt.time(12, 32)), (dt.time(13, 40), dt.time(16, 35)),
               (dt.time(17, 30), dt.time(17, 45)))
    if any(start <= now <= end for start, end in windows):
        return "Track 1 window"
    tokyo_end = dt.datetime.combine(now_et.date(), dt.time(16, 35), tzinfo=TOKYO).astimezone(ET)
    overnight_end = max(dt.time(3, 7), tokyo_end.time())
    if now >= dt.time(23, 18) or now <= overnight_end:
        return "Track 1 overnight window"
    return None


def _previous_session(day):
    from .calendar import is_session_day
    day -= dt.timedelta(days=1)
    while not is_session_day(day):
        day -= dt.timedelta(days=1)
    return day


def run_more_news(cfg, symbol, level, now_et=None, ib_factory=IB, state_dir=None) -> dict:
    if not SYMBOL.fullmatch(symbol or "") or level not in {"body", "back3d"}:
        return {"status": "invalid"}
    now_et = (now_et or dt.datetime.now(ET)).astimezone(ET)
    reason = blocked(now_et)
    if reason:
        return {"status": "blocked", "reason": reason}
    state = Path(state_dir or (Path(cfg.home) / "state"))
    state.mkdir(parents=True, exist_ok=True)
    count_path = state / f"more_news_{now_et.date().isoformat()}.count"
    try:
        count = int(count_path.read_text(encoding="utf-8").strip()) if count_path.is_file() else 0
    except (OSError, ValueError):
        count = 0
    if count >= 20:
        return {"status": "capped"}
    ib = None
    try:
        ib = ib_factory()
        ib.connect(cfg.ib_host, cfg.ib_port, clientId=cfg.more_news_client_id, readonly=True)
        contract = Stock(symbol, "SMART", "USD")
        qualified = ib.qualifyContracts(contract)
        contract = qualified[0] if qualified else contract
        before = now_et.astimezone(UTC)
        if level == "back3d":
            since = before - dt.timedelta(days=3)
            headlines = news.fetch(ib, contract.conId, since, before, n=50)
            bodies = []
        else:
            previous = _previous_session(now_et.date())
            since = dt.datetime.combine(previous, dt.time(16), tzinfo=ET).astimezone(UTC)
            headlines = news.fetch(ib, contract.conId, since, before, n=20)
            bodies = news.fetch_bodies(ib, headlines, limit=5)
        count_path.write_text(str(count + 1) + "\n", encoding="utf-8")
        return {"status": "ok", "symbol": symbol, "level": level,
                "headlines": headlines, "bodies": bodies}
    except Exception as exc:
        return {"status": "error", "symbol": symbol, "level": level,
                "error": str(exc) or type(exc).__name__}
    finally:
        if ib is not None:
            try:
                ib.disconnect()
            except Exception:
                pass


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("symbol")
    parser.add_argument("level")
    args = parser.parse_args()
    print(json.dumps(run_more_news(load_config(), args.symbol, args.level), sort_keys=True))


if __name__ == "__main__":
    main()
