"""Paper book: could the entry really fill after the alert, end-of-day mark, and the read-only 'book' SSH command."""
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from gapscan import jarvis_ssh, paper_open
from gapscan.config import Config

ET = ZoneInfo("America/New_York")
DAY = "2026-12-22"
ALERT = dt.datetime(2026, 12, 22, 9, 36, 8, tzinfo=ET)


def entry(alert_at=ALERT.isoformat(), b_open=True, fill=None):
    e = {"id": f"{DAY}-AAA", "symbol": "AAA", "date": DAY, "entry": 100.0, "prev_close": 110.0,
         "picked": False, "reason": None, "A": {"status": "open"},
         "B": {"status": "open", "tp": 110.0, "sl": 90.0} if b_open else
         {"status": "closed", "exit_date": DAY, "exit_price": 90.0, "reason": "sl_d0", "net_pct": -10.3}}
    if fill is not None:
        e["fill"] = fill
    elif alert_at is not None:
        e["fill"] = {"alert_at": alert_at}
    return e


def m(hh, mm, low, high=None, close=None):
    high = high if high is not None else low + 0.5
    return {"time": dt.datetime(2026, 12, 22, hh, mm, tzinfo=ET), "high": high, "low": low,
            "close": close if close is not None else low + 0.2}


def d(date, close, o=None, h=None, lo=None):
    o = o if o is not None else close
    return {"date": date, "open": o, "high": h if h is not None else max(o, close) + 0.1,
            "low": lo if lo is not None else min(o, close) - 0.1, "close": close, "volume": 1}


def book_with(*entries):
    return {"entries": [dict(e) for e in entries]}


def updated(e, minutes, daily):
    book = paper_open.update_book(book_with(e), {e["id"]: minutes}, {"AAA": daily}, {}, set())
    return book["entries"][0]


QUIET_DAY0_DAILY = [d(DAY, 101.0, o=100.0, h=102.0, lo=99.9)]


# ---------- fill: is the paper entry price reachable after the alert? ----------

def test_a_bar_inside_the_alert_minute_does_not_count_and_a_later_dip_below_entry_is_a_sure_fill():
    minutes = [m(9, 30, 99.0), m(9, 36, 98.0), m(9, 37, 100.5), m(13, 23, 99.95), m(15, 59, 100.6)]
    out = updated(entry(), minutes, QUIET_DAY0_DAILY)
    assert out["fill"] == {"alert_at": ALERT.isoformat(), "first_touch": "13:23",
                           "low_after_alert": 99.95, "verdict": "sure"}


def test_a_low_exactly_at_entry_is_only_a_touch():
    minutes = [m(9, 37, 100.4), m(11, 5, 100.0), m(15, 59, 100.3)]
    out = updated(entry(), minutes, QUIET_DAY0_DAILY)
    assert out["fill"]["verdict"] == "touch_only"
    assert out["fill"]["first_touch"] == "11:05" and out["fill"]["low_after_alert"] == 100.0


def test_price_never_back_to_entry_after_the_alert_is_no_fill_even_if_it_was_lower_before():
    minutes = [m(9, 30, 97.0), m(9, 35, 98.0), m(9, 37, 100.2), m(15, 59, 101.0)]
    out = updated(entry(), minutes, QUIET_DAY0_DAILY)
    assert out["fill"] == {"alert_at": ALERT.isoformat(), "first_touch": None,
                           "low_after_alert": 100.2, "verdict": "no_fill"}


def test_an_entry_recorded_before_alert_times_existed_assumes_0936_and_says_so():
    minutes = [m(9, 35, 98.0), m(9, 36, 99.5), m(15, 59, 101.0)]
    out = updated(entry(alert_at=None), minutes, QUIET_DAY0_DAILY)
    assert out["fill"] == {"alert_at": f"{DAY}T09:36:00-05:00", "alert_assumed": True,
                           "first_touch": "09:36", "low_after_alert": 99.5, "verdict": "sure"}


