"""Open scan must never report stale or partial data as a clean scan, and the package must stay read-only."""
import ast
import datetime as dt
import json
import pathlib
from zoneinfo import ZoneInfo

from gapscan.notify import send
from gapscan.open_scan import evaluate_open
from gapscan.universe import load_universe

ET = ZoneInfo("America/New_York")
ROOT = pathlib.Path(__file__).resolve().parents[1]
NOW = dt.datetime(2026, 12, 22, 9, 40, tzinfo=ET)
UNIVERSE = [f"S{i:03d}" for i in range(100)]


def _tick(open_, prev, when=NOW - dt.timedelta(minutes=2)):
    return {"open": open_, "prev_close": prev, "last": open_, "time": when}


def test_ticks_from_yesterday_mean_no_session_today():
    yday = NOW - dt.timedelta(days=1)
    ticks = {s: _tick(50.0, 50.0, yday) for s in UNIVERSE}
    assert evaluate_open(ticks, UNIVERSE, NOW)["status"] == "not_session"


def test_ticks_before_the_open_are_not_fresh():
    pre = NOW.replace(hour=9, minute=10)
    ticks = {s: _tick(50.0, 50.0, pre) for s in UNIVERSE}
    assert evaluate_open(ticks, UNIVERSE, NOW)["status"] == "not_session"


def test_partial_coverage_is_incomplete_not_a_clean_scan():
    ticks = {s: _tick(50.0, 50.0) for s in UNIVERSE[:85]}
    ticks.update({s: _tick(float("nan"), 50.0) for s in UNIVERSE[85:]})
    res = evaluate_open(ticks, UNIVERSE, NOW)
    assert res["status"] == "incomplete" and math_close(res["coverage"], 0.85)
    assert set(res["missing"]) == set(UNIVERSE[85:])


def math_close(a, b):
    return abs(a - b) < 1e-9


def test_a_full_scan_sorts_both_sides_and_applies_the_price_floor():
    ticks = {s: _tick(50.0, 50.0) for s in UNIVERSE}
    ticks["S001"] = _tick(45.0, 50.0)    # -10%
    ticks["S002"] = _tick(48.5, 50.0)    # -3% exactly -> hit
    ticks["S003"] = _tick(8.0, 9.5)      # -15.8% but prev close under $10 -> not a hit
    ticks["S004"] = _tick(55.0, 50.0)    # +10%
    ticks["S005"] = _tick(51.5, 50.0)    # +3% exactly -> up hit
    res = evaluate_open(ticks, UNIVERSE, NOW)
    assert res["status"] == "ok" and res["date"] == "2026-12-22"
    assert [h["symbol"] for h in res["hits"]] == ["S001", "S002"]
    assert [h["symbol"] for h in res["up_hits"]] == ["S004", "S005"]


def test_the_committed_universe_loads_590_scan_symbols():
    syms = load_universe(ROOT / "universe_2025_2026.txt")
    assert len(syms) == 590 and len(set(syms)) == 590 and all(s == s.strip().upper() for s in syms)


def _calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            yield f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def test_the_package_never_orders_never_pulls_ibkr_history_and_never_touches_raits():
    files = sorted((ROOT / "gapscan").glob("*.py"))
    assert len(files) >= 7
    forbidden = {"placeOrder", "cancelOrder", "reqGlobalCancel", "reqHistoricalData", "reqHistoricalDataAsync",
                 "bracketOrder"}
    for f in files:
        src = f.read_text(encoding="utf-8")
        assert not forbidden & set(_calls(ast.parse(src))), f.name
        assert "/home/raits/raits" not in src and "api.nasdaq.com" not in src, f.name
        assert "readonly=False" not in src.replace(" ", ""), f.name


def test_notification_is_kept_in_the_outbox_even_when_jarvis_is_unreachable(tmp_path):
    class Cfg:
        home = tmp_path
        jarvis_url = "http://127.0.0.1:9/unreachable"
        jarvis_token = "x"
    send(Cfg(), "error", "Open scan incomplete", "coverage 85%", NOW)
    lines = (tmp_path / "outbox" / "2026-12-22.jsonl").read_text(encoding="utf-8").splitlines()
    msg = json.loads(lines[-1])
    assert msg["system"] == "gap-scanner" and msg["level"] == "error" and msg["title"] == "Open scan incomplete"
