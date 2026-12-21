#!/usr/bin/env python3
"""EXP-09 step 1: build per-event premarket feature table.
For each event in reports/premarket_events.json with a bar file in
data_cache_premarket/, extract from 1-min bars (04:00-09:30 ET):
  pre-gap at 07:00 / 08:00 / 09:00 / 09:29 snapshots (last close <= t, vs prev_close)
  trajectory (gap change 07:00->09:00, 08:00->09:29)
  premarket low and recovery-from-low at 09:00 / 09:29
  cumulative premarket volume at 08:00 / 09:29, first trade time, active minutes
Plus NQ futures context from data_cache_futures/NQ_30min.json (30-min closes):
  nq_overnight (prev 16:00 -> 09:30), nq_bounce_from_low into the open.
Output: reports/premarket_features.csv
"""
import csv, json, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))

def snap_close(bars, hh, mm):
    """bars: list of (minute_dt, bar). Last close at or before hh:mm, else None."""
    target = None
    for dt, b in bars:
        if (dt.hour, dt.minute) <= (hh, mm):
            target = b["close"]
        else:
            break
    return target

def cum_vol(bars, hh, mm):
    return sum(b["volume"] for dt, b in bars if (dt.hour, dt.minute) <= (hh, mm))

def main():
    events = json.load(open(os.path.join(BASE, "reports", "premarket_events.json")))
    nq = {datetime.fromisoformat(k): v for k, v in
          json.load(open(os.path.join(BASE, "data_cache_futures", "NQ_30min.json"))).items()}

    def nq_feats(date_str):
        d = datetime.fromisoformat(date_str).date()
        prev = d - timedelta(days=1)
        # walk back to previous weekday-ish session: use the latest 15:30 close before d
        pc = None
        for back in range(1, 5):
            cand = datetime(prev.year, prev.month, prev.day, 15, 30, tzinfo=ET) - timedelta(days=back - 1)
            if cand in nq:
                pc = nq[cand]; prev = cand.date(); break
        lvl_0930 = nq.get(datetime(d.year, d.month, d.day, 9, 0, tzinfo=ET))
        if pc is None or lvl_0930 is None:
            return None, None
        lows = [v for ts, v in nq.items()
                if datetime(prev.year, prev.month, prev.day, 18, 0, tzinfo=ET) <= ts < datetime(d.year, d.month, d.day, 9, 0, tzinfo=ET)]
        if not lows:
            return lvl_0930 / pc - 1, None
        return lvl_0930 / pc - 1, lvl_0930 / min(lows) - 1

    daily = {}
    def gap_day_ohlc(sym, date_str):
        if sym not in daily:
            fp = os.path.join(BASE, "data_cache_2025_2026", f"{sym}.json")
            daily[sym] = {r["date"]: r for r in json.load(open(fp))} if os.path.exists(fp) else {}
        return daily[sym].get(date_str)

    rows = []
    for e in events:
        fp = os.path.join(BASE, "data_cache_premarket", f"{e['symbol']}_{e['date']}.json")
        if not os.path.exists(fp):
            continue
        raw = json.load(open(fp))
        bars = []
        for b in raw:
            dt = datetime.fromisoformat(b["date"])
            if dt.hour < 9 or (dt.hour == 9 and dt.minute < 30):
                if dt.hour >= 4:
                    bars.append((dt, b))
        bars.sort(key=lambda x: x[0])
        if not bars:
            continue
        pc = e["prev_close"]
        c0700 = snap_close(bars, 7, 0); c0800 = snap_close(bars, 8, 0)
        c0900 = snap_close(bars, 9, 0); c0929 = snap_close(bars, 9, 29)
        pre_low = min(b["low"] for _, b in bars)
        first_trade = next((dt for dt, b in bars if b["volume"] > 0), None)
        active_min = sum(1 for _, b in bars if b["volume"] > 0)
        g = lambda c: (c / pc - 1) if c else None
        nq_on, nq_bn = nq_feats(e["date"])
        gd = gap_day_ohlc(e["symbol"], e["date"])
        rows.append({
            "entry_open": gd["open"] if gd else None, "entry_close": gd["close"] if gd else None,
            "symbol": e["symbol"], "date": e["date"], "tier": e["tier"], "group": e["group"],
            "n_forward": e["n_forward"], "fully_labeled": int(e["n_forward"] >= 60),
            "gap_pct": e["gap_pct"], "recovery_sessions": e["recovery_sessions"],
            "ret_t1": e["ret_t1"], "ret_t5": e["ret_t5"], "ret_t20": e["ret_t20"],
            "pre_gap_0700": g(c0700), "pre_gap_0800": g(c0800), "pre_gap_0900": g(c0900), "pre_gap_0929": g(c0929),
            "traj_07_09": (g(c0900) - g(c0700)) if c0700 and c0900 else None,
            "traj_08_0929": (g(c0929) - g(c0800)) if c0800 and c0929 else None,
            "pre_low_gap": pre_low / pc - 1,
            "rec_from_low_0900": (c0900 / pre_low - 1) if c0900 else None,
            "rec_from_low_0929": (c0929 / pre_low - 1) if c0929 else None,
            "vol_0800": cum_vol(bars, 8, 0), "vol_0929": cum_vol(bars, 9, 29),
            "first_trade_min": (first_trade.hour * 60 + first_trade.minute) if first_trade else None,
            "active_min": active_min,
            "nq_overnight": nq_on, "nq_bounce": nq_bn,
        })
    out = os.path.join(BASE, "reports", "premarket_features.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    full = sum(r["fully_labeled"] for r in rows)
    cov = sum(1 for r in rows if r["pre_gap_0800"] is not None)
    print(f"rows={len(rows)} fully_labeled={full} with_0800_snapshot={cov}")
    print(f"wrote {out}")

if __name__ == "__main__":
    main()
