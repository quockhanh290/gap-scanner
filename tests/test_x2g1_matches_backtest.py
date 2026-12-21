"""The live X2G1 screen must compute the gates exactly as the backtest that validated them (strategy_v2)."""
import math

import strategy_v2 as bt
from conftest import flat_bars, random_bars, weekdays
from gapscan.sessions import sessions_from_bars
from gapscan.x2g1 import event_features, g1_blocked, screen_session, x2g1_signal

DATES = weekdays("2025-01-02", 260)


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def test_features_and_signal_equal_the_backtest_on_every_gap_down_event():
    compared = 0
    for seed in range(40):
        bars = random_bars(DATES, seed)
        for ev in bt.find_events(f"S{seed}", bars, DATES[0], DATES[-1]):
            mine = event_features(bars, ev["idx"])
            for k in ("gap_pct", "gap_filled_pct", "close_position", "rel_volume", "distance_from_high60_pct"):
                assert _close(mine[k], ev[k] if k != "gap_pct" else (bars[ev["idx"]]["open"] / ev["prev_close"] - 1) * 100), (seed, k)
            assert x2g1_signal(mine) == bt.strat_signal(ev), (seed, ev["date"])
            compared += 1
    assert compared > 500  # the comparison must actually run on many events


def test_the_regime_block_equals_the_backtest():
    spy = random_bars(DATES, 7, start=500.0)
    blocked = bt.blocked_dates(spy)
    assert any(g1_blocked(spy, d) for d in DATES) or not blocked
    for d in DATES:
        assert g1_blocked(spy, d) == (d in blocked), d


def _gap_down_day(dates, i, fill_close):
    b = flat_bars(dates, 100.0)
    for j in range(i - 60, i):  # earlier peak so the stock is > 10% below its 60-session high
        b[j] = {**b[j], "high": 130.0}
    b[i] = {**b[i], "open": 95.0, "low": 94.0, "high": fill_close + 0.1, "close": fill_close, "volume": 900_000}
    return b


def test_screen_ranks_by_fill_and_the_regime_block_empties_the_top_three():
    d = DATES[200]
    i = DATES.index(d)
    bars = {s: _gap_down_day(DATES, i, c) for s, c in (("LOW", 96.6), ("MID", 97.5), ("HIGH", 98.9), ("TOP", 99.5))}
    calm_spy = flat_bars(DATES, 500.0)
    res = screen_session(bars, d, calm_spy)
    assert [e["symbol"] for e in res["passed"]] == ["TOP", "HIGH", "MID", "LOW"]
    assert [e["symbol"] for e in res["top3"]] == ["TOP", "HIGH", "MID"]
    crash = flat_bars(DATES, 500.0)
    for j in range(i - 20, i + 1):
        crash[j] = {**crash[j], "close": 500.0 * (1 - 0.006 * (j - (i - 20)))}
    assert g1_blocked(crash, d)
    res2 = screen_session(bars, d, crash)
    assert res2["g1_blocked"] is True and res2["top3"] == [] and len(res2["passed"]) == 4
    assert sessions_from_bars(calm_spy) == DATES
