#!/usr/bin/env python3
"""Breadth washout -> index forward returns.
Hypothesis: on days when an extreme share of the universe gaps down hard at the
open, SPY forward returns (1/3/5/10 sessions) beat baseline (capitulation bounce).
Control: SPY down-days split by breadth, to test whether breadth adds anything
beyond 'the index fell today'. Two eras: 2025-26 (Nasdaq cache) + 2018-22 (Yahoo cache).
Survivorship bias: universe = today's top-600 in both eras; breadth is a ratio so
bias is second-order, but results are indicative, not proof.
"""
import json, os, statistics as st
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))

def load_cache(sub):
    d = os.path.join(BASE, sub)
    series = {}
    for fn in os.listdir(d):
        if not fn.endswith(".json"):
            continue
        sym = fn[:-5]
        try:
            bars = json.load(open(os.path.join(d, fn)))
        except Exception:
            continue
        bars = [b for b in bars if b.get("open") and b.get("close")]
        bars.sort(key=lambda b: b["date"])
        if len(bars) >= 30:
            series[sym] = bars
    return series

def breadth_series(series):
    """date -> dict(n_eligible, share3, share5). gap uses each ticker's own prev bar."""
    per_date = defaultdict(lambda: [0, 0, 0])  # eligible, gap<=-3, gap<=-5
    for sym, bars in series.items():
        for i in range(1, len(bars)):
            pc = bars[i - 1]["close"]
            if not pc:
                continue
            g = bars[i]["open"] / pc - 1
            rec = per_date[bars[i]["date"]]
            rec[0] += 1
            if g <= -0.03:
                rec[1] += 1
            if g <= -0.05:
                rec[2] += 1
    return {d: {"elig": v[0], "share3": v[1] / v[0], "share5": v[2] / v[0], "n3": v[1]}
            for d, v in per_date.items() if v[0] >= 200}

def stats(rows):
    if not rows:
        return None
    return {"n": len(rows), "mean": st.mean(rows), "median": st.median(rows),
            "win": sum(1 for r in rows if r > 0) / len(rows)}

def run_era(name, sub):
    series = load_cache(sub)
    spy = series.get("SPY")
    if spy is None:
        return {"era": name, "error": "SPY missing from cache"}
    br = breadth_series(series)
    dates = [b["date"] for b in spy]
    close = {b["date"]: b["close"] for b in spy}
    open_ = {b["date"]: b["open"] for b in spy}
    prev = {dates[i]: dates[i - 1] for i in range(1, len(dates))}
    idx = {d: i for i, d in enumerate(dates)}
    H = [1, 3, 5, 10]
    def fwd(d, h):
        i = idx[d]
        if i + h >= len(dates):
            return None
        return close[dates[i + h]] / close[d] - 1
    def bucket(d):
        s = br[d]["share3"]
        return "EXTREME>=10%" if s >= 0.10 else "HIGH 5-10%" if s >= 0.05 else "MID 2-5%" if s >= 0.02 else "LOW <2%"
    days = [d for d in dates if d in br and d in prev]
    out = {"era": name, "n_days": len(days), "spy_span": [dates[0], dates[-1]], "buckets": {}, "control": {}}
    for bk in ["EXTREME>=10%", "HIGH 5-10%", "MID 2-5%", "LOW <2%", "ALL"]:
        sel = [d for d in days if bk == "ALL" or bucket(d) == bk]
        out["buckets"][bk] = {f"fwd{h}": stats([r for d in sel if (r := fwd(d, h)) is not None]) for h in H}
        out["buckets"][bk]["n"] = len(sel)
    # control: SPY day return <= -1% (open-to-close proxy: use close vs prev close), split by breadth
    down = [d for d in days if close[d] / close[prev[d]] - 1 <= -0.01]
    for label, sel in [("down & EXTREME breadth", [d for d in down if br[d]["share3"] >= 0.10]),
                       ("down & breadth <10%", [d for d in down if br[d]["share3"] < 0.10]),
                       ("down all", down)]:
        out["control"][label] = {f"fwd{h}": stats([r for d in sel if (r := fwd(d, h)) is not None]) for h in H}
        out["control"][label]["n"] = len(sel)
    # today's reference + top extreme days
    ext = sorted(((d, br[d]) for d in days if br[d]["share3"] >= 0.10), key=lambda x: x[0])
    out["extreme_days"] = [{"date": d, "share3": round(b["share3"], 3), "n3": b["n3"],
                            "fwd5": (round(fwd(d, 5), 4) if fwd(d, 5) is not None else None)} for d, b in ext]
    return out

res = {"eras": [run_era("2025-2026", "data_cache_2025_2026"), run_era("2018-2022", "data_cache_2018_2022")]}
os.makedirs(os.path.join(BASE, "reports"), exist_ok=True)
json.dump(res, open(os.path.join(BASE, "reports", "breadth_backtest.json"), "w"), indent=1)

def fmt(s):
    return "  n/a" if not s else f"n={s['n']:<4} mean {s['mean']*100:+.2f}%  med {s['median']*100:+.2f}%  win {s['win']*100:.0f}%"
for e in res["eras"]:
    print(f"\n===== {e['era']} ({e.get('n_days')} ngay, SPY {e.get('spy_span')}) =====")
    if "error" in e:
        print(" ", e["error"]); continue
    for bk, v in e["buckets"].items():
        print(f"[{bk}] n={v['n']}")
        for h in [1, 3, 5, 10]:
            print(f"   fwd{h:<2} {fmt(v[f'fwd{h}'])}")
    print("-- control: ngay SPY giam >=1% --")
    for lb, v in e["control"].items():
        print(f"[{lb}] n={v['n']}")
        for h in [1, 5]:
            print(f"   fwd{h:<2} {fmt(v[f'fwd{h}'])}")
    print("-- cac ngay EXTREME --")
    for x in e["extreme_days"]:
        print(f"   {x['date']}  share3 {x['share3']*100:.1f}%  ({x['n3']} ma)  fwd5 {x['fwd5']}")
