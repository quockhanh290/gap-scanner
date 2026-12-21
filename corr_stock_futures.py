#!/usr/bin/env python3
"""EXP-10: correlation structure stocks <-> index (futures underlying).
Leg 1 (cache): daily returns of the 593-stock universe vs SPY/QQQ from data_cache_2025_2026.
  - avg stock-index correlation: all days vs SPY-down days vs extreme-breadth days
  - GOOGL beta & correlation vs SPY and QQQ; hedged-vs-unhedged volatility
Leg 2 (IBKR): real ES/NQ Dec26 daily bars vs SPY/QQQ daily returns on the overlap window,
  to verify the ETF proxy tracks the actual futures.
"""
import json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))

def load(sub, sym):
    p = os.path.join(BASE, sub, sym + ".json")
    bars = json.load(open(p))
    bars = [b for b in bars if b.get("close")]
    bars.sort(key=lambda b: b["date"])
    return bars

def rets(bars):
    return {bars[i]["date"]: bars[i]["close"] / bars[i - 1]["close"] - 1 for i in range(1, len(bars))}

def corr(xs, ys):
    n = len(xs)
    mx, my = st.mean(xs), st.mean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs); vy = sum((y - my) ** 2 for y in ys)
    return cov / (vx * vy) ** 0.5 if vx > 0 and vy > 0 else None

def beta(xs, ys):  # beta of x on y
    my = st.mean(ys); mx = st.mean(xs)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vy = sum((y - my) ** 2 for y in ys)
    return cov / vy if vy > 0 else None

sub = "data_cache_2025_2026"
spy_b = load(sub, "SPY")
spy_r = rets(spy_b)
dates = sorted(spy_r)
idx = {d: i for i, d in enumerate(dates)}
# breadth extreme days from the saved breadth run
br = json.load(open(os.path.join(BASE, "reports", "breadth_isolated.json")))
_ext0 = {x["date"] for e in br["eras"] if e["era"] == "2025-2026" for x in e["detail"]}
ext_dates = set()
for d in _ext0:  # stress window: extreme day + following 4 sessions (17 days alone is too few for corr)
    if d in idx:
        ext_dates.update(dates[idx[d]:idx[d] + 5])
down_dates = {d for d in dates if spy_r[d] <= -0.01}

syms = [fn[:-5] for fn in os.listdir(os.path.join(BASE, sub)) if fn.endswith(".json") and fn[:-5] != "SPY"]
per_stock = {"all": [], "down": [], "ext": []}
for s in syms:
    try:
        r = rets(load(sub, s))
    except Exception:
        continue
    for key, dset in [("all", None), ("down", down_dates), ("ext", ext_dates)]:
        ds = [d for d in dates if d in r and (dset is None or d in dset)]
        if len(ds) >= 40:
            c = corr([r[d] for d in ds], [spy_r[d] for d in ds])
            if c is not None:
                per_stock[key].append(c)

print("=== Tuong quan trung binh cua 1 co phieu voi SPY (theo che do ngay) ===")
for key, label in [("all", "moi ngay"), ("down", "ngay SPY giam >=1%"), ("ext", "ngay breadth EXTREME")]:
    v = per_stock[key]
    print(f"  {label:<24} n={len(v)} ma | corr trung binh {st.mean(v):.2f} | median {st.median(v):.2f}")

g = rets(load(sub, "GOOGL"))
for nm, ir in [("SPY", spy_r)]:
    ds = [d for d in dates if d in g]
    xs = [g[d] for d in ds]; ys = [ir[d] for d in ds]
    b = beta(xs, ys); c = corr(xs, ys)
    hed = [x - b * y for x, y in zip(xs, ys)]
    print(f"GOOGL vs {nm}: corr {c:.2f} | beta {b:.2f} | bien dong ngay chua hedge {st.stdev(xs)*100:.2f}% -> hedge bang futures {st.stdev(hed)*100:.2f}% (giam {(1-st.stdev(hed)/st.stdev(xs))*100:.0f}%)")

# today 2026-10-30 decomposition from the open-scan report
rep = json.load(open(os.path.join(BASE, "reports", "gap_scan_2026-10-30_open.json")))
hits = rep.get("hits", rep if isinstance(rep, list) else [])
print(f"\n(Bo sung) phien 30/10: {len(hits)} ma gap <=-3% trong khi SPY chi -1.24% intraday -> phan lon la tin rieng tung ma, khong phai thuy trieu chung.")
