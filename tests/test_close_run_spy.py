"""The 17:50 close run must not crash because SPY is also in the scan universe.

On 2026-12-21 the first real close run on the VPS failed with KeyError 'SPY': SPY is line 488 of
universe_2025_2026.txt, and the close run takes SPY out of the fetched bars as the session benchmark and then
looks it up again while counting coverage over the universe. SPY is the benchmark only, never a scan name."""
import datetime as dt
import json
import pathlib
from zoneinfo import ZoneInfo

import gapscan.close_run as close_run
from gapscan.universe import load_universe

ET = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 12, 21, 17, 50, tzinfo=ET)
ROOT = pathlib.Path(__file__).resolve().parents[1]


class Cfg:
    jarvis_url = jarvis_token = None

    def __init__(self, home):
        self.home = str(home)


def _weekdays(start, end):
    day = start
    while day <= end:
        if day.weekday() < 5:
            yield day
        day += dt.timedelta(days=1)


BARS = [{"date": d.isoformat(), "open": 50.0, "high": 50.5, "low": 49.5, "close": 50.0, "volume": 1_000_000}
        for d in _weekdays(dt.date(2025, 1, 2), NOW.date())]


def _run(tmp_path, monkeypatch):
    (tmp_path / "universe_2025_2026.txt").write_text(
        (ROOT / "universe_2025_2026.txt").read_text(encoding="utf-8"), encoding="utf-8")
    fetched, sent = [], []
    monkeypatch.setattr(close_run, "fetch_bars", lambda symbol, start, end, home: (fetched.append(symbol), (list(BARS), None))[1])
    monkeypatch.setattr(close_run, "minute_bars", lambda symbol, date: [])
    monkeypatch.setattr(close_run, "send", lambda cfg, level, title, body, now, **k: sent.append((level, title, body)))
    return close_run.run_close(Cfg(tmp_path), NOW), fetched, sent


def test_the_committed_universe_file_really_lists_spy_and_the_loader_drops_it():
    raw = (ROOT / "universe_2025_2026.txt").read_text(encoding="utf-8").split()
    assert "SPY" in raw
    assert "SPY" not in load_universe(ROOT / "universe_2025_2026.txt")


def test_the_close_run_completes_when_spy_is_in_the_universe(tmp_path, monkeypatch):
    result, _, sent = _run(tmp_path, monkeypatch)
    assert result["status"] == "ok", result
    assert [level for level, _, _ in sent] == ["info"]
    assert (tmp_path / "reports" / "close_2026-12-21.json").is_file()


def test_spy_is_the_benchmark_only_not_a_scan_name(tmp_path, monkeypatch):
    result, fetched, _ = _run(tmp_path, monkeypatch)
    universe = load_universe(ROOT / "universe_2025_2026.txt")
    assert result["universe_n"] == len(universe)
    assert result["covered"] == len(universe)
    assert fetched.count("SPY") == 1
    saved = json.loads((tmp_path / "reports" / "close_2026-12-21.json").read_text(encoding="utf-8"))
    assert all(event["symbol"] != "SPY" for event in saved["x2g1"].get("passed", []) + saved["x2g1"]["top3"])
