"""Read-only IBKR pre-market watchlist runtime."""

import argparse
import datetime as dt
import json
import logging
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from ib_async import IB, Stock

from . import calendar, news, orders, paper_open, premarket, yahoo
from .config import load_config
from .notify import send, unsent_count
from .universe import load_universe

ET = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
LOG = logging.getLogger(__name__)


def _previous_session(day: dt.date) -> dt.date:
    day -= dt.timedelta(days=1)
    while not calendar.is_session_day(day):
        day -= dt.timedelta(days=1)
    return day


def _contracts(ib, symbols, home: Path) -> dict:
    cache_path = home / "data" / "contracts.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        conids = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
    except (OSError, json.JSONDecodeError):
        conids = {}
    contracts = {}
    for offset in range(0, len(symbols), 100):
        uncached = []
        for symbol in symbols[offset:offset + 100]:
            contract = Stock(symbol, "SMART", "USD")
            if conids.get(symbol):
                contract.conId = int(conids[symbol])
                contracts[symbol] = contract
            else:
                uncached.append(contract)
        for contract in (ib.qualifyContracts(*uncached) if uncached else []):
            if contract is None:
                continue
            contracts[contract.symbol] = contract
            conids[contract.symbol] = contract.conId
    cache_path.write_text(json.dumps(conids, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return contracts


def _last(ticker):
    value = getattr(ticker, "last", None)
    if value is None or value != value or value <= 0:
        value = ticker.marketPrice()
    return value


def _date_string(value):
    if isinstance(value, (dt.date, dt.datetime)):
        return value.date().isoformat() if isinstance(value, dt.datetime) else value.isoformat()
    return str(value) if value is not None else None


def _error(cfg, now_et, exc, exits_today=None):
    message = str(exc) or type(exc).__name__
    LOG.error("Pre-market scan failed: %s", message)
    body = message
    if exits_today:
        reminder = premarket.render(
            {"market": "unavailable", "breadth": 0, "items": [],
             "exits_today": exits_today},
            "0900",
        ).splitlines()
        body += "\n" + "\n".join(reminder[1:-1])
    try:
        send(cfg, "error", "Pre-market scan failed", body, now_et)
    except Exception as notify_exc:
        LOG.exception("Failed to report pre-market scan error: %s", notify_exc)
    return {"status": "error", "date": now_et.date().isoformat(), "error": message}


def run_premarket(cfg, mode, now_et=None, ib_factory=IB, yahoo_daily=None,
                  yahoo_pm_dollar_volume=yahoo.pm_dollar_volume,
                  consensus_fn=yahoo.consensus, sleep=None,
                  clock=None) -> dict:
    supplied_now = now_et is not None
    now_et = (now_et or dt.datetime.now(ET)).astimezone(ET)
    if clock is None:
        clock = (lambda: now_et) if supplied_now else (lambda: dt.datetime.now(ET))
    windows = {"0900": (dt.time(8, 55), dt.time(9, 20)),
               "0925": (dt.time(9, 20), dt.time(9, 29))}
    if mode not in windows:
        raise ValueError("mode must be 0900 or 0925")
    start, end = windows[mode]
    if not start <= now_et.time() <= end:
        raise RuntimeError(f"Pre-market {mode} run is allowed only from {start:%H:%M} through {end:%H:%M} ET")
    today = now_et.date().isoformat()
    if not calendar.is_session_day(today):
        return {"status": "not_session", "date": today}
    if yahoo_daily is None:
        def yahoo_daily(symbol):
            yesterday = now_et.date() - dt.timedelta(days=1)
            start_day = now_et.date() - dt.timedelta(days=120)
            return yahoo.fetch_bars(symbol, start_day.isoformat(), yesterday.isoformat(), cfg.home)[0]
    ib = None
    exits_today = []
    try:
        if mode == "0900":
            book_path = Path(cfg.home) / "reports" / "paper_open_book.json"
            book = (json.loads(book_path.read_text(encoding="utf-8"))
                    if book_path.is_file() else [])
            exits_today = paper_open.exits_due(book, today)
        universe = load_universe(Path(cfg.home) / "universe_2025_2026.txt")
        symbols = list(dict.fromkeys([*universe, "SPY"]))
        ib = ib_factory()
        ib.connect(cfg.ib_host, cfg.ib_port, clientId=cfg.ib_client_id, readonly=True)
        wait = sleep if sleep is not None else ib.sleep
        ib.reqMarketDataType(1)
        contracts = _contracts(ib, symbols, Path(cfg.home))
        snaps = {}
        ordered = [contracts[symbol] for symbol in symbols if symbol in contracts]
        for offset in range(0, len(ordered), 50):
            batch = ordered[offset:offset + 50]
            for ticker in ib.reqTickers(*batch):
                symbol = ticker.contract.symbol
                snaps[symbol] = {"last": _last(ticker), "bid": getattr(ticker, "bid", None),
                                 "ask": getattr(ticker, "ask", None),
                                 "prev_close": getattr(ticker, "close", None),
                                 "last_trade": getattr(ticker, "lastTimestamp", None)}
            if offset + 50 < len(ordered):
                wait(1.5)
        watchlist = premarket.build_watchlist(snaps, universe, now_et)
        if mode == "0900":
            watchlist["exits_today"] = exits_today
        if watchlist["spy_pm_gap_pct"] is None:
            return _error(cfg, now_et, "no pre-market trading seen", exits_today)
        enriched = []
        watchlist["skipped_for_time"] = []
        previous = _previous_session(now_et.date())
        since = dt.datetime.combine(previous, dt.time(16), tzinfo=ET).astimezone(UTC)
        before = now_et.astimezone(UTC)
        cutoff = dt.datetime.combine(now_et.date(), dt.time(9, 28), tzinfo=ET)
        pending = watchlist["items"][:premarket.TOP_N]
        watchlist["not_shown"] = watchlist["items"][premarket.TOP_N:]
        for index, item in enumerate(pending):
            if clock().astimezone(ET) >= cutoff:
                watchlist["skipped_for_time"] = [value["symbol"] for value in pending[index:]]
                break
            contract = contracts[item["symbol"]]
            stream = ib.reqMktData(contract, "165,236,456", False, False)
            wait(3)
            dividends = getattr(stream, "dividends", None)
            ext = {"high13": getattr(stream, "high13week", None),
                   "low13": getattr(stream, "low13week", None),
                   "high26": getattr(stream, "high26week", None),
                   "low26": getattr(stream, "low26week", None),
                   "high52": getattr(stream, "high52week", None),
                   "low52": getattr(stream, "low52week", None),
                   "halted": getattr(stream, "halted", None),
                   "ex_div_date": _date_string(getattr(dividends, "nextDate", None)),
                   "ex_div_amount": getattr(dividends, "nextAmount", None)}
            ib.cancelMktData(contract)
            value = premarket.enrich(item, ext, yahoo_daily(item["symbol"]),
                                     yahoo_pm_dollar_volume(item["symbol"], today), today,
                                     consensus=consensus_fn(item["symbol"]))
            value["headlines"] = news.fetch(ib, contract.conId, since, before, n=20)
            if mode == "0925":
                value["order"] = orders.suggest_order(value["pm_last"], value["prev_close"], today,
                                                       cfg.account_usd, cfg.alloc, cfg.stop_frac)
            enriched.append(value)
        watchlist["items"] = enriched
        watchlist["status"] = "ok"
        reports = Path(cfg.home) / "reports"
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"premarket_{today}_{mode}.json").write_text(
            json.dumps(watchlist, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        send(cfg, "watchlist", f"Pre-market watchlist {mode}",
             premarket.render(watchlist, mode), now_et, payload=watchlist)
        return watchlist
    except Exception as exc:
        return _error(cfg, now_et, exc, exits_today)
    finally:
        if ib is not None:
            try:
                ib.disconnect()
            except Exception:
                pass


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("0900", "0925"))
    args = parser.parse_args()
    cfg = load_config()
    result = run_premarket(cfg, args.mode)
    if result.get("status") == "error" or unsent_count(cfg) > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
