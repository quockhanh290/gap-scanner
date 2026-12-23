"""Opening-gap scan using read-only IBKR market data."""

import argparse
import datetime as dt
import json
import logging
import math
from pathlib import Path
import sys
import time
from zoneinfo import ZoneInfo

from ib_async import IB, Stock

from .config import load_config
from .notify import send, unsent_count
from .orders import render_order, suggest_order
from .paper_open import record_entries
from .premarket import TOP_N
from .universe import load_universe
from .yahoo import spy_traded_today

ET = ZoneInfo("America/New_York")
LOG = logging.getLogger(__name__)


def _valid_last(value: object) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def evaluate_open(
    ticks: dict[str, dict], universe: list[str], now_et: dt.datetime,
    min_price: float = 10.0, down: float = -3.0, up: float = 3.0,
    min_coverage: float = 0.90,
) -> dict:
    if now_et.tzinfo is None:
        raise ValueError("now_et must be timezone-aware")
    now_et = now_et.astimezone(ET)
    fresh: dict[str, dict] = {}
    for symbol in universe:
        tick = ticks.get(symbol) or {}
        tick_time = tick.get("time")
        open_, previous = tick.get("open"), tick.get("prev_close")
        if tick_time is None or tick_time.tzinfo is None:
            continue
        tick_et = tick_time.astimezone(ET)
        numeric = all(isinstance(value, (int, float)) and math.isfinite(value) and value > 0
                      for value in (open_, previous))
        if tick_et.date() == now_et.date() and tick_et.time() >= dt.time(9, 30) and numeric:
            fresh[symbol] = tick
    universe_n = len(universe)
    fresh_n = len(fresh)
    coverage = fresh_n / universe_n if universe_n else 0.0
    if coverage < 0.05:
        status = "not_session"
    elif coverage < min_coverage:
        status = "incomplete"
    else:
        status = "ok"
    hits, up_hits = [], []
    for symbol, tick in fresh.items():
        previous, open_ = tick["prev_close"], tick["open"]
        last = tick.get("last")
        gap_pct = (open_ / previous - 1) * 100
        gap_filled_pct = ((last - open_) / (previous - open_) * 100
                          if _valid_last(last) and open_ != previous else None)
        item = {"symbol": symbol, "open": open_, "prev_close": previous,
                "last": last, "gap_pct": gap_pct, "gap_filled_pct": gap_filled_pct}
        if previous >= min_price and gap_pct <= down:
            hits.append(item)
        if previous >= min_price and gap_pct >= up:
            up_hits.append(item)
    hits.sort(key=lambda item: (item["gap_pct"], item["symbol"]))
    up_hits.sort(key=lambda item: (-item["gap_pct"], item["symbol"]))
    return {"status": status, "date": now_et.date().isoformat(), "coverage": coverage,
            "fresh": fresh_n, "universe_n": universe_n, "hits": hits, "up_hits": up_hits,
            "missing": [symbol for symbol in universe if symbol not in fresh]}


def _write_report(home: Path, result: dict) -> None:
    reports = home / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    stem = reports / f"open_{result['date']}"
    stem.with_suffix(".json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [f"# Opening gap scan — {result['date']}", "",
             f"Status: {result['status']}",
             f"Coverage: {result['fresh']}/{result['universe_n']} ({result['coverage']:.1%})", "",
             "## Gap-down hits", ""]
    lines.extend(
        f"- {item['symbol']}: {item['gap_pct']:.2f}% | fill "
        f"{item['gap_filled_pct']:.0f}%"
        if item["gap_filled_pct"] is not None
        else f"- {item['symbol']}: {item['gap_pct']:.2f}% | fill n/a"
        for item in result["hits"]
    )
    if not result["hits"]:
        lines.append("- None")
    lines.extend(["", "## Gap-up hits", ""])
    lines.extend(f"- {item['symbol']}: +{item['gap_pct']:.2f}%" for item in result["up_hits"])
    if not result["up_hits"]:
        lines.append("- None")
    stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _error_result(cfg, now_et: dt.datetime, exc: object) -> dict:
    message = str(exc) or type(exc).__name__
    result = {"status": "error", "date": now_et.date().isoformat(), "error": message}
    LOG.error("Opening gap scan failed: %s", message)
    try:
        send(cfg, "error", "Opening gap scan failed", message, now_et)
    except Exception as notify_exc:
        # The scan result must still reach its caller if the durable outbox itself is unavailable.
        LOG.exception("Failed to report opening gap scan error: %s", notify_exc)
    return result


