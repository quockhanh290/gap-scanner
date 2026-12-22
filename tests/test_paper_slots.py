"""$50k account, 15% per position = $7,500; paper slots = 6, counted on the paper book (variant B open). Label only, never blocks."""
import json

import pytest

from gapscan import orders, paper_open
from gapscan.config import Config, load_config
from test_book_fill_mark import DAY, book_with, d, entry, m

PREV = "2026-12-21"


def open_b(symbol, date=PREV, b_open=True):
    e = entry(b_open=b_open)
    e["id"], e["symbol"], e["date"] = f"{date}-{symbol}", symbol, date
    return e


def seed(home, *entries):
    (home / "reports").mkdir(parents=True, exist_ok=True)
    (home / "reports" / "paper_open_book.json").write_text(json.dumps(book_with(*entries)), encoding="utf-8")


def hit(symbol, gap):
    return {"symbol": symbol, "open": 100.0 * (1 + gap / 100), "prev_close": 100.0, "last": None,
            "gap_pct": gap, "gap_filled_pct": None}


def result(*hits):
    return {"status": "ok", "date": DAY, "hits": list(hits)}


# ---------- sizing ----------

def test_the_default_account_is_50k_and_a_position_is_7500(tmp_path):
    assert Config().account_usd == 50000.0 and Config().alloc == 0.15
    cfg = load_config({"GAPSCAN_HOME": str(tmp_path)})
    assert cfg.account_usd == 50000.0
    assert load_config({"GAPSCAN_HOME": str(tmp_path), "ACCOUNT_USD": "40000"}).account_usd == 40000.0
    assert orders.suggest_order(45.0, 50.0, DAY, cfg.account_usd, cfg.alloc)["shares"] == 166


def test_book_dollars_use_7500_by_default():
    assert paper_open.POSITION_USD == 7500.0


def test_settle_from_disk_takes_the_position_size_from_the_caller(tmp_path):
    e = entry(alert_at=None)
    seed(tmp_path, e)
    days = [d(x, 104.0, o=101.0, h=104.5, lo=100.5)
            for x in (DAY, "2026-12-23", "2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30")]
    book = paper_open.settle_from_disk(tmp_path, "2026-12-30", lambda s, dt_: [m(9, 37, 100.5, high=101.0)],
                                       lambda s: days, position_usd=10000.0)
    assert book["entries"][0]["A"]["net_usd"] == pytest.approx(370.0)


# ---------- slots ----------

def test_new_entries_take_free_slots_deepest_gap_first_and_the_rest_are_marked_full(tmp_path):
    seed(tmp_path, *[open_b(s) for s in ("A1", "A2", "A3", "A4")], open_b("C1", b_open=False))
    book = paper_open.record_entries(tmp_path, result(hit("XX", -9.0), hit("YY", -6.0), hit("ZZ", -4.0)),
                                     capacity=6)
    slots = {e["symbol"]: e.get("slot") for e in book["entries"] if e["date"] == DAY}
    assert slots == {"XX": "in", "YY": "in", "ZZ": "full"}
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert {e["symbol"]: e.get("slot") for e in saved["entries"] if e["date"] == DAY} == slots


def test_a_full_book_still_records_every_entry(tmp_path):
    seed(tmp_path, *[open_b(f"S{i}") for i in range(6)])
    book = paper_open.record_entries(tmp_path, result(hit("XX", -5.0)), capacity=6)
    new = [e for e in book["entries"] if e["date"] == DAY]
    assert len(new) == 1 and new[0]["slot"] == "full"
    assert new[0]["A"] == {"status": "open"} and new[0]["B"]["status"] == "open"


def test_a_rerun_keeps_existing_slots_and_does_not_count_today_twice(tmp_path):
    seed(tmp_path, *[open_b(f"S{i}") for i in range(5)])
    paper_open.record_entries(tmp_path, result(hit("XX", -5.0)), capacity=6)
    book = paper_open.record_entries(tmp_path, result(hit("XX", -5.0), hit("YY", -4.0)), capacity=6)
    slots = {e["symbol"]: e.get("slot") for e in book["entries"] if e["date"] == DAY}
    assert slots == {"XX": "in", "YY": "full"}


def test_without_a_capacity_no_slot_is_written(tmp_path):
    book = paper_open.record_entries(tmp_path, result(hit("XX", -5.0)))
    assert "slot" not in book["entries"][0]


# ---------- the 09:34 message ----------

def test_the_confirm_line_says_when_paper_slots_are_full(tmp_path):
    from test_open_fill import _run, _symbols

    a, b = _symbols()
    seed(tmp_path, *[open_b(f"S{i}") for i in range(5)])
    _, body, _ = _run(tmp_path, {a: (45.0, 50.0, 46.5), b: (48.0, 50.0, 48.5)})
    by_symbol = {line.split()[0]: line for line in body if line.split()[0] in (a, b)}
    assert not by_symbol[a].endswith("paper slots full (6/6)")
    assert by_symbol[b].endswith(" | paper slots full (6/6)")
    assert "166 sh" in by_symbol[a]
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert {e["symbol"]: e["slot"] for e in saved["entries"] if e["symbol"] in (a, b)} == {a: "in", b: "full"}


def test_entries_marked_full_do_not_occupy_a_slot_later(tmp_path):
    held = [open_b(f"S{i}") for i in range(5)]
    for e in held:
        e["slot"] = "in"
    skipped = [open_b(f"F{i}") for i in range(3)]
    for e in skipped:
        e["slot"] = "full"
    seed(tmp_path, *held, *skipped)
    book = paper_open.record_entries(tmp_path, result(hit("XX", -5.0), hit("YY", -4.0)), capacity=6)
    slots = {e["symbol"]: e["slot"] for e in book["entries"] if e["date"] == DAY}
    assert slots == {"XX": "in", "YY": "full"}


def test_a_rerun_does_not_let_a_full_entry_from_today_take_a_slot(tmp_path):
    seed(tmp_path, *[open_b(f"S{i}") for i in range(6)])
    paper_open.record_entries(tmp_path, result(hit("XX", -5.0)), capacity=6)
    book = paper_open.record_entries(tmp_path, result(hit("XX", -5.0), hit("YY", -4.0)), capacity=6)
    slots = {e["symbol"]: e["slot"] for e in book["entries"] if e["date"] == DAY}
    assert slots == {"XX": "full", "YY": "full"}
