"""No silent failures: a failed run or an undelivered Jarvis message must exit non-zero, and undelivered messages are retried."""
import datetime as dt
import json
import logging
import sys
from zoneinfo import ZoneInfo

import pytest

from gapscan import close_run, notify, open_scan, premarket_run
from gapscan.config import Config

ET = ZoneInfo("America/New_York")
T1 = dt.datetime(2026, 12, 22, 17, 50, tzinfo=ET)
T2 = dt.datetime(2026, 12, 23, 9, 0, tzinfo=ET)


class Post:
    def __init__(self, fail=False, status=200):
        self.fail, self.status, self.bodies = fail, status, []

    def __call__(self, url, json=None, headers=None, timeout=None):
        self.bodies.append(json)
        if self.fail:
            raise ConnectionError("jarvis down")
        post = self

        class Response:
            status_code = post.status

            def raise_for_status(self):
                if post.status >= 400:
                    raise RuntimeError(f"HTTP {post.status}")

        return Response()


def cfg(tmp_path, url="http://jarvis.test/gap/ingest"):
    return Config(home=tmp_path, jarvis_url=url, jarvis_token="t")


def unsent(tmp_path):
    path = tmp_path / "outbox" / "unsent.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------- path 2: a failed Jarvis POST is kept and retried ----------

