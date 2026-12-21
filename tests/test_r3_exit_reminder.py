"""Round 3b: on the 5th session the 09:00 message reminds the owner which positions to sell at the close."""
from gapscan import paper_open, premarket


def entry(sym, date, price, picked=False, b="open"):
    return {"id": f"{date}-{sym}", "symbol": sym, "date": date, "entry": price, "prev_close": price * 1.1,
            "picked": picked, "reason": None, "A": {"status": "open"}, "B": {"status": b}}


BOOK = {"entries": [entry("ZZZ", "2026-12-21", 50.0), entry("AAA", "2026-12-21", 59.2, picked=True, b="closed"),
                    entry("BBB", "2026-12-22", 10.0), entry("CCC", "2026-12-18", 20.0)]}


def test_exits_due_on_the_fifth_session_across_christmas():
    due = paper_open.exits_due(BOOK, "2026-12-29")
    assert [d["symbol"] for d in due] == ["AAA", "ZZZ"]           # picked first
    assert due[0]["B_status"] == "closed" and due[0]["picked"] is True
    assert [d["symbol"] for d in paper_open.exits_due(BOOK["entries"], "2026-12-28")] == ["CCC"]
    assert paper_open.exits_due({"entries": []}, "2026-12-29") == []


def _wl(items):
    return {"date": "2026-12-29", "items": items, "breadth": len(items), "fresh": 10, "universe_n": 10,
            "spy_pm_gap_pct": 0.1, "market": "stock-specific",
            "exits_today": paper_open.exits_due(BOOK, "2026-12-29")}


def test_the_reminder_is_shown_even_on_a_day_without_gap_downs():
    text = premarket.render(_wl([]), "0900")
    lines = text.splitlines()
    assert "EXIT TODAY" in lines[1]
    aaa = next(l for l in lines if "AAA" in l)
    assert "2026-12-21" in aaa and "59.20" in aaa and "PICKED" in aaa and "bracket already closed" in aaa
    zzz = next(l for l in lines if "ZZZ" in l)
    assert "PICKED" not in zzz and "bracket already closed" not in zzz
    assert "no gap-downs" in text


def test_no_reminder_section_when_nothing_is_due():
    wl = dict(_wl([]), exits_today=[])
    assert "EXIT TODAY" not in premarket.render(wl, "0900")
