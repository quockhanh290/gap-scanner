"""Round 3: the session calendar used for exit dates, and the order suggestion printed in the 09:25 message."""
from gapscan import calendar, orders


def test_holidays_and_weekends_are_not_sessions():
    assert calendar.is_session_day("2026-12-24")
    assert not calendar.is_session_day("2026-12-25")      # Christmas
    assert not calendar.is_session_day("2026-12-26")      # Saturday
    assert not calendar.is_session_day("2027-03-26")      # Good Friday 2027


def test_the_exit_date_skips_christmas():
    assert calendar.nth_session_after("2026-12-21", 5) == "2026-12-29"
    assert calendar.nth_session_after("2026-12-24", 1) == "2026-12-28"


def test_order_suggestion_numbers():
    o = orders.suggest_order(59.20, 64.20, "2026-12-21")
    assert o["limit"] == 59.20 and o["shares"] == 101            # floor(6000 / 59.20)
    assert o["notional"] == round(101 * 59.20, 2)
    assert o["tp"] == 64.20 and o["sl"] == 53.28                 # 59.20 * 0.90
    assert o["exit_date"] == "2026-12-29"


def test_order_respects_account_and_stop_settings():
    o = orders.suggest_order(100.0, 110.0, "2026-12-21", account=20000.0, alloc=0.10, stop_frac=0.05)
    assert o["shares"] == 20 and o["sl"] == 95.0


def test_rendered_order_carries_every_number_the_owner_types_into_questrade():
    text = orders.render_order(orders.suggest_order(59.20, 64.20, "2026-12-21"))
    for part in ("BUY LMT 59.20", "101 sh", "TP 64.20", "SL 53.28", "2026-12-29"):
        assert part in text, part