def test_a_failed_post_returns_false_and_the_message_is_kept_for_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    assert notify.send(cfg(tmp_path), "error", "Close scan failed", "boom", T1) is False
    assert [m["title"] for m in unsent(tmp_path)] == ["Close scan failed"]
    day = (tmp_path / "outbox" / "2026-12-22.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(day) == 1 and json.loads(day[0])["title"] == "Close scan failed"


def test_an_http_error_status_also_counts_as_undelivered(tmp_path, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", Post(status=401))
    assert notify.send(cfg(tmp_path), "info", "x", "y", T1) is False
    assert len(unsent(tmp_path)) == 1


def test_the_next_send_delivers_the_backlog_first_then_the_new_message(tmp_path, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    notify.send(cfg(tmp_path), "error", "old one", "a", T1)
    notify.send(cfg(tmp_path), "error", "old two", "b", T1)
    ok = Post()
    monkeypatch.setattr(notify.requests, "post", ok)
    assert notify.send(cfg(tmp_path), "info", "new", "c", T2) is True
    assert [b["title"] for b in ok.bodies] == ["old one", "old two", "new"]
    assert unsent(tmp_path) == []
    assert notify.unsent_count(cfg(tmp_path)) == 0


def test_a_backlog_item_that_fails_again_stays_and_order_is_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    notify.send(cfg(tmp_path), "error", "old", "a", T1)
    notify.send(cfg(tmp_path), "info", "new", "b", T2)
    assert [m["title"] for m in unsent(tmp_path)] == ["old", "new"]
    assert notify.unsent_count(cfg(tmp_path)) == 2


def test_a_delivered_message_logs_its_http_status(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(notify.requests, "post", Post(status=202))
    with caplog.at_level(logging.INFO, logger=notify.LOG.name):
        assert notify.send(cfg(tmp_path), "info", "x", "y", T1) is True
    assert any("202" in r.getMessage() for r in caplog.records)


def test_without_a_jarvis_url_nothing_is_pending(tmp_path, monkeypatch):
    post = Post()
    monkeypatch.setattr(notify.requests, "post", post)
    assert notify.send(cfg(tmp_path, url=None), "info", "x", "y", T1) is True
    assert post.bodies == [] and unsent(tmp_path) == []


def test_the_token_never_lands_in_the_outbox_or_backlog(tmp_path, monkeypatch):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    c = Config(home=tmp_path, jarvis_url="http://jarvis.test/gap/ingest", jarvis_token="SECRET-TOKEN-123")
    notify.send(c, "error", "x", "y", T1)
    for path in (tmp_path / "outbox").iterdir():
        assert "SECRET-TOKEN-123" not in path.read_text(encoding="utf-8")


# ---------- path 1: a caught error must still fail the systemd unit ----------

ENTRY_POINTS = [
    (close_run, "run_close", ["close_run"]),
    (open_scan, "run_open_scan", ["open_scan"]),
    (premarket_run, "run_premarket", ["premarket_run", "0900"]),
]


@pytest.mark.parametrize("module,runner,argv", ENTRY_POINTS, ids=["close", "open", "premarket"])
def test_main_exits_one_when_the_run_reports_an_error(tmp_path, monkeypatch, module, runner, argv):
    monkeypatch.setattr(module, "load_config", lambda: cfg(tmp_path))
    monkeypatch.setattr(module, runner, lambda *a, **k: {"status": "error", "error": "boom"})
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1


@pytest.mark.parametrize("module,runner,argv", ENTRY_POINTS, ids=["close", "open", "premarket"])
def test_main_exits_one_when_a_message_is_still_undelivered(tmp_path, monkeypatch, module, runner, argv):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    notify.send(cfg(tmp_path), "info", "Close scan complete", "ok", T1)
    monkeypatch.setattr(module, "load_config", lambda: cfg(tmp_path))
    monkeypatch.setattr(module, runner, lambda *a, **k: {"status": "ok"})
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exc:
        module.main()
    assert exc.value.code == 1


@pytest.mark.parametrize("status", ["ok", "not_session"])
@pytest.mark.parametrize("module,runner,argv", ENTRY_POINTS, ids=["close", "open", "premarket"])
def test_main_exits_zero_for_a_clean_run(tmp_path, monkeypatch, module, runner, argv, status):
    monkeypatch.setattr(module, "load_config", lambda: cfg(tmp_path))
    monkeypatch.setattr(module, runner, lambda *a, **k: {"status": status})
    monkeypatch.setattr(sys, "argv", argv)
    try:
        module.main()
    except SystemExit as exc:
        assert exc.code in (None, 0)


# ---------- path 3: an error report that itself fails is logged, not swallowed ----------

def test_close_run_logs_when_the_error_report_cannot_be_written(tmp_path, monkeypatch, caplog):
    def broken(*a, **k):
        raise KeyError("SPY")

    def send_raises(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(close_run, "_run_close", broken)
    monkeypatch.setattr(close_run, "send", send_raises)
    with caplog.at_level(logging.ERROR):
        out = close_run.run_close(cfg(tmp_path), now_et=T1)
    assert out["status"] == "error"
    text = " ".join(r.getMessage() + (r.exc_text or "") for r in caplog.records)
    assert "disk full" in text, "the failed error report itself must be logged"


def test_open_scan_logs_when_the_error_report_cannot_be_written(tmp_path, monkeypatch, caplog):
    def send_raises(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(open_scan, "send", send_raises)
    now = dt.datetime(2026, 12, 22, 9, 40, tzinfo=ET)
    with caplog.at_level(logging.ERROR):
        out = open_scan.run_open_scan(cfg(tmp_path), now_et=now, session_check=lambda n: None)
    assert out["status"] == "error"
    text = " ".join(r.getMessage() + (r.exc_text or "") for r in caplog.records)
    assert "disk full" in text, "the failed error report itself must be logged"


def test_premarket_logs_when_the_error_report_cannot_be_written(tmp_path, monkeypatch, caplog):
    def send_raises(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(premarket_run, "send", send_raises)
    with caplog.at_level(logging.ERROR):
        out = premarket_run._error(cfg(tmp_path), T2, RuntimeError("gateway down"))
    assert out["status"] == "error"
    text = " ".join(r.getMessage() + (r.exc_text or "") for r in caplog.records)
    assert "disk full" in text, "the failed error report itself must be logged"


# ---------- a hanging Jarvis costs at most one attempt per send ----------

class Hang:
    def __init__(self, ok_first=0):
        self.calls, self.ok_first = [], ok_first

    def __call__(self, url, json=None, headers=None, timeout=None):
        self.calls.append((json["title"], timeout))
        if len(self.calls) <= self.ok_first:
            class Response:
                status_code = 200

                def raise_for_status(self):
                    pass
            return Response()
        raise TimeoutError("read timed out")


def seed_backlog(tmp_path, monkeypatch, n):
    monkeypatch.setattr(notify.requests, "post", Post(fail=True))
    for i in range(n):
        notify.send(cfg(tmp_path), "info", f"old {i:02d}", "x", T1)
    assert notify.unsent_count(cfg(tmp_path)) == n


def test_with_jarvis_hanging_one_send_makes_one_attempt_and_keeps_everything_in_order(tmp_path, monkeypatch):
    seed_backlog(tmp_path, monkeypatch, 20)
    hang = Hang()
    monkeypatch.setattr(notify.requests, "post", hang)
    assert notify.send(cfg(tmp_path), "error", "new", "y", T2) is False
    assert len(hang.calls) == 1 and hang.calls[0][0] == "old 00"
    assert [m["title"] for m in unsent(tmp_path)] == [f"old {i:02d}" for i in range(20)] + ["new"]


def test_backlog_delivery_stops_at_the_first_failure(tmp_path, monkeypatch):
    seed_backlog(tmp_path, monkeypatch, 5)
    hang = Hang(ok_first=2)
    monkeypatch.setattr(notify.requests, "post", hang)
    assert notify.send(cfg(tmp_path), "error", "new", "y", T2) is False
    assert [c[0] for c in hang.calls] == ["old 00", "old 01", "old 02"]
    assert [m["title"] for m in unsent(tmp_path)] == ["old 02", "old 03", "old 04", "new"]


def test_posts_use_a_short_connect_timeout(tmp_path, monkeypatch):
    hang = Hang(ok_first=1)
    monkeypatch.setattr(notify.requests, "post", hang)
    notify.send(cfg(tmp_path), "info", "x", "y", T1)
    timeout = hang.calls[0][1]
    assert isinstance(timeout, tuple) and timeout[0] <= 3 and timeout[1] <= 10
