"""Round 3: the open-entry paper book — A = hold 5 sessions, B = TP prev close / SL open x 0.90."""
import datetime as dt
import json
from zoneinfo import ZoneInfo

import pytest

from gapscan import paper_open

ET = ZoneInfo("America/New_York")
ENTRY = {"id": "2026-12-22-AAA", "symbol": "AAA", "date": "2026-12-22", "entry": 100.0, "prev_close": 110.0,
         "picked": False, "reason": None, "A": {"status": "open"},
         "B": {"status": "open", "tp": 110.0, "sl": 90.0}}


def m(hh, mm, low, high, close=100.0):
    return {"time": dt.datetime(2026, 12, 22, hh, mm, tzinfo=ET), "high": high, "low": low, "close": close}


def d(date, o, h, lo, c):
    return {"date": date, "open": o, "high": h, "low": lo, "close": c, "volume": 1}


QUIET0 = [m(9, 30, 99.0, 101.0), m(15, 59, 99.5, 100.5)]
FIVE_QUIET = [d(x, 101, 104, 99, 104) for x in ("2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30")]


def test_the_stop_is_checked_before_the_target_on_the_same_bar_including_the_opening_bar():
    r = paper_open.settle(ENTRY, [m(9, 30, 89.0, 111.0)], FIVE_QUIET)
    assert r["B"]["reason"] == "sl_d0" and r["B"]["exit_price"] == 90.0
    assert r["B"]["net_pct"] == pytest.approx(-10.3)
    assert r["B"]["exit_date"] == "2026-12-22"


def test_a_gap_through_the_target_exits_at_that_open():
    days = [d("2026-12-23", 112, 113, 111, 112)] + FIVE_QUIET[1:]
    r = paper_open.settle(ENTRY, QUIET0, days)
    assert r["B"]["reason"] == "tp_gap" and r["B"]["exit_price"] == 112
    assert r["B"]["net_pct"] == pytest.approx(11.7)


def test_same_day_touch_of_both_levels_later_counts_as_the_stop():
    days = [FIVE_QUIET[0], d("2026-12-24", 100, 111, 89.5, 105)] + FIVE_QUIET[2:]
    r = paper_open.settle(ENTRY, QUIET0, days)
    assert r["B"]["reason"] == "sl" and r["B"]["exit_price"] == 90.0 and r["B"]["exit_date"] == "2026-12-24"


def test_no_hit_in_five_sessions_exits_both_variants_at_the_fifth_close():
    r = paper_open.settle(ENTRY, QUIET0, FIVE_QUIET)
    for v in ("A", "B"):
        assert r[v]["status"] == "closed" and r[v]["exit_date"] == "2026-12-30"
        assert r[v]["exit_price"] == 104 and r[v]["net_pct"] == pytest.approx(3.7)
    assert r["B"]["reason"] == "time"


def test_missing_intraday_bars_leave_the_bracket_open_but_not_the_hold():
    r = paper_open.settle(ENTRY, None, FIVE_QUIET)
    assert r["B"] == {"status": "open", "note": "no_day0_minutes"}
    assert r["A"]["status"] == "closed"


def test_fewer_than_five_sessions_stay_open():
    r = paper_open.settle(ENTRY, QUIET0, FIVE_QUIET[:3])
    assert r["A"]["status"] == "open" and r["B"]["status"] == "open"


OPEN_RESULT = {"status": "ok", "date": "2026-12-22",
               "hits": [{"symbol": "AAA", "open": 95.0, "prev_close": 100.0, "gap_pct": -5.0, "last": 95.0}]}


def test_record_entries_is_idempotent(tmp_path):
    paper_open.record_entries(tmp_path, OPEN_RESULT)
    paper_open.record_entries(tmp_path, OPEN_RESULT)
    book = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    entries = book["entries"] if isinstance(book, dict) else book
    assert len(entries) == 1
    e = entries[0]
    assert e["id"] == "2026-12-22-AAA" and e["entry"] == 95.0
    assert e["B"]["tp"] == 100.0 and e["B"]["sl"] == 85.5 and e["picked"] is False


def test_closed_results_are_never_recomputed_and_picks_reasons_attach():
    closed = dict(ENTRY, A={"status": "closed", "exit_date": "2026-12-30", "exit_price": 104,
                            "reason": "time", "net_pct": 3.7})
    book = {"entries": [closed]}
    other_bars = [d(x, 50, 50, 50, 50) for x in ("2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28",
                                                 "2026-12-29", "2026-12-30")]
    reason = {"id": "2026-12-22-AAA", "catalyst_type": "earnings"}
    out = paper_open.update_book(book, {"2026-12-22-AAA": QUIET0}, {"AAA": other_bars},
                                 {"2026-12-22-AAA": reason}, {"2026-12-22-AAA"})
    e = (out["entries"] if isinstance(out, dict) else out)[0]
    assert e["A"]["exit_price"] == 104 and e["A"]["net_pct"] == 3.7
    assert e["picked"] is True and e["reason"] == reason
    assert e["B"]["status"] == "closed"      # B was open, settles on the new bars (gap through SL at 50)


def test_settle_from_disk_reads_inbox_without_deleting_it(tmp_path):
    paper_open.record_entries(tmp_path, OPEN_RESULT)
    inbox = tmp_path / "inbox"
    (inbox / "reasons").mkdir(parents=True)
    (inbox / "picks").mkdir(parents=True)
    good = {"id": "2026-12-22-AAA", "catalyst_type": "analyst_action", "is_idiosyncratic": True,
            "catalyst_substance": "opinion_or_analyst_view", "magnitude_signal": "small", "confidence": 0.7,
            "notes": "downgrade"}
    (inbox / "reasons" / "good.json").write_text(json.dumps(good), encoding="utf-8")
    (inbox / "reasons" / "bad.json").write_text(json.dumps(dict(good, catalyst_type="vibes")), encoding="utf-8")
    (inbox / "picks" / "p.json").write_text(json.dumps({"ids": ["2026-12-22-AAA"]}), encoding="utf-8")
    bars = [d(x, 96, 97, 95, 96) for x in ("2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28",
                                            "2026-12-29", "2026-12-30")]
    mins = [{"time": dt.datetime(2026, 12, 22, 9, 30, tzinfo=ET), "high": 96, "low": 94, "close": 95.5}]
    book = paper_open.settle_from_disk(tmp_path, "2026-12-30", lambda s, dd: mins, lambda s: bars)
    e = (book["entries"] if isinstance(book, dict) else book)[0]
    assert e["picked"] is True and e["reason"]["catalyst_type"] == "analyst_action"
    assert e["A"]["status"] == "closed" and e["A"]["exit_price"] == 96
    assert (inbox / "reasons" / "bad.json").exists() and (inbox / "reasons" / "good.json").exists()
