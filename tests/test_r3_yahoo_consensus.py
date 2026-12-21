"""Round 3d: fc.yahoo.com answers 404 while handing out the cookie; that must not lose the consensus line."""
import pytest

from gapscan import yahoo


class _R:
    def __init__(self, status, text="", payload=None):
        self.status_code, self.text, self._payload = status, text, payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


PAYLOAD = {"quoteSummary": {"result": [{
    "recommendationTrend": {"trend": [{"period": "0m", "strongBuy": 1, "buy": 6, "hold": 6, "sell": 2, "strongSell": 2},
                                      {"period": "-1m", "strongBuy": 1, "buy": 5, "hold": 7, "sell": 2, "strongSell": 2}]},
    "financialData": {"recommendationKey": "hold", "recommendationMean": {"raw": 2.6},
                      "numberOfAnalystOpinions": {"raw": 17}, "targetMeanPrice": {"raw": 55.1}}}]}}


class _Session:
    def __init__(self, crumb_status=200):
        self.crumb_status = crumb_status

    def get(self, url, **kw):
        if "fc.yahoo.com" in url:
            return _R(404)
        if "getcrumb" in url:
            return _R(self.crumb_status, "abc")
        return _R(200, payload=PAYLOAD)


class _Http:
    def __init__(self, **kw):
        self.kw = kw

    def Session(self):
        return _Session(**self.kw)


def test_the_cookie_page_404_is_normal():
    c = yahoo.consensus("TECK", http=_Http())
    assert c is not None
    assert c["key"] == "hold" and c["mean"] == 2.6 and c["n"] == 17 and c["target_mean"] == 55.1
    assert c["now"]["buy"] == 6 and c["prev"]["hold"] == 7


def test_a_failed_crumb_still_gives_none_not_an_exception():
    assert yahoo.consensus("TECK", http=_Http(crumb_status=401)) is None