def run_open_scan(
    cfg, force: bool = False, now_et: dt.datetime | None = None,
    ib_factory=IB, session_check=spy_traded_today, sleep=time.sleep,
) -> dict:
    now_et = (now_et or dt.datetime.now(ET)).astimezone(ET)
    if not force and not (dt.time(9, 33) <= now_et.time() <= dt.time(9, 55)):
        raise RuntimeError("Open scan is allowed only from 09:33 through 09:55 ET (use --force to override)")
    try:
        is_session = session_check(now_et)
    except Exception as exc:
        return _error_result(cfg, now_et, exc)
    if is_session is False:
        return {"status": "not_session", "date": now_et.date().isoformat()}
    if is_session is not True:
        return _error_result(cfg, now_et, "SPY session check failed")

    ib = None
    ticks: dict[str, dict] = {}
    try:
        universe = load_universe(Path(cfg.home) / "universe_2025_2026.txt")
        ib = ib_factory()
        ib.connect(cfg.ib_host, cfg.ib_port, clientId=cfg.ib_client_id, readonly=True)
        ib.reqMarketDataType(1)
        cache_path = Path(cfg.home) / "data" / "contracts.json"
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            conids = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
        except (OSError, json.JSONDecodeError):
            conids = {}
        contracts: dict[str, object] = {}
        for offset in range(0, len(universe), 100):
            batch_symbols = universe[offset:offset + 100]
            uncached = []
            for symbol in batch_symbols:
                contract = Stock(symbol, "SMART", "USD")
                if conids.get(symbol):
                    contract.conId = int(conids[symbol])
                    contracts[symbol] = contract
                else:
                    uncached.append(contract)
            qualified = ib.qualifyContracts(*uncached) if uncached else []
            for contract in qualified:
                if contract is None:
                    continue
                contracts[contract.symbol] = contract
                conids[contract.symbol] = contract.conId
        cache_path.write_text(json.dumps(conids, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        ordered = [contracts[symbol] for symbol in universe if symbol in contracts]
        for offset in range(0, len(ordered), 50):
            batch = ordered[offset:offset + 50]
            for ticker in ib.reqTickers(*batch):
                ticks[ticker.contract.symbol] = {
                    "open": ticker.open, "prev_close": ticker.close,
                    "last": ticker.marketPrice(), "time": ticker.time,
                }
            if offset + 50 < len(ordered):
                sleep(1.5)
        result = evaluate_open(ticks, universe, now_et)
        _write_report(Path(cfg.home), result)
        if result["status"] == "ok":
            alert_at = max(now_et, dt.datetime.now(ET)).astimezone(ET)
            account_usd = getattr(cfg, "account_usd", 50000.0)
            position_usd = round(account_usd * getattr(cfg, "alloc", 0.15), 2)
            capacity = int(account_usd // position_usd)
            paper_book = record_entries(
                Path(cfg.home), result, alert_at=alert_at, capacity=capacity)
            paper_entries = {entry.get("id"): entry
                             for entry in paper_book.get("entries", [])}
            (Path(cfg.home) / "reports" / ".gapscan_last_open").write_text(
                result["date"] + "\n", encoding="utf-8")
            lines = []
            shown_hits = result["hits"][:TOP_N]
            for hit in shown_hits:
                order = suggest_order(hit["open"], hit["prev_close"], result["date"],
                                      account_usd,
                                      getattr(cfg, "alloc", 0.15), getattr(cfg, "stop_frac", 0.10))
                last = f"{hit['last']:.2f}" if _valid_last(hit["last"]) else "n/a"
                fill = (f"{hit['gap_filled_pct']:.0f}%"
                        if hit["gap_filled_pct"] is not None else "n/a")
                line = (
                    f"{hit['symbol']} real gap {hit['gap_pct']:.2f}% | last {last} | "
                    f"fill {fill} (info): {render_order(order)}")
                entry_id = f"{result['date']}-{hit['symbol']}"
                if paper_entries.get(entry_id, {}).get("slot") == "full":
                    line += f" | paper slots full ({capacity}/{capacity})"
                lines.append(line)
            if lines:
                hidden_count = len(result["hits"]) - len(shown_hits)
                if hidden_count:
                    lines.append(f"+{hidden_count} more gap-downs not shown")
                lines.append(
                    "fill = reference only, not a signal "
                    "(EXP-25: no edge at 30/40% retrace)")
            body = ("\n".join(lines) if lines else "No opening gap-downs")
            payload = dict(result)
            payload["hits"] = shown_hits
            payload["hits_total"] = len(result["hits"])
            send(cfg, "confirm", "Opening entries to confirm", body, now_et, payload=payload)
        elif result["status"] == "incomplete":
            send(cfg, "error", "Open scan incomplete", f"coverage {result['coverage']:.1%}", now_et)
        return result
    except Exception as exc:
        return _error_result(cfg, now_et, exc)
    finally:
        if ib is not None:
            try:
                ib.disconnect()
            except Exception:
                pass


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Run the read-only IBKR opening-gap scan")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    result = run_open_scan(cfg, force=args.force)
    if result.get("status") == "error" or unsent_count(cfg) > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
