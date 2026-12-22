"""The 09:34 open scan reports how much of each gap has already been recovered, as information only.

Recovery (gap fill) = (last - open) / (prev_close - open) * 100, for gap-downs and gap-ups alike: 0% means the
price is still at the open, 100% means it is back at the previous close, a negative value means it moved further
away from the previous close after the open.
It must never change which names are hits or the bracket order that is suggested (EXP-25: entering on a
30/40% recovery had no edge)."""
import datetime as dt
import json
import math
import pathlib
from zoneinfo import ZoneInfo

import pytest

from gapscan.open_scan import evaluate_open, run_open_scan
from gapscan.orders import render_order, suggest_order
from gapscan.universe import load_universe

ET = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 12, 22, 9, 40, tzinfo=ET)
ROOT = pathlib.Path(__file__).resolve().parents[1]
UNIVERSE = [f"S{i:03d}" for i in range(100)]
NOTE = "fill = reference only, not a signal (EXP-25: no edge at 30/40% retrace)"


def _tick(open_, prev, last):
    return {"open": open_, "prev_close": prev, "last": last, "time": NOW - dt.timedelta(minutes=2)}


def _flat():
    return {s: _tick(50.0, 50.0, 50.0) for s in UNIVERSE}


@pytest.mark.parametrize("last, expected", [
    (46.5, 30.0),      # recovered 1.5 of a 5.0 gap
    (45.0, 0.0),       # still at the open
    (50.0, 100.0),     # back at the previous close
    (44.0, -20.0),     # fell further after the open
])
def test_each_gap_down_hit_carries_its_recovery(last, expected):
    ticks = _flat()
    ticks["S001"] = _tick(45.0, 50.0, last)
    hits = evaluate_open(ticks, UNIVERSE, NOW)["hits"]
    assert [h["symbol"] for h in hits] == ["S001"]
    assert math.isclose(hits[0]["gap_filled_pct"], expected, abs_tol=1e-9)


@pytest.mark.parametrize("last, expected", [
    (54.0, 20.0),      # gave back 1.0 of a 5.0 gap-up: 20% of the way back to the previous close
    (56.0, -20.0),     # kept rising after the open
])
def test_gap_up_hits_carry_recovery_toward_the_previous_close(last, expected):
    ticks = _flat()
    ticks["S004"] = _tick(55.0, 50.0, last)
    up = evaluate_open(ticks, UNIVERSE, NOW)["up_hits"]
    assert [h["symbol"] for h in up] == ["S004"]
    assert math.isclose(up[0]["gap_filled_pct"], expected, abs_tol=1e-9)


@pytest.mark.parametrize("last", [None, float("nan"), 0.0, -1.0, "x"])
def test_a_missing_or_bad_last_price_gives_no_recovery_and_keeps_the_hit(last):
    ticks = _flat()
    ticks["S001"] = _tick(45.0, 50.0, last)
    hits = evaluate_open(ticks, UNIVERSE, NOW)["hits"]
    assert [h["symbol"] for h in hits] == ["S001"]
    assert hits[0]["gap_filled_pct"] is None


def test_recovery_does_not_change_which_names_are_hits():
    ticks = _flat()
    ticks["S001"] = _tick(45.0, 50.0, 49.9)   # almost fully recovered: still a hit
    ticks["S002"] = _tick(48.5, 50.0, 40.0)   # collapsed after the open: still a hit
    ticks["S003"] = _tick(49.0, 50.0, 45.0)   # -2% at the open: not a hit however far it falls
    res = evaluate_open(ticks, UNIVERSE, NOW)
    assert [h["symbol"] for h in res["hits"]] == ["S001", "S002"]   # still sorted by gap, not by recovery


# ---- runtime: the notification and the report ------------------------------------------------------

class Cfg:
    ib_host, ib_port, ib_client_id = "127.0.0.1", 4002, 556
    jarvis_url = jarvis_token = None

    def __init__(self, home):
        self.home = home


class _Ticker:
    def __init__(self, c, open_, prev, last):
        self.contract, self.open, self.close, self.time = c, open_, prev, NOW - dt.timedelta(seconds=5)
        self._last = last

    def marketPrice(self):
        return self._last


class FakeIB:
    def __init__(self, prices):
        self.prices = prices

    def connect(self, *a, **k):
        assert k.get("readonly") is True

    def disconnect(self):
        pass

    def reqMarketDataType(self, n):
        assert n == 1

    def qualifyContracts(self, *cs):
        for i, c in enumerate(cs):
            c.conId = 1000 + i
        return list(cs)

    def reqTickers(self, *cs):
        return [_Ticker(c, *self.prices.get(c.symbol, (50.0, 50.0, 50.0))) for c in cs]


def _run(tmp_path, prices):
    (tmp_path / "universe_2025_2026.txt").write_text(
        (ROOT / "universe_2025_2026.txt").read_text(encoding="utf-8"), encoding="utf-8")
    res = run_open_scan(Cfg(tmp_path), now_et=NOW, ib_factory=lambda: FakeIB(prices),
                        session_check=lambda now: True, sleep=lambda s: None)
    lines = (tmp_path / "outbox" / "2026-12-22.jsonl").read_text(encoding="utf-8").splitlines()
    confirms = [json.loads(x) for x in lines if json.loads(x)["level"] == "confirm"]
    assert len(confirms) == 1
    return res, confirms[0]["body"].splitlines(), (tmp_path / "reports" / "open_2026-12-22.md").read_text(
        encoding="utf-8")


def _symbols():
    universe = load_universe(ROOT / "universe_2025_2026.txt")
    assert len(universe) >= 2
    return universe[0], universe[1]


def test_the_confirm_message_shows_last_price_and_recovery_and_keeps_the_same_order(tmp_path):
    a, b = _symbols()
    res, body, _ = _run(tmp_path, {a: (45.0, 50.0, 46.5), b: (90.0, 100.0, float("nan"))})
    assert res["status"] == "ok"
    assert len(body) == 3 and body[-1] == NOTE
    by_symbol = {line.split()[0]: line for line in body[:-1]}
    assert set(by_symbol) == {a, b}
    order_a = render_order(suggest_order(45.0, 50.0, "2026-12-22", 50000.0, 0.15, 0.10))
    order_b = render_order(suggest_order(90.0, 100.0, "2026-12-22", 50000.0, 0.15, 0.10))
    assert by_symbol[a] == f"{a} real gap -10.00% | last 46.50 | fill 30% (info): {order_a}"
    assert by_symbol[b] == f"{b} real gap -10.00% | last n/a | fill n/a (info): {order_b}"


def test_a_negative_recovery_is_shown_with_its_sign(tmp_path):
    a, _ = _symbols()
    _, body, _ = _run(tmp_path, {a: (45.0, 50.0, 44.0)})
    assert len(body) == 2 and " | last 44.00 | fill -20% (info): " in body[0] and body[1] == NOTE


def test_no_note_when_there_are_no_gap_downs(tmp_path):
    _, body, _ = _run(tmp_path, {})
    assert body == ["No opening gap-downs"]


def test_the_report_lists_recovery_next_to_each_gap(tmp_path):
    a, b = _symbols()
    _, _, report = _run(tmp_path, {a: (45.0, 50.0, 46.5), b: (90.0, 100.0, None)})
    assert f"- {a}: -10.00% | fill 30%" in report
    assert f"- {b}: -10.00% | fill n/a" in report