def test_no_minute_bars_leaves_the_fill_unknown_without_inventing_numbers():
    out = updated(entry(), None, QUIET_DAY0_DAILY)
    assert out["fill"] == {"alert_at": ALERT.isoformat(), "first_touch": None,
                           "low_after_alert": None, "verdict": "unknown"}


def test_a_final_verdict_is_not_recomputed():
    done = {"alert_at": ALERT.isoformat(), "first_touch": "09:40", "low_after_alert": 99.0, "verdict": "sure"}
    out = updated(entry(fill=dict(done)), [m(9, 37, 105.0)], QUIET_DAY0_DAILY)
    assert out["fill"] == done


def test_settle_from_disk_fetches_minutes_for_an_unknown_fill_even_when_both_variants_are_closed(tmp_path):
    e = entry(b_open=False)
    e["A"] = {"status": "closed", "exit_date": "2026-12-30", "exit_price": 104.0, "reason": "time", "net_pct": 3.7}
    final = entry(b_open=False, fill={"alert_at": ALERT.isoformat(), "first_touch": None,
                                      "low_after_alert": 100.2, "verdict": "no_fill"})
    final["id"], final["symbol"], final["A"] = f"{DAY}-BBB", "BBB", dict(e["A"])
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "paper_open_book.json").write_text(json.dumps(book_with(e, final)), encoding="utf-8")
    calls = []

    def minute_fetch(symbol, date):
        calls.append((symbol, date))
        return [m(9, 37, 99.0)]

    book = paper_open.settle_from_disk(tmp_path, "2026-12-30", minute_fetch, lambda s: [])
    assert calls == [("AAA", DAY)]
    by_id = {x["id"]: x for x in book["entries"]}
    assert by_id[f"{DAY}-AAA"]["fill"]["verdict"] == "sure"
    assert by_id[f"{DAY}-BBB"]["fill"]["verdict"] == "no_fill"
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert {x["id"]: x["fill"]["verdict"] for x in saved["entries"]} == {f"{DAY}-AAA": "sure", f"{DAY}-BBB": "no_fill"}


def test_the_open_run_writes_the_alert_time_into_each_new_book_entry(tmp_path):
    from test_open_fill import NOW, _run, _symbols

    a, b = _symbols()
    _run(tmp_path, {a: (45.0, 50.0, 46.5), b: (60.0, 50.0, 60.0)})
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    entries = saved["entries"]
    assert [x["symbol"] for x in entries] == [a]
    stamp = dt.datetime.fromisoformat(entries[0]["fill"]["alert_at"])
    assert stamp.tzinfo is not None and stamp.astimezone(ET).date() == NOW.astimezone(ET).date()
    assert stamp >= NOW


# ---------- end-of-day mark for variants still open ----------

def test_an_open_variant_is_marked_at_the_latest_daily_close_net_of_both_fees():
    daily = [d(DAY, 101.0, o=100.0, h=102.0, lo=99.9), d("2026-12-23", 102.0, h=103.0, lo=100.5)]
    out = updated(entry(), [m(9, 37, 100.5, high=101.0)], daily)
    for v in ("A", "B"):
        assert out[v]["status"] == "open"
        assert out[v]["mark_date"] == "2026-12-23" and out[v]["mark_close"] == 102.0
        assert out[v]["unrealized_pct"] == pytest.approx(1.7)
        assert out[v]["unrealized_usd"] == pytest.approx(127.5)
    assert out["B"]["tp"] == 110.0 and out["B"]["sl"] == 90.0


def test_on_the_entry_day_the_mark_is_that_days_close():
    out = updated(entry(), [m(9, 37, 100.5, high=101.0)], [d(DAY, 98.0, o=100.0, h=100.9, lo=97.5)])
    assert out["A"]["mark_date"] == DAY and out["A"]["mark_close"] == 98.0
    assert out["A"]["unrealized_pct"] == pytest.approx(-2.3)
    assert out["A"]["unrealized_usd"] == pytest.approx(-172.5)


