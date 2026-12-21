"""Round 3: the 09:00 / 09:25 watchlist — which names make it, what is attached to them, and how it reads."""
import datetime as dt
import math
from zoneinfo import ZoneInfo

import pytest

from conftest import weekdays
from gapscan import premarket

ET = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 12, 21, 9, 0, tzinfo=ET)
TODAY = NOW.replace(hour=8, minute=59)
YESTERDAY_EVENING = dt.datetime(2026, 12, 18, 19, 59, tzinfo=ET)


def snap(last, prev, bid=None, ask=None, when=TODAY):
    return {"last": last, "prev_close": prev, "bid": bid, "ask": ask, "last_trade": when}


SNAPS = {
    "SPY": snap(725.0, 730.0),
    "AAA": snap(90.0, 100.0, 89.9, 90.1),
    "BBB": snap(48.0, 50.0),
    "CCC": snap(9.0, 9.5),                               # under $10
    "DDD": snap(97.5, 100.0),                            # only -2.5%
    "EEE": snap(80.0, 100.0, when=YESTERDAY_EVENING),    # last trade not today: stale
    "FFF": snap(float("nan"), 100.0),
}
UNIVERSE = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]


def test_only_fresh_gap_downs_over_ten_dollars_are_listed_in_gap_order():
    wl = premarket.build_watchlist(SNAPS, UNIVERSE, NOW)
    assert [i["symbol"] for i in wl["items"]] == ["AAA", "BBB"]
    a = wl["items"][0]
    assert a["pm_gap_pct"] == pytest.approx(-10.0)
    assert a["spread_pct"] == pytest.approx(0.2 / 90.0 * 100)
    assert wl["items"][1]["spread_pct"] is None
    assert wl["fresh"] == 4 and wl["universe_n"] == 6 and wl["breadth"] == 2
    assert wl["spy_pm_gap_pct"] == pytest.approx((725 / 730 - 1) * 100)
    assert wl["market"] == "stock-specific"


def test_a_stale_last_trade_never_counts_as_a_gap():
    wl = premarket.build_watchlist({"EEE": SNAPS["EEE"]}, ["EEE"], NOW)
    assert wl["items"] == [] and wl["fresh"] == 0


def test_six_names_gapping_make_it_a_market_wide_day():
    many = {f"S{i}": snap(90.0, 100.0) for i in range(6)}
    wl = premarket.build_watchlist(many, list(many), NOW)
    assert wl["breadth"] == 6 and wl["market"] == "market-wide"


def _bars(n=40):
    dates = weekdays("2026-10-01", n)
    bars = [{"date": d, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1_000_000}
            for d in dates]
    bars[-6]["close"] = 110.0
    bars[10]["high"] = 125.0
    bars[-1]["volume"] = 3_000_000
    return bars


EXT = {"high13": 120.0, "low13": 80.0, "high26": 130.0, "low26": 70.0, "high52": 150.0, "low52": 60.0,
       "halted": 0, "ex_div_date": "2026-12-21", "ex_div_amount": 0.5}


def test_enrich_computes_context_and_raises_the_measured_flags():
    item = premarket.build_watchlist(SNAPS, UNIVERSE, NOW)["items"][0]
    e = premarket.enrich(item, EXT, _bars(), 150_000_000.0, "2026-12-21")
    assert e is not item and "flags" not in item
    assert e["range"]["low52"] == 60.0 and e["range"]["high13"] == 120.0
    assert e["pct_above_low52"] == pytest.approx(50.0)
    assert e["dist_high60_pct"] == pytest.approx(-20.0)
    assert e["relvol_prev"] == pytest.approx(3.0)
    assert e["ret5_pct"] == pytest.approx((100 / 110 - 1) * 100)
    assert e["flags"] == ["HIGH_PREV_VOLUME", "HEAVY_PREMARKET", "EX_DIVIDEND_TODAY"]


def test_enrich_with_short_history_and_a_wide_spread():
    item = {"symbol": "ZZZ", "prev_close": 100.0, "pm_last": 95.0, "pm_gap_pct": -5.0, "spread_pct": 0.6}
    ext = dict(EXT, ex_div_date=None, halted=0)
    cons = {"key": "hold", "mean": 2.5, "n": 24, "target_mean": 64.1, "now": {}, "prev": {}}
    e = premarket.enrich(item, ext, _bars(20), None, "2026-12-21", consensus=cons)
    assert e["dist_high60_pct"] is None
    assert e["flags"] == ["HIGH_PREV_VOLUME", "WIDE_SPREAD"]
    assert e["consensus"] == cons


def test_a_halted_name_is_flagged():
    item = {"symbol": "HHH", "prev_close": 100.0, "pm_last": 90.0, "pm_gap_pct": -10.0, "spread_pct": 0.1}
    e = premarket.enrich(item, dict(EXT, ex_div_date=None, halted=1), _bars(), 1.0, "2026-12-21")
    assert "HALTED" in e["flags"]


def test_render_shows_what_the_owner_reads_before_the_open():
    wl = premarket.build_watchlist(SNAPS, UNIVERSE, NOW)
    cons = {"key": "hold", "mean": 2.52, "n": 24, "target_mean": 64.12, "now": {}, "prev": {}}
    items = [premarket.enrich(i, EXT, _bars(), 150e6, "2026-12-21", consensus=cons) for i in wl["items"]]
    items[0]["headlines"] = [{"utc": "2026-12-21 11:59", "prov": "DJ-N", "title": "Phase 3 Trial Missed Endpoint"}]
    items[1]["headlines"] = []
    wl = dict(wl, items=items)
    text = premarket.render(wl, "0900")
    assert "stock-specific" in text.splitlines()[0]
    for part in ("AAA", "-10.0%", "BBB", "-4.0%", "range: 52w", "HIGH_PREV_VOLUME", "news before",
                 "Phase 3 Trial Missed Endpoint", "consensus: HOLD"):
        assert part in text, part
    assert "BUY LMT" not in text


def test_the_0925_render_adds_the_order_line():
    from gapscan import orders
    wl = premarket.build_watchlist(SNAPS, UNIVERSE, NOW)
    items = []
    for i in wl["items"]:
        e = premarket.enrich(i, EXT, _bars(), 1.0, "2026-12-21")
        e["headlines"] = []
        e["order"] = orders.suggest_order(e["pm_last"], e["prev_close"], "2026-12-21")
        items.append(e)
    text = premarket.render(dict(wl, items=items), "0925")
    assert "BUY LMT 90.00" in text and "SL 81.00" in text
