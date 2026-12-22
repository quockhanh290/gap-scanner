"""End-of-day Yahoo refresh, X2G1 screen, and G0b book rebuild."""

import datetime as dt
import json
import logging
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from .config import load_config
from .g0b import rebuild_book
from .notify import send, unsent_count
from .paper_open import settle_from_disk
from .sessions import sessions_from_bars
from .universe import load_universe
from .x2g1 import screen_session
from .yahoo import fetch_bars, minute_bars

ET = ZoneInfo("America/New_York")
LOG = logging.getLogger(__name__)


def _entry_keys(book: dict, cutoff: str = "2026-12-11") -> set[tuple[str, str]]:
    return {(position["entry_date"], position["symbol"])
            for section in ("open", "closed") for position in book.get(section, [])
            if position.get("entry_date", "") < cutoff}


def _reconcile(home: Path, book: dict) -> dict:
    legacy_path = home / "reports" / "g0b_paper_state.json"
    if not legacy_path.is_file():
        return {"legacy_available": False, "only_rebuilt": [], "only_legacy": []}
    try:
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"legacy_available": False, "error": str(exc), "only_rebuilt": [], "only_legacy": []}
    rebuilt_keys, legacy_keys = _entry_keys(book), _entry_keys(legacy)
    as_items = lambda keys: [{"entry_date": date, "symbol": symbol} for date, symbol in sorted(keys)]
    return {"legacy_available": True, "cutoff": "2026-12-11",
            "only_rebuilt": as_items(rebuilt_keys - legacy_keys),
            "only_legacy": as_items(legacy_keys - rebuilt_keys)}


def _write_close_reports(home: Path, result: dict) -> None:
    reports = home / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    stem = reports / f"close_{result['date']}"
    stem.with_suffix(".json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = [f"# Closing gap scan — {result['date']}", "", f"Status: {result['status']}"]
    if "coverage" in result:
        lines.append(f"Coverage: {result['covered']}/{result['universe_n']} ({result['coverage']:.1%})")
    screen = result.get("x2g1")
    if screen:
        lines.extend(["", "## X2G1", "", f"Regime blocked: {'yes' if screen['g1_blocked'] else 'no'}"])
        lines.extend(f"- {event['symbol']}: fill {event['gap_filled_pct']:.1f}%"
                     for event in screen["top3"])
        if not screen["top3"]:
            lines.append("- No selections")
    stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_close(cfg, now_et: dt.datetime) -> dict:
    today = now_et.date().isoformat()
    universe = load_universe(Path(cfg.home) / "universe_2025_2026.txt")
    universe = [symbol for symbol in universe if symbol != "SPY"]
    start = "2025-01-01"
    bars_by_sym: dict[str, list[dict]] = {}
    errors: dict[str, str] = {}
    for symbol in ["SPY", *universe]:
        bars, error = fetch_bars(symbol, start, today, cfg.home)
        if error:
            errors[symbol] = error
        bars_by_sym[symbol] = bars
    spy_bars = bars_by_sym.pop("SPY")
    sessions = sessions_from_bars(spy_bars)
    if errors.get("SPY"):
        result = {"status": "incomplete", "date": today, "coverage": 0.0,
                  "covered": 0, "universe_n": len(universe), "errors": errors}
        _write_close_reports(Path(cfg.home), result)
        send(cfg, "error", "Close scan incomplete", "SPY daily bars could not be refreshed", now_et)
        return result
    if today not in sessions:
        return {"status": "not_session", "date": today}
    covered = sum(any(bar["date"] == today for bar in bars_by_sym[symbol]) for symbol in universe)
    coverage = covered / len(universe) if universe else 0.0
    if coverage < 0.90:
        result = {"status": "incomplete", "date": today, "coverage": coverage,
                  "covered": covered, "universe_n": len(universe), "errors": errors}
        _write_close_reports(Path(cfg.home), result)
        send(cfg, "error", "Close scan incomplete", f"daily-bar coverage {coverage:.1%}", now_et)
        return result
    screen = screen_session(bars_by_sym, today, spy_bars)
    book = rebuild_book(bars_by_sym, sessions, start="2026-11-02", end=today)
    book["reconciliation"] = _reconcile(Path(cfg.home), book)
    reports = Path(cfg.home) / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"g0b_book_{today}.json").write_text(
        json.dumps(book, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paper_book = settle_from_disk(
        cfg.home, today,
        lambda symbol, date: minute_bars(symbol, date),
        lambda symbol: bars_by_sym.get(symbol, []),
        position_usd=round(
            getattr(cfg, "account_usd", 50000.0) * getattr(cfg, "alloc", 0.15), 2),
    )
    result = {"status": "ok", "date": today, "coverage": coverage, "covered": covered,
              "universe_n": len(universe), "fetch_errors": errors, "x2g1": screen,
              "g0b": {"open": len(book["open"]), "closed": len(book["closed"]),
                       "reconciliation": book["reconciliation"]},
              "paper_open_entries": len(paper_book.get("entries", []) if isinstance(paper_book, dict)
                                        else paper_book)}
    _write_close_reports(Path(cfg.home), result)
    (reports / ".gapscan_last_close").write_text(today + "\n", encoding="utf-8")
    send(cfg, "info", "Close scan complete",
         f"{len(screen['top3'])} X2G1 selections; coverage {coverage:.1%}", now_et)
    return result


def run_close(cfg, now_et: dt.datetime | None = None) -> dict:
    try:
        now_et = (now_et or dt.datetime.now(ET)).astimezone(ET)
        return _run_close(cfg, now_et)
    except Exception as exc:
        message = str(exc) or type(exc).__name__
        error_time = now_et if isinstance(now_et, dt.datetime) and now_et.tzinfo else dt.datetime.now(ET)
        error_time = error_time.astimezone(ET)
        LOG.error("Close scan failed: %s", message)
        try:
            send(cfg, "error", "Close scan failed", message, error_time)
        except Exception as notify_exc:
            LOG.exception("Failed to report close scan error: %s", notify_exc)
        return {"status": "error", "date": error_time.date().isoformat(), "error": message}


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    cfg = load_config()
    result = run_close(cfg)
    if result.get("status") == "error" or unsent_count(cfg) > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
