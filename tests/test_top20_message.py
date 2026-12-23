"""Owner, 2026-12-22: on a market-wide day the messages to Jarvis carried 63 / 58 / 52 gap-downs
(about 490 lines at 09:00). Only the 20 deepest gap-downs go into a message; the rest are counted in one
line. The paper book still records EVERY opening gap-down, because the backtest it is compared with
counts every event (owner: "Cắt tin nhắn thôi").

Ordering stays as it was: deepest gap first, ties by symbol. Choosing the deepest 20 is for length only
(EXP-32: deepest-first has no proven edge over random order)."""
import datetime as dt
import json
from zoneinfo import ZoneInfo

from gapscan import premarket, premarket_run
from gapscan.open_scan import run_open_scan

ET = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
PM_NOW = dt.datetime(2026, 12, 22, 9, 0, tzinfo=ET)
OPEN_NOW = dt.datetime(2026, 12, 22, 9, 34, tzinfo=ET)


class Cfg:
    ib_host, ib_port, ib_client_id = "127.0.0.1", 4002, 556
    jarvis_url = jarvis_token = None
    account_usd, alloc, stop_frac = 40000.0, 0.15, 0.10

    def __init__(self, home):
        self.home = home


def _gap_symbols(n):
    # G00 is the deepest gap; each next one is 0.2 points shallower; all below -3%
    return [f"G{i:02d}" for i in range(n)]


def _pm_last(symbol):
    return 92.0 + int(symbol[1:]) * 0.2          # prev close 100 -> -8.0%, -7.8%, ...


class _PMTicker:
    def __init__(self, c, last, close):
        self.contract, self.last, self.close = c, last, close
        self.bid, self.ask = last - 0.05, last + 0.05
        self.lastTimestamp = PM_NOW.astimezone(UTC) - dt.timedelta(minutes=2)
        self.time = PM_NOW.astimezone(UTC)

    def marketPrice(self):
        return self.last


class _Stream:
    high13week = low13week = high26week = low26week = high52week = low52week = None
    halted, dividends = 0, None


class PMFakeIB:
    instances = []

    def __init__(self):
        self.connected, self.streamed = False, []
        PMFakeIB.instances.append(self)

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
        for i, c in enumerate(cs):
            c.conId = 3000 + i
        return list(cs)

    def reqTickers(self, *cs):
        out = []
        for c in cs:
            if c.symbol == "SPY":
                out.append(_PMTicker(c, 700.0, 702.0))
            elif c.symbol.startswith("G"):
                out.append(_PMTicker(c, _pm_last(c.symbol), 100.0))
            else:
                out.append(_PMTicker(c, 100.0, 100.0))
        return out

    def reqMktData(self, contract, *a):
        self.streamed.append(contract.symbol)
        return _Stream()

    def sleep(self, seconds):
        pass

    def cancelMktData(self, *a):
        pass

    def reqHistoricalNews(self, *a):
        return []


def _run_pm(tmp_path, n_gaps, mode="0900"):
    symbols = _gap_symbols(n_gaps) + [f"F{i:03d}" for i in range(120)]
    (tmp_path / "universe_2025_2026.txt").write_text("\n".join(symbols) + "\n", encoding="utf-8")
    PMFakeIB.instances.clear()
    now = PM_NOW if mode == "0900" else PM_NOW.replace(minute=21)
    res = premarket_run.run_premarket(Cfg(tmp_path), mode, now_et=now, ib_factory=PMFakeIB,
                                      yahoo_daily=lambda s: [], yahoo_pm_dollar_volume=lambda s, d: None,
                                      consensus_fn=lambda s: None, sleep=lambda s: None,
                                      clock=lambda: now)
    return res


def _outbox(home):
    f = home / "outbox" / "2026-12-22.jsonl"
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


def _blocks(text):
    # a stock block starts with "SYMBOL -x.x% at price"
    return [line.split()[0] for line in text.splitlines()
            if line[:1] == "G" and " at " in line and "%" in line]


def test_a_25_gap_premarket_message_shows_the_20_deepest_and_counts_the_other_5(tmp_path):
    res = _run_pm(tmp_path, 25)
    assert res["status"] == "ok", res
    assert res["breadth"] == 25                                     # the header still counts all of them
    assert [i["symbol"] for i in res["items"]] == _gap_symbols(20)  # deepest first
    msg = _outbox(tmp_path)[-1]
    assert _blocks(msg["body"]) == _gap_symbols(20)
    assert "(25 gap-downs)" in msg["body"]
    assert "+5 more gap-downs not shown" in msg["body"]
    for hidden in _gap_symbols(25)[20:]:
        assert hidden not in msg["body"].split()


