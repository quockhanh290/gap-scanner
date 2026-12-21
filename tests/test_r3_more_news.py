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
    (9, 20, False), (9, 31, True), (10, 1, True), (11, 0, True), (13, 50, True), (16, 30, True),
    (23, 30, True), (1, 59, True), (2, 10, True), (3, 6, True), (3, 8, False), (9, 0, False),
    (15, 58, True), (16, 4, True), (16, 34, True), (16, 36, False), (23, 17, False),
    # every edge: one minute before a start, one inside each end, one after it (winter, 22 Dec 2026)
    (9, 28, False), (9, 29, True), (9, 36, True), (9, 37, False),
    (9, 57, False), (9, 58, True), (10, 5, True), (10, 6, False),
    (10, 17, False), (10, 18, True), (12, 32, True), (12, 33, False),
    (13, 39, False), (13, 40, True), (14, 0, True),
    (17, 29, False), (17, 30, True), (17, 45, True), (17, 46, False),
    (23, 18, True), (3, 7, True), (16, 35, True)])
def test_track1_windows_are_blocked(h, m, blocked):
    assert (more_news.blocked(at(h, m)) is not None) == blocked


@pytest.mark.parametrize("h,m,blocked", [(3, 30, True), (3, 34, True), (3, 35, True), (3, 36, False), (3, 6, True),
                                         (23, 18, True), (23, 17, False), (16, 35, True), (16, 36, False)])
def test_summer_night_window_follows_the_tokyo_clock(h, m, blocked):
    # NKD's last slot is 16:00:30 JST plus its refresh at 16:25 JST: guard until 16:35 JST = 03:35 EDT.
    summer = dt.datetime(2026, 7, 15, h, m, tzinfo=ET)
    assert (more_news.blocked(summer) is not None) == blocked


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
