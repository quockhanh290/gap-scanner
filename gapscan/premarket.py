"""Pure pre-market watchlist construction and rendering."""

import datetime as dt
import math
from statistics import mean
from zoneinfo import ZoneInfo

from .orders import render_order

ET = ZoneInfo("America/New_York")
TOP_N = 20


def _positive(value) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


def _fresh(snap: dict, now_et: dt.datetime) -> bool:
    traded = snap.get("last_trade")
    return (traded is not None and traded.tzinfo is not None
            and traded.astimezone(ET).date() == now_et.date()
            and traded.astimezone(ET).time() >= dt.time(4)
            and _positive(snap.get("last")) and _positive(snap.get("prev_close")))


def build_watchlist(snaps, universe, now_et, min_gap=-3.0, min_price=10.0) -> dict:
    if now_et.tzinfo is None:
        raise ValueError("now_et must be timezone-aware")
    now_et = now_et.astimezone(ET)
    fresh_symbols = [symbol for symbol in universe if _fresh(snaps.get(symbol, {}), now_et)]
    items = []
    for symbol in fresh_symbols:
        snap = snaps[symbol]
        gap = (snap["last"] / snap["prev_close"] - 1) * 100
        bid, ask = snap.get("bid"), snap.get("ask")
        spread = ((ask - bid) / ((ask + bid) / 2) * 100
                  if _positive(bid) and _positive(ask) and ask + bid else None)
        if symbol != "SPY" and snap["prev_close"] >= min_price and gap <= min_gap:
            items.append({"symbol": symbol, "prev_close": snap["prev_close"],
                          "pm_last": snap["last"], "pm_gap_pct": gap,
                          "spread_pct": spread})
    items.sort(key=lambda item: (item["pm_gap_pct"], item["symbol"]))
    spy = snaps.get("SPY", {})
    spy_gap = ((spy["last"] / spy["prev_close"] - 1) * 100 if _fresh(spy, now_et) else None)
    return {"date": now_et.date().isoformat(), "items": items, "breadth": len(items),
            "fresh": len(fresh_symbols), "universe_n": len(universe),
            "spy_pm_gap_pct": spy_gap,
            "market": "stock-specific" if len(items) <= 5 else "market-wide"}


def enrich(item, ext, daily_bars, pm_dollar_volume, today, consensus=None) -> dict:
    result = dict(item)
    bars = sorted((bar for bar in daily_bars if bar.get("date", "") < today), key=lambda bar: bar["date"])
    keys = ("high52", "low52", "high26", "low26", "high13", "low13")
    result["range"] = {key: ext.get(key) for key in keys}
    low52 = ext.get("low52")
    result["pct_above_low52"] = ((item["pm_last"] / low52 - 1) * 100 if _positive(low52) else None)
    recent_highs = [bar.get("high") for bar in bars[-60:] if _positive(bar.get("high"))]
    result["dist_high60_pct"] = ((item["prev_close"] / max(recent_highs) - 1) * 100
                                  if len(bars) >= 30 and recent_highs else None)
    result["relvol_prev"] = None
    if bars and _positive(bars[-1].get("volume")):
        prior = [bar["volume"] for bar in bars[-11:-1] if _positive(bar.get("volume"))]
        if prior:
            result["relvol_prev"] = bars[-1]["volume"] / mean(prior)
    result["ret5_pct"] = ((bars[-1]["close"] / bars[-6]["close"] - 1) * 100
                           if len(bars) >= 6 and _positive(bars[-6].get("close")) else None)
    result["pm_dollar_volume"] = pm_dollar_volume
    result["consensus"] = consensus
    flags = []
    if result["relvol_prev"] is not None and result["relvol_prev"] > 2:
        flags.append("HIGH_PREV_VOLUME")
    if pm_dollar_volume is not None and pm_dollar_volume > 100_000_000:
        flags.append("HEAVY_PREMARKET")
    if ext.get("ex_div_date") == today:
        flags.append("EX_DIVIDEND_TODAY")
    if item.get("spread_pct") is not None and item["spread_pct"] > 0.5:
        flags.append("WIDE_SPREAD")
    if ext.get("halted") not in (None, 0, 0.0, False):
        flags.append("HALTED")
    result["flags"] = flags
    return result


def render(watchlist, mode) -> str:
    lines = [f"Pre-market watchlist: {watchlist['market']} ({watchlist['breadth']} gap-downs)"]
    exits_today = watchlist.get("exits_today") or []
    if exits_today:
        lines.append("EXIT TODAY — sell at the close")
        for exit_entry in exits_today:
            details = [f"- {exit_entry['symbol']} {exit_entry['date']} entry {exit_entry['entry']:.2f}"]
            if exit_entry["picked"]:
                details.append("PICKED")
            if exit_entry["B_status"] == "closed":
                details.append("bracket already closed")
            lines.append(" ".join(details))
    skipped_for_time = watchlist.get("skipped_for_time") or []
    if skipped_for_time:
        lines.append("not checked (time): " + " ".join(skipped_for_time))
    if not watchlist["items"]:
        lines.append("no gap-downs")
        if watchlist.get("not_shown"):
            lines.append(f"+{len(watchlist['not_shown'])} more gap-downs not shown")
        return "\n".join(lines)
    for item in watchlist["items"]:
        lines.extend(["", f"{item['symbol']} {item['pm_gap_pct']:.1f}% at {item['pm_last']:.2f}"])
        ranges = item.get("range") or {}
        if ranges.get("low52") is not None and ranges.get("high52") is not None:
            lines.append(f"range: 52w {ranges['low52']:.2f}-{ranges['high52']:.2f}")
        if item.get("flags"):
            lines.append("flags: " + " ".join(item["flags"]))
        cons = item.get("consensus")
        if cons:
            lines.append(f"consensus: {str(cons.get('key', '')).upper()} mean {cons.get('mean')} "
                         f"n {cons.get('n')} target {cons.get('target_mean')}")
        lines.append("news before scan:")
        headlines = item.get("headlines") or []
        lines.extend(f"- {headline['title']}" for headline in headlines)
        if not headlines:
            lines.append("- none")
        if mode == "0925" and item.get("order"):
            lines.append(render_order(item["order"]))
    if watchlist.get("not_shown"):
        lines.append(f"+{len(watchlist['not_shown'])} more gap-downs not shown")
    return "\n".join(lines)