def test_the_hidden_premarket_gap_downs_stay_in_the_saved_report_but_are_not_enriched(tmp_path):
    res = _run_pm(tmp_path, 25)
    saved = json.loads((tmp_path / "reports" / "premarket_2026-12-22_0900.json").read_text(encoding="utf-8"))
    assert [h["symbol"] for h in saved["not_shown"]] == _gap_symbols(25)[20:]
    assert all("pm_gap_pct" in h for h in saved["not_shown"])
    # only the shown 20 cost a streamed request and a news lookup on the shared Gateway
    assert PMFakeIB.instances[-1].streamed == _gap_symbols(20)


def test_the_0925_message_carries_an_order_only_for_the_20_shown(tmp_path):
    res = _run_pm(tmp_path, 23, mode="0925")
    assert res["status"] == "ok", res
    body = _outbox(tmp_path)[-1]["body"]
    assert body.count("BUY LMT") == 20
    assert "+3 more gap-downs not shown" in body


def test_a_quiet_premarket_day_has_no_more_line_and_nothing_hidden(tmp_path):
    res = _run_pm(tmp_path, 20)
    body = _outbox(tmp_path)[-1]["body"]
    assert _blocks(body) == _gap_symbols(20)
    assert "more gap-downs not shown" not in body
    assert res.get("not_shown", []) == []


def test_render_without_a_not_shown_key_still_works_for_an_old_report():
    old = {"market": "stock-specific", "breadth": 1, "items": [
        {"symbol": "TECK", "pm_gap_pct": -5.2, "pm_last": 49.99, "headlines": []}]}
    text = premarket.render(old, "0900")
    assert "TECK -5.2% at 49.99" in text and "more gap-downs not shown" not in text


# ---------------------------------------------------------------- 09:34 opening scan

class _OpenContract:
    def __init__(self, symbol, conId=0):
        self.symbol, self.conId = symbol, conId


class _OpenTicker:
    def __init__(self, c):
        self.contract, self.close = c, 100.0
        self.open = 92.0 + int(c.symbol[1:]) * 0.1 if c.symbol.startswith("G") else 100.0
        self.time = OPEN_NOW - dt.timedelta(seconds=5)

    def marketPrice(self):
        return self.open


class OpenFakeIB:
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
        for i, c in enumerate(cs):
            c.conId = 4000 + i
        return list(cs)

    def reqTickers(self, *cs):
        return [_OpenTicker(c) for c in cs]


def _run_open(tmp_path, n_gaps):
    symbols = _gap_symbols(n_gaps) + [f"F{i:03d}" for i in range(120)]
    (tmp_path / "universe_2025_2026.txt").write_text("\n".join(symbols) + "\n", encoding="utf-8")
    return run_open_scan(Cfg(tmp_path), now_et=OPEN_NOW, ib_factory=OpenFakeIB,
                         session_check=lambda now: True, sleep=lambda s: None)


def test_a_25_gap_open_message_lists_the_20_deepest_and_counts_the_other_5(tmp_path):
    res = _run_open(tmp_path, 25)
    assert res["status"] == "ok", res
    msg = [m for m in _outbox(tmp_path) if m["level"] == "confirm"][-1]
    lines = [line for line in msg["body"].splitlines() if "real gap" in line]
    assert [line.split()[0] for line in lines] == _gap_symbols(20)
    assert "+5 more gap-downs not shown" in msg["body"]
    assert msg["payload"]["hits_total"] == 25
    assert [h["symbol"] for h in msg["payload"]["hits"]] == _gap_symbols(20)


def test_the_paper_book_and_the_saved_report_still_record_every_opening_gap_down(tmp_path):
    _run_open(tmp_path, 25)
    book = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert sorted(e["symbol"] for e in book["entries"] if e["date"] == "2026-12-22") == _gap_symbols(25)
    saved = json.loads((tmp_path / "reports" / "open_2026-12-22.json").read_text(encoding="utf-8"))
    assert len(saved["hits"]) == 25


def test_a_quiet_open_day_has_no_more_line(tmp_path):
    _run_open(tmp_path, 3)
    msg = [m for m in _outbox(tmp_path) if m["level"] == "confirm"][-1]
    assert sum("real gap" in line for line in msg["body"].splitlines()) == 3
    assert "more gap-downs not shown" not in msg["body"]
    assert msg["payload"]["hits_total"] == 3
