"""SPY is the market benchmark, never a gap-down name: not at 09:00/09:21, not at 09:34, not at 17:50."""
import json

from gapscan.open_scan import run_open_scan
from gapscan.universe import load_universe
from test_open_fill import NOW, ROOT, Cfg, FakeIB


def _universe_with_spy(tmp_path):
    symbols = load_universe(ROOT / "universe_2025_2026.txt")
    text = "\n".join(["SPY", *[s for s in symbols if s != "SPY"]]) + "\n"
    (tmp_path / "universe_2025_2026.txt").write_text(text, encoding="utf-8")
    return [s for s in symbols if s != "SPY"]


def test_the_universe_loader_never_returns_spy(tmp_path):
    _universe_with_spy(tmp_path)
    universe = load_universe(tmp_path / "universe_2025_2026.txt")
    assert universe and "SPY" not in universe


def test_spy_gapping_down_at_the_open_is_not_a_hit(tmp_path):
    others = _universe_with_spy(tmp_path)
    a = others[0]
    res = run_open_scan(Cfg(tmp_path), now_et=NOW,
                        ib_factory=lambda: FakeIB({"SPY": (45.0, 50.0, 46.0), a: (45.0, 50.0, 46.0)}),
                        session_check=lambda now: True, sleep=lambda s: None)
    assert res["status"] == "ok"
    assert [h["symbol"] for h in res["hits"]] == [a]
    book = json.loads((tmp_path / "reports" / "paper_open_book.json").read_text(encoding="utf-8"))
    assert [e["symbol"] for e in book["entries"]] == [a]
