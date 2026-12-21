"""G0b paper book rebuilt from daily bars: sessions are counted on the calendar SPY trades, so a market
holiday inside the 20-session hold must not be counted, and a missed scanner run cannot shift the exit."""
import math

from conftest import flat_bars, weekdays
from gapscan.g0b import rebuild_book
from gapscan.sessions import nth_session_after, sessions_from_bars

HOLIDAY = "2026-11-26"  # a weekday the market is closed in this fixture
DATES = weekdays("2026-11-02", 40, skip={HOLIDAY})


def _book_with_gapper(entry_date, exit_px=55.0, gap_open=52.0):
    spy = flat_bars(DATES, 600)
    sessions = sessions_from_bars(spy)
    bars = flat_bars(DATES, 50.0)
    i = DATES.index(entry_date)
    bars[i] = {**bars[i], "open": gap_open, "close": 51.0, "high": 52.5, "low": 50.5}
    exit_date = nth_session_after(sessions, entry_date, 20)
    j = DATES.index(exit_date)
    bars[j] = {**bars[j], "close": exit_px}
    return sessions, {"ABC": bars, "FLAT": flat_bars(DATES, 50.0)}, exit_date


def test_the_holiday_is_not_a_session_and_is_skipped_when_counting():
    sessions = sessions_from_bars(flat_bars(DATES))
    assert HOLIDAY not in sessions
    assert nth_session_after(sessions, "2026-11-20", 20) == DATES[DATES.index("2026-11-20") + 20]
    assert nth_session_after(sessions, DATES[-1], 1) is None


def test_a_gap_up_closes_exactly_on_the_twentieth_session_at_that_close_minus_fees():
    sessions, bars, exit_date = _book_with_gapper("2026-11-20")
    book = rebuild_book(bars, sessions, start="2026-11-03", end=DATES[-1])
    closed = [p for p in book["closed"] if p["symbol"] == "ABC"]
    assert len(closed) == 1, book
    p = closed[0]
    assert p["entry_date"] == "2026-11-20" and p["entry_close"] == 51.0
    assert p["exit_date"] == exit_date
    assert math.isclose(p["net_pct"], 55.0 / 51.0 - 1 - 0.003, rel_tol=1e-9)
    assert not [q for q in book["open"] if q["symbol"] == "ABC"]
    assert not [q for q in book["closed"] + book["open"] if q["symbol"] == "FLAT"]


def test_a_position_not_yet_twenty_sessions_old_stays_open_with_its_true_age():
    sessions, bars, _ = _book_with_gapper("2026-11-20")
    end = DATES[DATES.index("2026-11-20") + 7]
    book = rebuild_book(bars, sessions, start="2026-11-03", end=end)
    (p,) = [q for q in book["open"] if q["symbol"] == "ABC"]
    assert p["sessions_held"] == 7
    assert not book["closed"]


def test_gap_and_price_thresholds_are_inclusive_at_three_percent_and_ten_dollars():
    spy = flat_bars(DATES, 600)
    sessions = sessions_from_bars(spy)
    d = "2026-11-10"
    i = DATES.index(d)
    at = flat_bars(DATES, 10.0)
    at[i] = {**at[i], "open": 10.30, "close": 10.0}          # +3.00% exactly, close $10 exactly -> enters
    below = flat_bars(DATES, 10.0)
    below[i] = {**below[i], "open": 10.299, "close": 10.5}   # +2.99% -> no
    cheap = flat_bars(DATES, 9.0)
    cheap[i] = {**cheap[i], "open": 9.5, "close": 9.99}      # close below $10 -> no
    book = rebuild_book({"AT": at, "BELOW": below, "CHEAP": cheap}, sessions, start=d, end=d)
    assert [p["symbol"] for p in book["open"]] == ["AT"]


def test_entry_needs_a_bar_on_the_previous_session():
    spy = flat_bars(DATES, 600)
    sessions = sessions_from_bars(spy)
    d = "2026-11-10"
    bars = [b for b in flat_bars(DATES, 50.0) if b["date"] != "2026-11-09"]
    i = [b["date"] for b in bars].index(d)
    bars[i] = {**bars[i], "open": 60.0, "close": 60.0}
    book = rebuild_book({"HOLE": bars}, sessions, start=d, end=d)
    assert book["open"] == [] and book["closed"] == []


def test_cohort_dollars_are_split_evenly_and_shares_round_down():
    spy = flat_bars(DATES, 600)
    sessions = sessions_from_bars(spy)
    d = "2026-11-10"
    i = DATES.index(d)
    bars = {}
    for sym, px in (("A", 40.0), ("B", 300.0)):
        b = flat_bars(DATES, px * 0.9)
        b[i] = {**b[i], "open": px, "close": px}
        bars[sym] = b
    book = rebuild_book(bars, sessions, start=d, end=d)
    pos = {p["symbol"]: p for p in book["open"]}
    assert pos["A"]["usd_per_name"] == 250.0 and pos["A"]["shares"] == 6
    assert pos["B"]["shares"] == 0
    assert book["entries_by_date"] == {d: 2}


def test_missing_bar_on_exit_day_keeps_the_position_open_with_a_note():
    sessions, bars, exit_date = _book_with_gapper("2026-11-20")
    bars["ABC"] = [b for b in bars["ABC"] if b["date"] != exit_date]
    book = rebuild_book(bars, sessions, start="2026-11-03", end=DATES[-1])
    (p,) = [q for q in book["open"] if q["symbol"] == "ABC"]
    assert p.get("note") == "no_bar_at_exit"


def test_the_rebuild_is_deterministic():
    sessions, bars, _ = _book_with_gapper("2026-11-20")
    a = rebuild_book(bars, sessions, start="2026-11-03", end=DATES[-1])
    b = rebuild_book(dict(reversed(list(bars.items()))), sessions, start="2026-11-03", end=DATES[-1])
    assert a == b
