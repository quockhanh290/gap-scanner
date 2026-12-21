"""Pure order suggestions for manual entry; this module never places orders."""

import math

from .calendar import nth_session_after


def suggest_order(ref_price, prev_close, today, account=40000.0, alloc=0.15, stop_frac=0.10) -> dict:
    shares = math.floor(account * alloc / ref_price)
    return {"limit": round(ref_price, 2), "shares": shares,
            "notional": round(shares * ref_price, 2),
            "exit_date": nth_session_after(today, 5), "tp": round(prev_close, 2),
            "sl": round(ref_price * (1 - stop_frac), 2)}


def render_order(order: dict) -> str:
    return (f"BUY LMT {order['limit']:.2f} | {order['shares']} sh | "
            f"TP {order['tp']:.2f} | SL {order['sl']:.2f} | exit {order['exit_date']}")
