#!/usr/bin/env python3
"""EXP-14 addendum: run the first-hour bounce rule over the LAST MONTH (Oct 2026).
Loads cached 30-min bars, appends today's partial session, builds days, and prints
the night-by-night paper ledger for Oct 1-30: per-index qualifiers + basket mode A.
"""
import asyncio, json, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from ib_async import IB, Future

ET = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_futures")
EXCH = {"ES": "CME", "NQ": "CME", "YM": "CBOT", "RTY": "CME"}
MULT = {"ES": 5, "NQ": 2, "YM": 5, "RTY": 5}

def build_days(bars):
    def at(day, h, mi=0):
        return datetime(day.year, day.month, day.day, h, mi, tzinfo=ET)
    out = {}
    for d in sorted({ts.date() for ts in bars}):
        o = bars.get(at(d, 9, 0))
        f = bars.get(at(d, 10, 0))
        c1530 = bars.get(at(d, 15, 30))
        if o is None or f is None:
            continue
        out[d] = {"open": o, "fh": f, "c1530": c1530}
    days = {}
    ds = sorted(out)
    for i in range(1, len(ds)):
        d, p = ds[i], ds[i - 1]
        pc = out[p]["c1530"]
        if pc is None:
            continue
        days[str(d)] = {"overnight": out[d]["open"] / pc - 1,
                        "us1": out[d]["fh"] / out[d]["open"] - 1,
                        "us1_pts": out[d]["fh"] - out[d]["open"],
                        "open": out[d]["open"]}
    return days

async def main():
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=25)
    all_days = {}
    for sym in ["ES", "NQ", "YM", "RTY"]:
        bars = {datetime.fromisoformat(k): v for k, v in json.load(open(os.path.join(CACHE, f"{sym}_30min.json"))).items()}
        c = Future(sym, "202612", EXCH[sym], currency="USD")
        det = await ib.reqContractDetailsAsync(c); c = det[0].contract
        fresh = await ib.reqHistoricalDataAsync(c, endDateTime="", durationStr="3 D",
                                                barSizeSetting="30 mins", whatToShow="TRADES", useRTH=False)
        for b in fresh:
            bars[b.date.astimezone(ET)] = b.close
        all_days[sym] = build_days(bars)
        await asyncio.sleep(1.5)
    ib.disconnect()
    dates = [d for d in sorted(set.intersection(*[set(v) for v in all_days.values()])) if "2026-10-01" <= d <= "2026-10-30"]
    print(f"Phien trong thang 10: {len(dates)} ({dates[0]} -> {dates[-1]})")
    es_first = all_days["ES"][dates[0]]; 
    print("\nSO LENH GIAY THANG 10 — tung dem du dieu kien:")
    tot_idx = {s: 0.0 for s in all_days}; cnt_idx = {s: 0 for s in all_days}; win_idx = {s: 0 for s in all_days}
    totA = 0.0; nightsA = 0; winA = 0; worstA = 0.0
    for d in dates:
        qual = [s for s in all_days if all_days[s][d]["overnight"] <= -0.01]
        if not qual:
            continue
        parts = []
        night = 0.0
        for s in qual:
            x = all_days[s][d]
            usd = x["us1_pts"] * MULT[s]
            parts.append(f"{s} dem{x['overnight']*100:+.1f}% gio1{x['us1']*100:+.2f}%={usd:+.0f}$")
            night += usd; tot_idx[s] += usd; cnt_idx[s] += 1; win_idx[s] += usd > 0
        totA += night; nightsA += 1; winA += night > 0; worstA = min(worstA, night)
        print(f"  {d}: " + " | ".join(parts) + f"  => dem: {night:+.0f} USD")
    print(f"\nTONG THANG 10:")
    for s in all_days:
        if cnt_idx[s]:
            print(f"  {s}: {cnt_idx[s]} dem, thang {win_idx[s]}/{cnt_idx[s]}, tong {tot_idx[s]:+.0f} USD (1 micro)")
    print(f"  RO A (danh moi cua du dieu kien): {nightsA} dem, thang {winA}/{nightsA} dem, tong {totA:+.0f} USD, dem xau nhat {worstA:+.0f} USD")
    allq = [d for d in dates if all(all_days[s][d]['overnight'] <= -0.01 for s in all_days)]
    print(f"  Cach B (ca 4 cung do): {len(allq)} dem {allq}")

asyncio.run(main())
