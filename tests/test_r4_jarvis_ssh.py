"""Round 4: Jarvis -> scanner over SSH. Two keys, one forced command, no shell."""
import datetime as dt
import io
import json
import sys
from pathlib import Path

import pytest

from gapscan import jarvis_ssh, paper_open, reasons
from gapscan.config import Config

ET = dt.timezone(dt.timedelta(hours=-5))
NOW = dt.datetime(2026, 12, 21, 9, 10, tzinfo=ET)
GOOD = {"id": "2026-12-21-TECK", "catalyst_type": "earnings", "is_idiosyncratic": True,
        "catalyst_substance": "hard_fact", "magnitude_signal": "large"}
BUY = {"date": "2026-12-21", "symbol": "TECK", "side": "Buy", "qty": 100, "price": 50.9, "fee": 4.95}
SELL = {"date": "2026-12-21", "symbol": "XYZ", "side": "sell", "qty": 10, "price": 12.0}


class News:
    def __init__(self, result=None):
        self.calls, self.result = [], result or {"status": "ok", "headlines": []}

    def __call__(self, cfg, symbol, level):
        self.calls.append((symbol, level))
        return self.result


def run(tmp_path, role, command, payload=None, news=None):
    data = b"" if payload is None else (payload if isinstance(payload, bytes) else json.dumps(payload).encode())
    return jarvis_ssh.dispatch(role, command, data, Config(home=tmp_path), news_fn=news or News(), now_et=NOW)


def files(tmp_path):
    return sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())


def test_read_key_runs_news_with_the_symbol_and_level():
    news = News({"status": "ok", "symbol": "TECK", "headlines": ["x"]})
    code, out = jarvis_ssh.dispatch("read", "news TECK body", b"", Config(home=Path(".")), news_fn=news, now_et=NOW)
    assert code == 0 and out == {"status": "ok", "symbol": "TECK", "headlines": ["x"]}
    assert news.calls == [("TECK", "body")]


@pytest.mark.parametrize("status,code", [("blocked", 1), ("capped", 1), ("error", 1), ("invalid", 2)])
def test_news_exit_code_follows_its_status(tmp_path, status, code):
    assert run(tmp_path, "read", "news TECK back3d", news=News({"status": status}))[0] == code


@pytest.mark.parametrize("command", ["", "   ", "news", "news TECK", "news teck body", "news TECK full",
                                     "news TECK body extra", "news TECK body; rm -rf ~", "news $(id) body",
                                     "bash", "shell", "reason extra", "ping now", "NEWS TECK body",
                                     "news TOOLONGX body", "news 1ABC body"])
def test_bad_commands_are_invalid_and_never_reach_news(tmp_path, command):
    news = News()
    code, out = run(tmp_path, "read", command, news=news)
    assert (code, out["status"]) == (2, "invalid")
    assert news.calls == [] and files(tmp_path) == []


def test_read_key_cannot_write(tmp_path):
    for command, payload in (("reason", GOOD), ("picks", {"fills": [BUY]})):
        code, out = run(tmp_path, "read", command, payload)
        assert (code, out["status"]) == (2, "forbidden")
    assert files(tmp_path) == []


def test_write_key_cannot_fetch_news(tmp_path):
    news = News()
    code, out = run(tmp_path, "write", "news TECK body", news=news)
    assert (code, out["status"]) == (2, "forbidden") and news.calls == []


def test_unknown_role_is_invalid(tmp_path):
    news = News()
    assert run(tmp_path, "admin", "ping", news=news)[0] == 2
    assert run(tmp_path, "admin", "news TECK body", news=news)[1]["status"] == "invalid" and news.calls == []


@pytest.mark.parametrize("role", ["read", "write"])
def test_ping_answers_both_keys(tmp_path, role):
    code, out = run(tmp_path, role, "ping")
    assert code == 0 and out["status"] == "ok" and out["role"] == role
    assert dt.datetime.fromisoformat(out["et"]) == NOW


