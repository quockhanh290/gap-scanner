"""Round 3 runtime, from a real dry run on 2026-12-21: a delisted symbol (IBKR returns None from
qualifyContracts) must not kill the scan, and a quote with no trade today must never count as fresh."""
import datetime as dt
import json
from zoneinfo import ZoneInfo

from gapscan import premarket_run

ET = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 22, 9, 0, tzinfo=ET)


class Cfg:
    ib_host, ib_port, ib_client_id = "127.0.0.1", 4002, 556
    jarvis_url = jarvis_token = None
    account_usd, alloc, stop_frac = 40000.0, 0.15, 0.10

    def __init__(self, home):
        self.home = home


class _T:
    def __init__(self, c, last, close, bid, ask, ts):
        self.contract, self.last, self.close, self.bid, self.ask = c, last, close, bid, ask
        self.lastTimestamp, self.time = ts, NOW.astimezone(UTC)

    def marketPrice(self):
        return self.last if self.last == self.last and self.last is not None else (self.bid + self.ask) / 2


class _Stream:
    high13week = low13week = high26week = low26week = high52week = low52week = None
    halted, dividends = 0, None


class FakeIB:
    def __init__(self):
        self.connected = False

    def connect(self, *a, **k):
        assert k.get("readonly") is True
        self.connected = True

    def isConnected(self):
        return self.connected

    def disconnect(self):
        self.connected = False

    def reqMarketDataType(self, n):
        pass

    def qualifyContracts(self, *cs):
        out = []
        for i, c in enumerate(cs):
            if c.symbol == "KVUE":
                out.append(None)
            else:
                c.conId = 2000 + i
                out.append(c)
        return out

    def reqTickers(self, *cs):
        fresh = NOW.astimezone(UTC) - dt.timedelta(minutes=3)
        table = {"SPY": (725.0, 730.0, 724.9, 725.1, fresh),
                 "AAA": (90.0, 100.0, 89.9, 90.1, fresh),
                 "CCC": (None, 100.0, 70.0, 90.0, None),
                 "DDD": (80.0, 100.0, 79.9, 80.1, fresh),
                 "EEE": (94.0, 100.0, 93.9, 94.1, fresh)}       # no trade today, wide quote: mid = -20%
        return [_T(c, *table[c.symbol]) for c in cs if c.symbol in table]

    def reqMktData(self, *a):
        self.stream = _Stream()
        return self.stream

    def sleep(self, seconds):
        # ib_async delivers streamed ticks only while its own loop runs
        if getattr(self, "stream", None) is not None:
            self.stream.high52week, self.stream.low52week = 120.0, 60.0

    def cancelMktData(self, *a):
        pass

    def reqHistoricalNews(self, *a):
        return []


def test_a_delisted_symbol_is_skipped_and_an_untraded_quote_is_not_a_gap(tmp_path):
    (tmp_path / "universe_2025_2026.txt").write_text("\n".join(["AAA", "KVUE", "CCC"] + [f"F{i:03d}" for i in range(100)]) + "\n", encoding="utf-8")
    res = premarket_run.run_premarket(Cfg(tmp_path), "0900", now_et=NOW, ib_factory=FakeIB,
                                      yahoo_daily=lambda s: [], yahoo_pm_dollar_volume=lambda s, d: None,
                                      consensus_fn=lambda s: None, sleep=lambda s: None)
    assert res["status"] == "ok", res
    assert [i["symbol"] for i in res["items"]] == ["AAA"]
    saved = json.loads((tmp_path / "reports" / "premarket_2026-12-22_0900.json").read_text(encoding="utf-8"))
    assert [i["symbol"] for i in saved["items"]] == ["AAA"]


def test_the_0925_run_stops_enriching_at_0928_and_says_what_it_skipped(tmp_path):
    (tmp_path / "universe_2025_2026.txt").write_text(
        "\n".join(["DDD", "AAA", "EEE"] + [f"F{i:03d}" for i in range(100)]) + "\n", encoding="utf-8")
    now = NOW.replace(minute=25)
    ticks = iter([now.replace(minute=25), now.replace(minute=28, second=1)] + [now.replace(minute=28, second=30)] * 10)
    res = premarket_run.run_premarket(Cfg(tmp_path), "0925", now_et=now, ib_factory=FakeIB,
                                      yahoo_daily=lambda s: [], yahoo_pm_dollar_volume=lambda s, d: None,
                                      consensus_fn=lambda s: None, sleep=lambda s: None, clock=lambda: next(ticks))
    assert res["status"] == "ok", res
    assert [i["symbol"] for i in res["items"]] == ["DDD"]          # deepest gap first, then the clock ran out
    assert res["skipped_for_time"] == ["AAA", "EEE"]
    from gapscan import premarket
    text = premarket.render(res, "0925")
    assert "not checked (time)" in text and "AAA" in text and "EEE" in text


def test_without_an_injected_sleep_the_scan_waits_with_ib_sleep_so_streamed_ranges_arrive(tmp_path):
    (tmp_path / "universe_2025_2026.txt").write_text(
        "\n".join(["AAA"] + [f"F{i:03d}" for i in range(100)]) + "\n", encoding="utf-8")
    res = premarket_run.run_premarket(Cfg(tmp_path), "0900", now_et=NOW, ib_factory=FakeIB,
                                      yahoo_daily=lambda s: [], yahoo_pm_dollar_volume=lambda s, d: None,
                                      consensus_fn=lambda s: None)
    assert res["status"] == "ok", res
    assert res["items"][0]["range"]["high52"] == 120.0 and res["items"][0]["range"]["low52"] == 60.0
