"""Point-in-time IBKR news helpers."""

import datetime as dt
import re

UTC = dt.timezone.utc
PROVIDERS = "DJ-N+DJ-RTG+DJ-RTPRO+BRFG+BRFUPDN"


def clean_headline(text: str) -> str:
    return re.sub(r"^\{[^}]*\}", "", text or "").lstrip("!").strip()


def _utc(value: dt.datetime) -> dt.datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def window(items, since_utc: dt.datetime, before_utc: dt.datetime) -> list[dict]:
    since, before = _utc(since_utc), _utc(before_utc)
    kept = []
    for item in items:
        when = _utc(item.time)
        if since < when < before:
            kept.append({"utc": when.strftime("%Y-%m-%d %H:%M"),
                         "prov": item.providerCode, "title": clean_headline(item.headline),
                         "article_id": item.articleId})
    return sorted(kept, key=lambda item: item["utc"])


def fetch(ib, con_id, since_utc, before_utc, n=20) -> list[dict]:
    before = _utc(before_utc)
    start = before.strftime("%Y-%m-%d %H:%M:%S.0")
    end = (before + dt.timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S.0")
    return window(ib.reqHistoricalNews(con_id, PROVIDERS, start, end, n), since_utc, before)


def fetch_bodies(ib, items, limit=5) -> list[dict]:
    bodies = []
    for item in items[:limit]:
        article = ib.reqNewsArticle(item["prov"], item["article_id"])
        bodies.append({"prov": item["prov"], "article_id": item["article_id"],
                       "title": item.get("title"), "article_type": getattr(article, "articleType", None),
                       "text": getattr(article, "articleText", "")})
    return bodies
