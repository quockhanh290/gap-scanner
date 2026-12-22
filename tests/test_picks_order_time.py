"""Real orders: Jarvis sends the order time with each Questrade fill; the book checks the paper entry price from that time."""
import datetime as dt
import json
from zoneinfo import ZoneInfo

import pytest

from gapscan import jarvis_ssh, paper_open
from gapscan.config import Config
from test_book_fill_mark import ALERT, DAY, book_with, d, entry, m

ET = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 12, 22, 18, 5, tzinfo=ET)
FINAL_FILL = {"alert_at": ALERT.isoformat(), "first_touch": "09:40", "low_after_alert": 99.0, "verdict": "sure"}


def buy(order_time=None, qty=100, price=100.5, symbol="AAA", side="Buy"):
    fill = {"date": DAY, "symbol": symbol, "side": side, "qty": qty, "price": price}
    if order_time is not None:
        fill["order_time"] = order_time
    return fill


def picks(home, *fills):
    return jarvis_ssh.dispatch("write", "picks", json.dumps({"fills": list(fills)}).encode(),
                               Config(home=home), now_et=NOW)


def stored(home):
    return json.loads((home / "inbox" / "picks" / f"{DAY}.json").read_text(encoding="utf-8"))


# ---------- the picks command accepts and keeps the order time ----------

@pytest.mark.parametrize("value", ["10:02", "10:02:30", "00:00", "23:59:59"])
def test_a_valid_order_time_is_stored_with_the_fill(tmp_path, value):
    code, out = picks(tmp_path, buy(value))
    assert (code, out["status"]) == (0, "ok")
    assert stored(tmp_path)["fills"][0]["order_time"] == value
    assert stored(tmp_path)["ids"] == [f"{DAY}-AAA"]


@pytest.mark.parametrize("value", ["25:00", "9:5", "10:60", "10:02:61", 1002, "", "10h02"])
def test_a_bad_order_time_rejects_the_whole_call(tmp_path, value):
    code, out = picks(tmp_path, buy("10:02"), buy(value, symbol="BBB"))
    assert code == 2 and out["status"] == "invalid"
    assert out["errors"] == [{"index": 1, "error": "invalid order_time"}]
    assert not (tmp_path / "inbox").exists()


def test_a_fill_without_order_time_is_still_accepted(tmp_path):
    assert picks(tmp_path, buy())[0] == 0
    assert "order_time" not in stored(tmp_path)["fills"][0]


# ---------- the book checks the paper price from the real order time ----------

def details(order_time="10:02:30", price=100.5, qty=100):
    return {f"{DAY}-AAA": {"order_time": order_time, "price": price, "qty": qty}}


def updated(e, minutes, pick_details):
    book = paper_open.update_book(book_with(e), {e["id"]: minutes}, {"AAA": [d(DAY, 101.0)]}, {},
                                  set(pick_details), pick_details)
    return book["entries"][0]


def test_the_check_starts_after_the_order_minute_and_reports_the_real_price_gap():
    minutes = [m(9, 37, 98.0), m(10, 2, 99.0), m(10, 3, 100.4), m(10, 5, 100.0), m(15, 59, 100.6)]
    out = updated(entry(fill=dict(FINAL_FILL)), minutes, details())
    assert out["picked"] is True
    assert out["real"] == {"order_time": "10:02:30", "price": 100.5, "qty": 100, "vs_entry_pct": 0.5,
                           "first_touch": "10:05", "low_after_order": 100.0, "verdict": "touch_only"}
    assert out["fill"] == FINAL_FILL


def test_an_order_on_a_whole_minute_includes_that_minute():
    out = updated(entry(fill=dict(FINAL_FILL)), [m(10, 2, 99.5), m(10, 3, 101.0)], details("10:02"))
    assert out["real"]["first_touch"] == "10:02" and out["real"]["verdict"] == "sure"


def test_without_an_order_time_the_check_is_unknown_but_the_price_is_kept():
    out = updated(entry(fill=dict(FINAL_FILL)), [m(10, 5, 99.0)], details(order_time=None, price=99.8))
    assert out["real"] == {"order_time": None, "price": 99.8, "qty": 100, "vs_entry_pct": -0.2,
                           "first_touch": None, "low_after_order": None, "verdict": "unknown"}


def test_no_minute_bars_leaves_the_check_unknown():
    out = updated(entry(fill=dict(FINAL_FILL)), None, details())
    assert out["real"]["verdict"] == "unknown" and out["real"]["low_after_order"] is None


def test_a_final_check_is_kept_when_minutes_are_gone_but_new_fills_update_price_and_qty():
    e = entry(fill=dict(FINAL_FILL))
    e["picked"] = True
    e["real"] = {"order_time": "10:02:30", "price": 100.5, "qty": 100, "vs_entry_pct": 0.5,
                 "first_touch": "10:05", "low_after_order": 100.0, "verdict": "touch_only"}
    out = updated(e, None, details(price=100.4, qty=200))
    assert out["real"] == {"order_time": "10:02:30", "price": 100.4, "qty": 200, "vs_entry_pct": 0.4,
                           "first_touch": "10:05", "low_after_order": 100.0, "verdict": "touch_only"}


def test_entries_nobody_bought_get_no_real_block():
    out = updated(entry(fill=dict(FINAL_FILL)), [m(10, 5, 99.0)], {})
    assert "real" not in out and out["picked"] is False


# ---------- end to end: picks on disk -> close run settlement ----------

def test_settle_from_disk_combines_buys_ignores_sells_and_fetches_minutes_once(tmp_path):
    assert picks(tmp_path, buy("10:15", qty=50, price=100.2), buy("10:02", qty=150, price=100.6),
                 buy("11:00", qty=200, price=101.0, side="Sell"))[0] == 0
    e = entry(b_open=False, fill=dict(FINAL_FILL))
    e["A"] = {"status": "closed", "exit_date": "2026-12-30", "exit_price": 104.0, "reason": "time", "net_pct": 3.7}
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "paper_open_book.json").write_text(json.dumps(book_with(e)), encoding="utf-8")
    calls = []

    def minute_fetch(symbol, date):
        calls.append((symbol, date))
        return [m(10, 1, 99.0), m(10, 30, 99.9)]

    book = paper_open.settle_from_disk(tmp_path, "2026-12-30", minute_fetch, lambda s: [])
    assert calls == [("AAA", DAY)]
    real = book["entries"][0]["real"]
    assert real["order_time"] == "10:02" and real["qty"] == 200
    assert real["price"] == pytest.approx(100.5)
    assert real["first_touch"] == "10:30" and real["verdict"] == "sure"
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert saved["entries"][0]["real"]["verdict"] == "sure" and saved["entries"][0]["picked"] is True


def test_the_book_command_shows_the_real_block_to_jarvis(tmp_path):
    e = entry(fill=dict(FINAL_FILL))
    e["real"] = {"order_time": "10:02", "price": 100.5, "qty": 100, "vs_entry_pct": 0.5,
                 "first_touch": "10:05", "low_after_order": 100.0, "verdict": "touch_only"}
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "paper_open_book.json").write_text(json.dumps(book_with(e)), encoding="utf-8")
    code, out = jarvis_ssh.dispatch("read", "book", b"", Config(home=tmp_path), now_et=NOW)
    assert code == 0 and out["entries"][0]["real"] == e["real"]