def test_reason_is_written_where_the_close_run_reads_it(tmp_path):
    code, out = run(tmp_path, "write", "reason", GOOD)
    assert code == 0 and out == {"status": "ok", "written": ["2026-12-21-TECK"]}
    stored = json.loads((tmp_path / "inbox" / "reasons" / "2026-12-21-TECK.json").read_text(encoding="utf-8"))
    assert reasons.validate(stored) == (True, None)
    assert {k: stored[k] for k in GOOD} == GOOD
    assert dt.datetime.fromisoformat(stored["received_et"]) == NOW
    assert files(tmp_path) == ["inbox/reasons/2026-12-21-TECK.json"]     # no temp file left behind


def test_reason_list_is_all_or_nothing(tmp_path):
    second = dict(GOOD, id="2026-12-21-ABC", catalyst_type="vibes")
    code, out = run(tmp_path, "write", "reason", [GOOD, second])
    assert (code, out["status"]) == (2, "invalid")
    assert [e["index"] for e in out["errors"]] == [1]
    assert files(tmp_path) == []


def test_reason_list_writes_every_item(tmp_path):
    second = dict(GOOD, id="2026-12-21-BRK.B", is_idiosyncratic=False, catalyst_type="macro_or_sector_wide")
    code, out = run(tmp_path, "write", "reason", [GOOD, second])
    assert code == 0 and out["written"] == ["2026-12-21-TECK", "2026-12-21-BRK.B"]
    assert len(files(tmp_path)) == 2


@pytest.mark.parametrize("bad_id", ["TECK", "2026-12-21-teck", "2026-13-01-TECK", "2026-12-21-../x",
                                    "../../.ssh/authorized_keys", "2026-12-21-TECK/x", "", 7])
def test_reason_ids_cannot_escape_or_be_malformed(tmp_path, bad_id):
    code, out = run(tmp_path, "write", "reason", dict(GOOD, id=bad_id))
    assert (code, out["status"]) == (2, "invalid") and files(tmp_path) == []


@pytest.mark.parametrize("payload", [b"{not json", b"\xff\xfe", b"", json.dumps([]).encode(),
                                     json.dumps([GOOD] * 21).encode(), json.dumps("x").encode(),
                                     b" " * 65537],
                         ids=["bad-json", "bad-utf8", "empty", "empty-list", "21-items", "string", "too-big"])
def test_bad_reason_payloads_are_invalid(tmp_path, payload):
    code, out = run(tmp_path, "write", "reason", payload)
    assert (code, out["status"]) == (2, "invalid") and files(tmp_path) == []


def test_a_later_reason_replaces_the_earlier_one(tmp_path):
    run(tmp_path, "write", "reason", GOOD)
    run(tmp_path, "write", "reason", dict(GOOD, magnitude_signal="small"))
    stored = json.loads((tmp_path / "inbox" / "reasons" / "2026-12-21-TECK.json").read_text(encoding="utf-8"))
    assert stored["magnitude_signal"] == "small"


def test_picks_from_questrade_fills_mark_buys_only(tmp_path):
    code, out = run(tmp_path, "write", "picks", {"fills": [BUY, SELL]})
    assert code == 0 and out == {"status": "ok", "dates": ["2026-12-21"]}
    stored = json.loads((tmp_path / "inbox" / "picks" / "2026-12-21.json").read_text(encoding="utf-8"))
    assert stored["date"] == "2026-12-21" and stored["ids"] == ["2026-12-21-TECK"]
    assert [f["side"] for f in stored["fills"]] == ["Buy", "Sell"]
    assert files(tmp_path) == ["inbox/picks/2026-12-21.json"]


