#!/usr/bin/env python3
"""EXP-11 v2 — re-measure the futures-lead question on FRESH IBKR futures data.
ES + NQ continuous futures, 30-min bars, last 12 months, pulled live from the Gateway.
Per ET session day: overnight = 16:00 prev -> 09:30 (futures' overnight work),
first hour = 09:30 -> 10:30, rest = 10:30 -> 16:00, session = 09:30 -> 16:00.
Question: after a red overnight, does the cash session systematically continue or reverse?
"""
import asyncio, json, os, statistics as st
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from ib_async import IB, ContFuture

ET = ZoneInfo("America/New_York")
BASE = os.path.dirname(os.path.abspath(__file__))

def stats(rows):
    return None if not rows else {"n": len(rows), "mean": st.mean(rows), "median": st.median(rows),
                                  "win": sum(1 for r in rows if r > 0) / len(rows)}

def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs); vy = sum((y - my) ** 2 for y in ys)
    return cov / (vx * vy) ** 0.5 if vx > 0 and vy > 0 else None

async def pull(ib, sym):
    """Stitch quarterly contracts (CONTFUT rejects endDateTime -> only ~1 month).
    Front contract at date d = earliest expiry still > d + 5 days (standard roll)."""
    from ib_async import Future
    months = ["202512", "202603", "202606", "202609", "202612"]
    tagged = []  # (expiry_date, ts_et, close)
    today = datetime.now(ET).date()
    for m in months:
        q = Future(sym, m, "CME", currency="USD")
        q.includeExpired = True  # details search must include expired contracts
        det = await ib.reqContractDetailsAsync(q)
        if not det:
            continue
        c = det[0].contract
        expiry = datetime.strptime(c.lastTradeDateOrContractMonth, "%Y%m%d").date()
        c.includeExpired = expiry < today  # expired contracts need this to return bars
        # two 3-month chunks ending at expiry (or now for the live contract);
        # end passed as datetime object (UTC) - the string form trips error 10314 on this Gateway
        end0 = expiry if expiry < today else today
        for back in range(2):
            end_d = end0 - timedelta(days=91 * back)
            if expiry >= today and back == 0:
                end_v = ""
            else:
                end_v = datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=ET).astimezone(timezone.utc)
            chunk = await ib.reqHistoricalDataAsync(c, endDateTime=end_v, durationStr="3 M",
                                                    barSizeSetting="30 mins", whatToShow="TRADES", useRTH=False)
            for b in chunk:
                tagged.append((expiry, b.date.astimezone(ET), b.close))
            await asyncio.sleep(2)
    expiries = sorted({e for e, _, _ in tagged})
    bars = {}
    for expiry, ts, close in tagged:
        d = ts.date()
        front = next((e for e in expiries if (e - d).days > 5), None)
        if expiry == front:
            bars[ts] = close
    return bars

def build_days(bars):
    """date(ET) -> dict of anchors from 30-min closes (bar timestamp = bar start)."""
    by_day = {}
    for ts, close in bars.items():
        by_day.setdefault(ts.date(), {})[ts.strftime("%H:%M")] = close
    days = {}
    for d, m in by_day.items():
        if "15:30" in m and "09:00" in m and "10:00" in m:
            days[d] = {"close": m["15:30"], "open_px": m["09:00"], "fh": m["10:00"]}
    out = []
    ds = sorted(days)
    for i in range(1, len(ds)):
        d, p = ds[i], ds[i - 1]
        on = days[d]["open_px"] / days[p]["close"] - 1
        fh = days[d]["fh"] / days[d]["open_px"] - 1
        rest = days[d]["close"] / days[d]["fh"] - 1
        sess = days[d]["close"] / days[d]["open_px"] - 1
        nxt = None
        if i + 1 < len(ds):
            nxt = days[ds[i + 1]]["close"] / days[d]["close"] - 1
        out.append({"date": str(d), "overnight": on, "first_hour": fh, "rest": rest, "session": sess, "next_day": nxt})
    return out

async def main():
    ib = IB()
    await ib.connectAsync("127.0.0.1", 14002, clientId=556, readonly=True, timeout=30)
    res = {"pulled_at": datetime.now(ET).isoformat(), "symbols": {}}
    for sym in ["ES", "NQ"]:
        bars = await pull(ib, sym)
        days = build_days(bars)
        on = [d["overnight"] for d in days]
        e = {"n_days": len(days), "span": [days[0]["date"], days[-1]["date"]],
             "corr_overnight_vs_session": corr(on, [d["session"] for d in days]),
             "corr_overnight_vs_first_hour": corr(on, [d["first_hour"] for d in days]),
             "corr_overnight_vs_rest": corr(on, [d["rest"] for d in days]),
             "buckets": {}}
        for lb, sel in [("on <= -1%", [d for d in days if d["overnight"] <= -0.01]),
                        ("on -1..-0.3%", [d for d in days if -0.01 < d["overnight"] <= -0.003]),
                        ("on ~0", [d for d in days if -0.003 < d["overnight"] < 0.003]),
                        ("on >= +1%", [d for d in days if d["overnight"] >= 0.01])]:
            e["buckets"][lb] = {"n": len(sel), "first_hour": stats([d["first_hour"] for d in sel]),
                                "rest": stats([d["rest"] for d in sel]), "session": stats([d["session"] for d in sel]),
                                "next_day": stats([d["next_day"] for d in sel if d["next_day"] is not None])}
        res["symbols"][sym] = e
        print(f"{sym}: {e['n_days']} ngay ({e['span'][0]} -> {e['span'][1]}) | corr(ON, session) {e['corr_overnight_vs_session']:+.2f} | corr(ON, gio dau) {e['corr_overnight_vs_first_hour']:+.2f} | corr(ON, phan con lai) {e['corr_overnight_vs_rest']:+.2f}")
        for lb, b in e["buckets"].items():
            def f(s):
                return "n/a" if not s else f"mean {s['mean']*100:+.2f}% win {s['win']*100:.0f}%"
            print(f"   [{lb}] n={b['n']} | gio dau {f(b['first_hour'])} | con lai {f(b['rest'])} | ca phien {f(b['session'])} | hom sau {f(b['next_day'])}")
    ib.disconnect()
    json.dump(res, open(os.path.join(BASE, "reports", "futures_lead_v2.json"), "w"), indent=1)

asyncio.run(main())
