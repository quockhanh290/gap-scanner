"""Round 3: IBKR news is point-in-time by construction, and Jarvis's reasons are validated before use."""
import datetime as dt

from gapscan import news, reasons

UTC = dt.timezone.utc


class _N:
    def __init__(self, t, title, prov="DJ-N", aid="A1"):
        self.time, self.headline, self.providerCode, self.articleId = t, title, prov, aid


SINCE = dt.datetime(2026, 12, 13, 21, 0, tzinfo=UTC)
BEFORE = dt.datetime(2026, 12, 14, 14, 30, tzinfo=UTC)
ITEMS = [
    _N(dt.datetime(2026, 12, 14, 15, 0), "{A:800015:L:en}After the open"),
    _N(dt.datetime(2026, 12, 13, 20, 0), "Before the window"),
    _N(dt.datetime(2026, 12, 14, 14, 30), "Exactly at the cut"),
    _N(dt.datetime(2026, 12, 14, 12, 0, tzinfo=UTC), "!Aware time inside"),
    _N(dt.datetime(2026, 12, 14, 11, 59), "{A:800015:L:en}Trial missed endpoint"),
]


def test_clean_headline():
    assert news.clean_headline("{A:800015:L:en}Micron Falls") == "Micron Falls"
    assert news.clean_headline("!Barclays downgraded Adobe") == "Barclays downgraded Adobe"


def test_window_never_returns_news_at_or_after_the_cut():
    out = news.window(ITEMS, SINCE, BEFORE)
    assert [o["title"] for o in out] == ["Trial missed endpoint", "Aware time inside"]
    assert out[0]["utc"] == "2026-12-14 11:59" and out[0]["prov"] == "DJ-N" and out[0]["article_id"] == "A1"


class FakeIB:
    def __init__(self):
        self.calls, self.articles = [], []

    def reqHistoricalNews(self, con_id, providers, start, end, n):
        self.calls.append((con_id, providers, start, end, n))
        return ITEMS

    def reqNewsArticle(self, prov, aid):
        self.articles.append((prov, aid))

        class A:
            articleType, articleText = 0, "body"
        return A()


def test_fetch_asks_for_the_newest_items_before_the_cut():
    ib = FakeIB()
    out = news.fetch(ib, 5111, SINCE, BEFORE)
    assert ib.calls == [(5111, "DJ-N+DJ-RTG+DJ-RTPRO+BRFG+BRFUPDN", "2026-12-14 14:30:00.0",
                         "2026-12-14 14:31:00.0", 20)]
    assert len(out) == 2


def test_fetch_bodies_is_capped():
    ib = FakeIB()
    items = [{"prov": "DJ-N", "article_id": f"A{i}", "title": "t", "utc": "x"} for i in range(7)]
    news.fetch_bodies(ib, items)
    assert len(ib.articles) == 5


GOOD = {"id": "2026-12-14-BMY", "catalyst_type": "fda_regulatory", "is_idiosyncratic": True,
        "catalyst_substance": "hard_fact", "magnitude_signal": "large", "confidence": 0.9, "notes": "x"}


def test_reason_validation():
    assert reasons.validate(GOOD) == (True, None)
    for bad in (dict(GOOD, catalyst_type="vibes"), dict(GOOD, is_idiosyncratic="yes"),
                {k: v for k, v in GOOD.items() if k != "id"}, dict(GOOD, magnitude_signal="huge"),
                dict(GOOD, is_idiosyncratic=False)):
        ok, err = reasons.validate(bad)
        assert not ok and err
    assert reasons.validate(dict(GOOD, is_idiosyncratic=False, catalyst_type="macro_or_sector_wide"))[0]
    assert len(reasons.CATALYST_TYPES) == 12