def test_picks_merge_by_date_without_duplicating_fills(tmp_path):
    run(tmp_path, "write", "picks", {"fills": [BUY]})
    later = dict(BUY, symbol="ABC", price=7.0)
    other_day = dict(BUY, date="2026-12-22")
    code, out = run(tmp_path, "write", "picks", {"fills": [BUY, later, other_day]})
    assert code == 0 and out["dates"] == ["2026-12-21", "2026-12-22"]
    day1 = json.loads((tmp_path / "inbox" / "picks" / "2026-12-21.json").read_text(encoding="utf-8"))
    assert day1["ids"] == ["2026-12-21-ABC", "2026-12-21-TECK"] and len(day1["fills"]) == 2
    day2 = json.loads((tmp_path / "inbox" / "picks" / "2026-12-22.json").read_text(encoding="utf-8"))
    assert day2["ids"] == ["2026-12-22-TECK"]


@pytest.mark.parametrize("bad", [dict(BUY, qty=0), dict(BUY, qty=True), dict(BUY, price=-1),
                                 dict(BUY, date="2026-13-01"), dict(BUY, date="21/12/2026"),
                                 dict(BUY, side="Short"), dict(BUY, symbol="teck"), dict(BUY, symbol="../x"),
                                 dict(BUY, fee=-0.01), {k: v for k, v in BUY.items() if k != "price"}])
def test_one_bad_fill_rejects_the_whole_batch(tmp_path, bad):
    code, out = run(tmp_path, "write", "picks", {"fills": [BUY, bad]})
    assert (code, out["status"]) == (2, "invalid") and out["errors"][0]["index"] == 1
    assert files(tmp_path) == []


@pytest.mark.parametrize("payload", [{}, {"fills": []}, {"fills": [BUY] * 51}, [BUY], {"fills": "x"}])
def test_bad_picks_envelopes_are_invalid(tmp_path, payload):
    code, out = run(tmp_path, "write", "picks", payload)
    assert (code, out["status"]) == (2, "invalid") and files(tmp_path) == []


def test_reason_and_pick_reach_the_paper_book_at_settle(tmp_path):
    paper_open.record_entries(tmp_path, {"status": "ok", "date": "2026-12-21", "hits": [
        {"symbol": "TECK", "open": 50.0, "prev_close": 52.0, "gap_pct": -3.8, "last": 50.0}]})
    assert run(tmp_path, "write", "reason", GOOD)[0] == 0
    assert run(tmp_path, "write", "picks", {"fills": [BUY]})[0] == 0
    book = paper_open.settle_from_disk(tmp_path, "2026-12-21", lambda s, d: [], lambda s: [])
    entry = (book["entries"] if isinstance(book, dict) else book)[0]
    assert entry["picked"] is True and entry["reason"]["catalyst_type"] == "earnings"


def test_main_reads_the_ssh_command_and_prints_one_json_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GAPSCAN_HOME", str(tmp_path))
    monkeypatch.setenv("SSH_ORIGINAL_COMMAND", "reason")
    monkeypatch.setattr(sys, "argv", ["jarvis_ssh", "write"])
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(GOOD).encode())))
    with pytest.raises(SystemExit) as stop:
        jarvis_ssh.main()
    assert stop.value.code == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["written"] == ["2026-12-21-TECK"]
    assert (tmp_path / "inbox" / "reasons" / "2026-12-21-TECK.json").is_file()


def test_main_without_a_role_is_invalid(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("GAPSCAN_HOME", str(tmp_path))
    monkeypatch.setenv("SSH_ORIGINAL_COMMAND", "ping")
    monkeypatch.setattr(sys, "argv", ["jarvis_ssh"])
    with pytest.raises(SystemExit) as stop:
        jarvis_ssh.main()
    assert stop.value.code == 2 and json.loads(capsys.readouterr().out)["status"] == "invalid"


def test_the_module_has_no_shell_no_orders_no_raits():
    src = Path(jarvis_ssh.__file__).read_text(encoding="utf-8")
    for banned in ("subprocess", "os.system", "shell=True", "eval(", "exec(", "/home/raits",
                   "placeOrder", "reqHistoricalData", "shlex"):
        assert banned not in src, banned