def test_no_daily_bars_keeps_the_previous_mark_instead_of_erasing_it():
    e = entry()
    e["A"] = {"status": "open", "mark_date": DAY, "mark_close": 98.0, "unrealized_pct": -2.3, "unrealized_usd": -138.0}
    out = updated(e, [m(9, 37, 100.5, high=101.0)], [])
    assert out["A"] == {"status": "open", "mark_date": DAY, "mark_close": 98.0,
                        "unrealized_pct": -2.3, "unrealized_usd": -138.0}


def test_a_closed_variant_has_net_usd_and_no_mark():
    daily = [d(x, 104.0, o=101.0, h=104.5, lo=100.5)
             for x in ("2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30")]
    out = updated(entry(), [m(9, 37, 100.5, high=101.0)], [d(DAY, 101.0)] + daily)
    for v in ("A", "B"):
        assert out[v]["status"] == "closed" and out[v]["net_pct"] == pytest.approx(3.7)
        assert out[v]["net_usd"] == pytest.approx(277.5)
        assert not any(k.startswith(("mark_", "unrealized_")) for k in out[v])


# ---------- read-only 'book' command for Jarvis ----------

NOW_SSH = dt.datetime(2026, 12, 22, 18, 5, tzinfo=ET)


def ssh(home, role, command="book"):
    return jarvis_ssh.dispatch(role, command, b"", Config(home=home), now_et=NOW_SSH)


def test_the_read_key_gets_the_whole_book_and_the_last_close_date(tmp_path):
    (tmp_path / "reports").mkdir()
    book = book_with(entry())
    (tmp_path / "reports" / "paper_open_book.json").write_text(json.dumps(book), encoding="utf-8")
    (tmp_path / "reports" / ".gapscan_last_close").write_text("2026-12-22\n", encoding="utf-8")
    before = sorted(p.as_posix() for p in tmp_path.rglob("*"))
    code, out = ssh(tmp_path, "read")
    assert code == 0
    assert out == {"status": "ok", "entries": book["entries"], "last_close": "2026-12-22",
                   "unmatched_sells": []}
    assert sorted(p.as_posix() for p in tmp_path.rglob("*")) == before
    json.dumps(out)


def test_an_empty_scanner_home_returns_an_empty_book_not_an_error(tmp_path):
    assert ssh(tmp_path, "read") == (0, {"status": "ok", "entries": [], "last_close": None,
                                         "unmatched_sells": []})


def test_a_corrupt_book_is_an_error_not_an_empty_book(tmp_path):
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "paper_open_book.json").write_text("{not json", encoding="utf-8")
    code, out = ssh(tmp_path, "read")
    assert code == 1 and out["status"] == "error"
    assert "entries" not in out


def test_the_write_key_cannot_read_the_book_and_extra_tokens_are_invalid(tmp_path):
    assert ssh(tmp_path, "write") == (2, {"status": "forbidden"})
    assert ssh(tmp_path, "read", "book extra") == (2, {"status": "invalid"})


def test_main_does_not_read_stdin_for_book(tmp_path, monkeypatch, capsys):
    import io
    import sys

    class Stdin:
        buffer = io.BytesIO(b"")

        def __getattr__(self, name):
            raise AssertionError("stdin touched")

    reads = []

    class Buffer(io.BytesIO):
        def read(self, *a):
            reads.append(a)
            return b""

    Stdin.buffer = Buffer()
    monkeypatch.setattr(sys, "stdin", Stdin())
    monkeypatch.setattr(sys, "argv", ["jarvis_ssh", "read"])
    monkeypatch.setenv("SSH_ORIGINAL_COMMAND", "book")
    monkeypatch.setattr(jarvis_ssh, "load_config", lambda: Config(home=tmp_path))
    with pytest.raises(SystemExit) as exc:
        jarvis_ssh.main()
    assert exc.value.code == 0 and reads == []
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
