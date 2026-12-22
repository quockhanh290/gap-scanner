"""Real P&L: Questrade sell fills sent through picks close the matching bought position in the book."""
import json

import pytest

from gapscan import jarvis_ssh, paper_open
from gapscan.config import Config
from test_book_fill_mark import DAY, book_with, entry, m
from test_picks_order_time import FINAL_FILL, NOW

LATER = "2026-12-29"


def fill(side, qty, price, date=DAY, fee=None, symbol="AAA", order_time="10:02"):
    f = {"date": date, "symbol": symbol, "side": side, "qty": qty, "price": price, "order_time": order_time}
    if fee is not None:
        f["fee"] = fee
    return f


def closed_entry(date=DAY):
    e = entry(b_open=False, fill=dict(FINAL_FILL))
    e["A"] = {"status": "closed", "exit_date": "2026-12-30", "exit_price": 104.0, "reason": "time", "net_pct": 3.7}
    e["id"], e["date"] = f"{date}-AAA", date
    return e


def settle(home, *fills, entries=None):
    assert jarvis_ssh.dispatch("write", "picks", json.dumps({"fills": list(fills)}).encode(),
                               Config(home=home), now_et=NOW)[0] == 0
    path = home / "reports" / "paper_open_book.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(book_with(*(entries or [closed_entry()]))), encoding="utf-8")
    return paper_open.settle_from_disk(home, "2026-12-31", lambda s, d: [m(10, 30, 99.0)], lambda s: [])


def by_date(book):
    return {e["date"]: e for e in book["entries"]}


def test_a_full_sale_books_realized_dollars_net_of_buy_and_sell_fees(tmp_path):
    book = settle(tmp_path, fill("Buy", 100, 100.0, fee=1.0), fill("Sell", 100, 105.0, date=LATER, fee=1.0))
    sold = book["entries"][0]["real"]["sold"]
    assert sold == {"qty": 100, "price": 105.0, "last_date": LATER, "status": "closed",
                    "realized_usd": 498.0, "realized_pct": 4.98}


def test_a_partial_sale_takes_its_share_of_the_buy_fee(tmp_path):
    book = settle(tmp_path, fill("Buy", 200, 100.0, fee=2.0), fill("Sell", 50, 110.0, date=LATER, fee=1.0))
    sold = book["entries"][0]["real"]["sold"]
    assert sold["status"] == "partial" and sold["qty"] == 50
    assert sold["realized_usd"] == 498.5 and sold["realized_pct"] == 9.97


def test_several_sells_are_qty_weighted_and_the_last_date_is_kept(tmp_path):
    book = settle(tmp_path, fill("Buy", 100, 100.0),
                  fill("Sell", 60, 104.0, date="2026-12-23"), fill("Sell", 40, 109.0, date=LATER))
    sold = book["entries"][0]["real"]["sold"]
    assert sold["price"] == pytest.approx(106.0) and sold["last_date"] == LATER
    assert sold["status"] == "closed" and sold["realized_usd"] == 600.0


def test_a_sell_goes_to_the_latest_bought_position_of_that_symbol_on_or_before_its_date(tmp_path):
    first, second = closed_entry(DAY), closed_entry(LATER)
    book = settle(tmp_path, fill("Buy", 100, 100.0), fill("Buy", 10, 50.0, date=LATER),
                  fill("Sell", 100, 101.0, date="2026-12-23"), fill("Sell", 10, 55.0, date="2026-12-30"),
                  entries=[first, second])
    got = by_date(book)
    assert got[DAY]["real"]["sold"]["realized_usd"] == 100.0
    assert got[LATER]["real"]["sold"]["realized_usd"] == 50.0
    assert book.get("unmatched_sells", []) == []


def test_a_sell_with_no_earlier_bought_position_is_listed_not_dropped(tmp_path):
    stray = fill("Sell", 5, 20.0, date="2026-12-21", symbol="ZZZ")
    book = settle(tmp_path, fill("Buy", 100, 100.0), stray)
    assert "sold" not in book["entries"][0]["real"]
    assert book["unmatched_sells"] == [{k: stray[k] for k in ("date", "symbol", "qty", "price")}]


def test_selling_more_than_was_bought_is_flagged_without_inventing_a_profit(tmp_path):
    book = settle(tmp_path, fill("Buy", 100, 100.0), fill("Sell", 150, 105.0, date=LATER))
    sold = book["entries"][0]["real"]["sold"]
    assert sold["status"] == "oversold" and sold["qty"] == 150
    assert sold["realized_usd"] is None and sold["realized_pct"] is None


def test_a_bought_position_with_no_sells_has_no_sold_block(tmp_path):
    book = settle(tmp_path, fill("Buy", 100, 100.0))
    assert "sold" not in book["entries"][0]["real"]


def test_running_the_close_twice_does_not_double_count(tmp_path):
    settle(tmp_path, fill("Buy", 100, 100.0, fee=1.0), fill("Sell", 100, 105.0, date=LATER, fee=1.0))
    again = paper_open.settle_from_disk(tmp_path, "2026-12-31", lambda s, d: [m(10, 30, 99.0)], lambda s: [])
    assert again["entries"][0]["real"]["sold"]["realized_usd"] == 498.0
    saved = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert saved["entries"][0]["real"]["sold"]["realized_usd"] == 498.0


def test_the_book_command_shows_unmatched_sells_to_jarvis(tmp_path):
    stray = fill("Sell", 5, 20.0, date="2026-12-21", symbol="ZZZ")
    settle(tmp_path, fill("Buy", 100, 100.0), stray)
    code, out = jarvis_ssh.dispatch("read", "book", b"", Config(home=tmp_path), now_et=NOW)
    assert code == 0 and out["unmatched_sells"] == [{k: stray[k] for k in ("date", "symbol", "qty", "price")}]


def test_the_book_command_shows_an_empty_unmatched_list_for_an_old_book(tmp_path):
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "paper_open_book.json").write_text(json.dumps(book_with(closed_entry())), encoding="utf-8")
    code, out = jarvis_ssh.dispatch("read", "book", b"", Config(home=tmp_path), now_et=NOW)
    assert code == 0 and out["unmatched_sells"] == []


def test_a_rerun_lists_an_unmatched_sell_once(tmp_path):
    stray = fill("Sell", 5, 20.0, date="2026-12-21", symbol="ZZZ")
    settle(tmp_path, fill("Buy", 100, 100.0), stray)
    again = paper_open.settle_from_disk(tmp_path, "2026-12-31", lambda s, d: [m(10, 30, 99.0)], lambda s: [])
    assert len(again["unmatched_sells"]) == 1
