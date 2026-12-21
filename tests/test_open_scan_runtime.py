"""The opening scan's IO wrapper: holidays, a dead Gateway and repeated contract lookups.

ib_async's ticker.time is the time the snapshot ARRIVED, not the time of the last trade, so on a market holiday
at 09:40 every snapshot looks fresh and carries the previous session's open/close. The session must therefore be
confirmed from an independent source (a callable passed in), and an unknown answer must not pass as a session."""
import datetime as dt
import json
import pathlib
from zoneinfo import ZoneInfo

from gapscan.open_scan import run_open_scan

ET = ZoneInfo("America/New_York")
NOW = dt.datetime(2026, 12, 22, 9, 40, tzinfo=ET)
ROOT = pathlib.Path(__file__).resolve().parents[1]


class Cfg:
    ib_host, ib_port, ib_client_id = "127.0.0.1", 4002, 556
    jarvis_url = jarvis_token = None

    def __init__(self, home):
        self.home = home


class _Contract:
    def __init__(self, symbol, conId=0):
        self.symbol, self.conId = symbol, conId


class _Ticker:
    def __init__(self, c, when):
        self.contract, self.open, self.close, self.time = c, 52.0, 50.0, when

    def marketPrice(self):
        return self.open


class FakeIB:
    def __init__(self, fail_connect=False):
        self.fail_connect, self.qualified, self.connected = fail_connect, [], False

    def connect(self, *a, **k):
        if self.fail_connect:
            raise ConnectionRefusedError("gateway down")
        assert k.get("readonly") is True
        self.connected = True

    def isConnected(self):
        return self.connected

    def disconnect(self):
        self.connected = False

    def reqMarketDataType(self, n):
        assert n == 1

    def qualifyContracts(self, *cs):
        self.qualified.extend(c.symbol for c in cs)
        for i, c in enumerate(cs):
            c.conId = 1000 + i
        return list(cs)

    def reqTickers(self, *cs):
        return [_Ticker(c, NOW - dt.timedelta(seconds=5)) for c in cs]


def _home(tmp_path):
    (tmp_path / "universe_2025_2026.txt").write_text(
        (ROOT / "universe_2025_2026.txt").read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def _outbox(home):
    f = home / "outbox" / "2026-12-22.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


def test_a_market_holiday_is_not_scanned_even_though_every_snapshot_looks_fresh(tmp_path):
    home = _home(tmp_path)
    res = run_open_scan(Cfg(home), now_et=NOW, ib_factory=FakeIB, session_check=lambda now: False,
                        sleep=lambda s: None)
    assert res["status"] == "not_session"
    assert not (home / "reports" / ".gapscan_last_open").exists()


def test_an_unknown_session_answer_is_an_error_not_a_scan(tmp_path):
    home = _home(tmp_path)
    res = run_open_scan(Cfg(home), now_et=NOW, ib_factory=FakeIB, session_check=lambda now: None,
                        sleep=lambda s: None)
    assert res["status"] == "error"
    assert not (home / "reports" / ".gapscan_last_open").exists()
    assert any(m["level"] == "error" for m in _outbox(home))


def test_a_dead_gateway_is_reported_to_jarvis_and_does_not_raise(tmp_path):
    home = _home(tmp_path)
    res = run_open_scan(Cfg(home), now_et=NOW, ib_factory=lambda: FakeIB(fail_connect=True),
                        session_check=lambda now: True, sleep=lambda s: None)
    assert res["status"] == "error"
    msgs = _outbox(home)
    assert msgs and msgs[-1]["level"] == "error" and "gateway down" in msgs[-1]["body"]


def test_a_normal_day_scans_and_cached_contracts_are_not_looked_up_again(tmp_path):
    home = _home(tmp_path)
    first = FakeIB()
    res = run_open_scan(Cfg(home), now_et=NOW, ib_factory=lambda: first, session_check=lambda now: True,
                        sleep=lambda s: None)
    assert res["status"] == "ok" and len(first.qualified) == 593
    assert len(res["up_hits"]) == 593  # every fake ticker is +4%
    second = FakeIB()
    run_open_scan(Cfg(home), now_et=NOW, ib_factory=lambda: second, session_check=lambda now: True,
                  sleep=lambda s: None, force=True)
    assert second.qualified == []
