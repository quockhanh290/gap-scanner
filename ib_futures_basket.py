#!/usr/bin/env python3
"""EXP-14: first-hour bounce on the 4-index basket (ES/NQ/YM/RTY).
Pulls YM (CBOT) + RTY (CME) stitched 30-min bars (ES/NQ already cached), then:
- per-index: overnight <=-1% trigger -> US1 stats
- correlation of overnight & US1 returns across the 4 (is the basket 4 bets or 1?)
- basket sims in micro $: A) trade every qualifying index 1 micro; B) only when ALL 4 qualify
- tonight 2026-10-30 prints for YM/RTY
"""
import asyncio, json, os, statistics as st
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from ib_async import IB, Future

ET = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_futures")
EXCH = {"ES": "CME", "NQ": "CME", "YM": "CBOT", "RTY": "CME"}
MICRO_MULT = {"ES": 5, "NQ": 2, "YM": 5, "RTY": 5}  # MES/MNQ/MYM/M2K $ per point

def stats(rows):
    return None if not rows else {"n": len(rows), "mean": st.mean(rows), "median": st.median(rows),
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
        q = Future(sym, m, EXCH[sym], currency="USD")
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

def build_days(bars):
    def px(dt):
        return bars.get(dt - timedelta(minutes=30))
    def at(day, h, mi=0):
        return datetime(day.year, day.month, day.day, h, mi, tzinfo=ET)
    out = {}
    for d in sorted({ts.date() for ts in bars}):
        prev, opn, fh, cls = px(at(d, 15, 30)) if False else None, None, None, None
        pc = bars.get(at(d - timedelta(days=1), 15, 30))  # placeholder, fixed below
        # anchors: prev close = close of 15:30 bar of previous SESSION day -> handled by caller pairing
        o = px(at(d, 9, 30)); f = px(at(d, 10, 30)); c = px(at(d, 16))
        if None in (o, f, c):
            continue
        out[d] = {"open": o, "fh": f, "close": c, "close_bar_1530": bars.get(at(d, 15, 30))}
    days = {}
    ds = sorted(out)
    for i in range(1, len(ds)):
        d, p = ds[i], ds[i - 1]
        pc = out[p]["close_bar_1530"]
        if pc is None:
            continue
        days[str(d)] = {"overnight": out[d]["open"] / pc - 1,
                        "us1": out[d]["fh"] / out[d]["open"] - 1,
                        "us1_pts": out[d]["fh"] - out[d]["open"]}
    return days

async def main():
    os.makedirs(CACHE, exist_ok=True)
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=30)
    all_days = {}
    for sym in ["ES", "NQ", "YM", "RTY"]:
        cf = os.path.join(CACHE, f"{sym}_30min.json")
        if os.path.exists(cf):
            bars = {datetime.fromisoformat(k): v for k, v in json.load(open(cf)).items()}
        else:
            bars = await pull(ib, sym)
            json.dump({k.isoformat(): v for k, v in bars.items()}, open(cf, "w"))
        all_days[sym] = build_days(bars)
        q = [d for d in all_days[sym].values() if d["overnight"] <= -0.01]
        s = stats([d["us1"] for d in q])
        print(f"{sym}: {len(all_days[sym])} ngay | dem do du dieu kien n={len(q)} | US1 mean {s['mean']*100:+.2f}% win {s['win']*100:.0f}%")
    ib.disconnect()
    dates = sorted(set.intersection(*[set(v) for v in all_days.values()]))
    print(f"\nNgay chung ca 4: {len(dates)}")
    for a in ["ES", "NQ", "YM", "RTY"]:
        row = []
        for b in ["ES", "NQ", "YM", "RTY"]:
            row.append(f"{corr([all_days[a][d]['us1'] for d in dates], [all_days[b][d]['us1'] for d in dates]):+.2f}")
        print(f"   corr US1 {a}: " + " ".join(row) + "   (ES NQ YM RTY)")
    def basket(mode):
        nights = []
        for d in dates:
            qual = [s for s in all_days if all_days[s][d]["overnight"] <= -0.01]
            if mode == "A" and qual:
                nights.append((d, sum(all_days[s][d]["us1_pts"] * MICRO_MULT[s] for s in qual), len(qual)))
            if mode == "B" and len(qual) == 4:
                nights.append((d, sum(all_days[s][d]["us1_pts"] * MICRO_MULT[s] for s in qual), 4))
        return nights
    for mode, lb in [("A", "Danh moi chi so du dieu kien (1 micro)"), ("B", "Chi danh khi CA 4 cung do (1 micro x4)")]:
        n = basket(mode)
        tot = sum(x[1] for x in n)
        print(f"[{lb}] {len(n)} dem | TB {tot/len(n):+.0f} USD/dem | thang {sum(1 for x in n if x[1]>0)/len(n)*100:.0f}% dem | tong {tot:+.0f} USD | dem xau nhat {min(x[1] for x in n):+.0f} USD")
    t = "2026-10-30"
    print(f"\nToi 30/10 (bo sung YM/RTY):")
    for s in ["YM", "RTY"]:
        d = all_days[s].get(t)
        if d:
            print(f"   {s}: qua dem {d['overnight']*100:+.2f}% | US1 {d['us1']*100:+.2f}% | {'du dieu kien' if d['overnight']<=-0.01 else 'khong du dieu kien'} | 1 micro {d['us1_pts']*MICRO_MULT[s]:+.0f} USD")
    json.dump({"note": "basket sims in stdout; per-index days cached", "dates_common": len(dates)},
              open(os.path.join(BASE, "reports", "futures_basket.json"), "w"))

asyncio.run(main())
