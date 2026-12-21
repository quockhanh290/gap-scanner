#!/usr/bin/env python3
"""EXP-13: anatomy of the 23h futures day — Asia / Europe / US segments.
Reuses the stitched-contract pull from ib_futures_lead; caches 30-min bars for reuse.
Anchors on US session date D (09:30 ET open):
  ASIA  = D-1 18:00 ET -> D 03:00 ET   (~06:00 -> 15:00 ICT, winter)
  EU    = D 03:00 ET   -> D 09:30 ET   (~15:00 -> 21:30 ICT)
  US1   = D 09:30 ET   -> D 10:30 ET
  USR   = D 10:30 ET   -> D 16:00 ET
Questions: per-segment drift/vol; does ASIA lead or get reversed by EU/US;
how much of the overnight move is already done by the Asia close (15:00 ICT)?
"""
import asyncio, json, os, statistics as st
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from ib_async import IB, Future

ET = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_futures")

def stats(rows):
    return None if not rows else {"n": len(rows), "mean": st.mean(rows), "median": st.median(rows),
                                  "sd": st.stdev(rows) if len(rows) > 1 else 0.0,
                                  "win": sum(1 for r in rows if r > 0) / len(rows)}

def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs); vy = sum((y - my) ** 2 for y in ys)
    return cov / (vx * vy) ** 0.5 if vx > 0 and vy > 0 else None

async def pull(ib, sym):
    months = ["202512", "202603", "202606", "202609", "202612"]
    today = datetime.now(ET).date()
    tagged = []
    for m in months:
        q = Future(sym, m, "CME", currency="USD")
        q.includeExpired = True
        det = await ib.reqContractDetailsAsync(q)
        if not det:
            continue
        c = det[0].contract
        expiry = datetime.strptime(c.lastTradeDateOrContractMonth, "%Y%m%d").date()
        c.includeExpired = expiry < today
        end0 = expiry if expiry < today else today
        for back in range(2):
            end_d = end0 - timedelta(days=91 * back)
            end_v = "" if (expiry >= today and back == 0) else datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=ET).astimezone(timezone.utc)
            chunk = await ib.reqHistoricalDataAsync(c, endDateTime=end_v, durationStr="3 M",
                                                    barSizeSetting="30 mins", whatToShow="TRADES", useRTH=False)
            for b in chunk:
                tagged.append((expiry, b.date.astimezone(ET), b.close))
            await asyncio.sleep(2)
    expiries = sorted({e for e, _, _ in tagged})
    bars = {}
    for expiry, ts, close in tagged:
        front = next((e for e in expiries if (e - ts.date()).days > 5), None)
        if expiry == front:
            bars[ts] = close
    return bars

def build_segments(bars):
    """Return list of per-D dicts with segment returns. Price at a boundary = close of the
    30-min bar that STARTS 30 min before it (bar timestamps are bar starts)."""
    def px(dt):  # price at datetime dt (ET) = close of bar starting dt-30m
        return bars.get(dt - timedelta(minutes=30))
    days = []
    seen = sorted({ts.date() for ts in bars})
    for d in seen:
        from datetime import time as T
        def at(day, h, mi=0):
            return datetime(day.year, day.month, day.day, h, mi, tzinfo=ET)
        prev = d - timedelta(days=1)
        p_start = bars.get(at(prev, 18))    # close of the 18:00 reopen bar (17:00-18:00 is the daily halt, no 17:30 bar exists)
        p_asia_end = px(at(d, 3))           # 03:00
        p_open = px(at(d, 9, 30))           # 09:30
        p_us1_end = px(at(d, 10, 30))       # 10:30
        p_close = px(at(d, 16))             # 16:00
        if None in (p_start, p_asia_end, p_open, p_us1_end, p_close):
            continue
        days.append({"date": str(d),
                     "asia": p_asia_end / p_start - 1,
                     "eu": p_open / p_asia_end - 1,
                     "us1": p_us1_end / p_open - 1,
                     "usr": p_close / p_us1_end - 1})
        days[-1]["overnight"] = days[-1]["asia"] + days[-1]["eu"]  # approx (compounding ignored, small)
        days[-1]["overnight_x"] = p_open / p_start - 1
    return days

async def main():
    os.makedirs(CACHE, exist_ok=True)
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=30)
    res = {"experiment": "EXP-13 futures 23h session segments", "symbols": {}}
    for sym in ["ES", "NQ"]:
        cf = os.path.join(CACHE, f"{sym}_30min.json")
        if os.path.exists(cf):
            raw = json.load(open(cf))
            bars = {datetime.fromisoformat(k): v for k, v in raw.items()}
        else:
            bars = await pull(ib, sym)
            json.dump({k.isoformat(): v for k, v in bars.items()}, open(cf, "w"))
        days = build_segments(bars)
        segs = {k: stats([d[k] for d in days]) for k in ["asia", "eu", "us1", "usr"]}
        e = {"n_days": len(days), "span": [days[0]["date"], days[-1]["date"]], "segments": segs,
             "corr_asia_vs_eu": corr([d["asia"] for d in days], [d["eu"] for d in days]),
             "corr_asia_vs_us_total": corr([d["asia"] for d in days], [d["us1"] + d["usr"] for d in days]),
             "corr_eu_vs_us1": corr([d["eu"] for d in days], [d["us1"] for d in days]),
             "corr_asia_vs_overnight": corr([d["asia"] for d in days], [d["overnight_x"] for d in days]),
             "cond": {}}
        for lb, sel in [("asia <= -0.5%", [d for d in days if d["asia"] <= -0.005]),
                        ("asia >= +0.5%", [d for d in days if d["asia"] >= 0.005]),
                        ("overnight <= -1% (den do)", [d for d in days if d["overnight_x"] <= -0.01])]:
            e["cond"][lb] = {"n": len(sel), "eu": stats([d["eu"] for d in sel]),
                             "us1": stats([d["us1"] for d in sel]), "usr": stats([d["usr"] for d in sel])}
        res["symbols"][sym] = e
        print(f"\n{sym}: {e['n_days']} ngay ({e['span'][0]} -> {e['span'][1]})")
        for k in ["asia", "eu", "us1", "usr"]:
            s = segs[k]
            print(f"   {k.upper():<4} mean {s['mean']*100:+.3f}% | sd {s['sd']*100:.2f}% | win {s['win']*100:.0f}%")
        print(f"   corr(ASIA,EU) {e['corr_asia_vs_eu']:+.2f} | corr(ASIA,US) {e['corr_asia_vs_us_total']:+.2f} | corr(ASIA, qua dem) {e['corr_asia_vs_overnight']:+.2f}")
        for lb, c in e["cond"].items():
            def f(s):
                return "n/a" if not s else f"{s['mean']*100:+.2f}% win {s['win']*100:.0f}%"
            print(f"   [{lb}] n={c['n']} -> EU {f(c['eu'])} | US1 {f(c['us1'])} | USR {f(c['usr'])}")
    ib.disconnect()
    json.dump(res, open(os.path.join(BASE, "reports", "futures_segments.json"), "w"), indent=1)

asyncio.run(main())
