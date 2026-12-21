"""Round 3: the Jarvis 'read more news' button — validated, kept out of Track 1 slots, capped, read-only."""
import datetime as dt
import json
from zoneinfo import ZoneInfo

import pytest

from gapscan import more_news

ET = ZoneInfo("America/New_York")


def at(h, m, day=22):
    return dt.datetime(2026, 12, day, h, m, tzinfo=ET)


@pytest.mark.parametrize("h,m,blocked", [
    (9, 20, False), (9, 31, True), (10, 1, True), (11, 0, True), (13, 50, True), (16, 30, False),
    (23, 30, True), (1, 59, True), (2, 10, False), (9, 0, False), (15, 58, False)])
def test_track1_windows_are_blocked(h, m, blocked):
    assert (more_news.blocked(at(h, m)) is not None) == blocked


class Cfg:
    ib_host, ib_port, more_news_client_id, ib_client_id = "127.0.0.1", 4002, 558, 556
    jarvis_url = jarvis_token = None

    def __init__(self, home):
        self.home = home


class _N:
    def __init__(self, i):
        self.time = dt.datetime(2026, 12, 22, 13, 0) - dt.timedelta(minutes=i)
        self.headline, self.providerCode, self.articleId = f"{{A:1:L:en}}Headline {i}", "DJ-N", f"A{i}"


class FakeIB:
    instances = []

    def __init__(self):
        self.kw, self.qualified, self.articles = None, [], []
        FakeIB.instances.append(self)

    def connect(self, host, port, **kw):
        self.kw = kw

    def isConnected(self):
        return True

    def disconnect(self):
        pass

    def qualifyContracts(self, *cs):
        self.qualified.extend(cs)
        for c in cs:
            c.conId = 5111
        return list(cs)

    def reqHistoricalNews(self, *a):
        return [_N(i) for i in range(8)]

    def reqNewsArticle(self, prov, aid):
        self.articles.append(aid)

        class A:
            articleType, articleText = 0, "full text"
        return A()


def run(tmp_path, symbol="BMY", level="body", now=None):
    FakeIB.instances.clear()
    return more_news.run_more_news(Cfg(tmp_path), symbol, level, now_et=now or at(9, 10),
                                   ib_factory=FakeIB, state_dir=tmp_path)


def test_bad_input_is_refused_before_any_connection(tmp_path):
    for sym, lvl in (("../x", "body"), ("BMY; rm", "body"), ("BMY", "shell")):
        assert run(tmp_path, sym, lvl)["status"] == "invalid"
    assert FakeIB.instances == []


def test_blocked_inside_a_slot_without_connecting(tmp_path):
    res = run(tmp_path, now=at(9, 31))
    assert res["status"] == "blocked" and FakeIB.instances == []


def test_body_level_reads_at_most_five_articles_read_only_on_its_own_client_id(tmp_path):
    res = run(tmp_path)
    ib = FakeIB.instances[0]
    assert res["status"] == "ok" and res["symbol"] == "BMY"
    assert ib.kw.get("readonly") is True and ib.kw.get("clientId") == 558
    assert len(ib.qualified) == 1 and len(ib.articles) <= 5
    assert res["headlines"] and not res["headlines"][0]["title"].startswith("{")
    json.dumps(res)


def test_the_daily_cap_is_twenty(tmp_path):
    for _ in range(20):
        assert run(tmp_path, level="back3d")["status"] == "ok"
    assert run(tmp_path, level="back3d")["status"] == "capped"
