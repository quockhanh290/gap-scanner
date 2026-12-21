#!/usr/bin/env python3
"""Refined breadth test: EXTREME days split by what came BEFORE (causal, no look-ahead).
ISOLATED  = no EXTREME day in the prior 10 sessions (today 2026-10-30 is this type).
CLUSTERED = >=1 EXTREME day in the prior 10 sessions (e.g. Mar 2020 chains).
Question: is the bounce real only for isolated washouts?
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
        try:
            bars = json.load(open(os.path.join(d, fn)))
        except Exception:
            continue
        bars = [b for b in bars if b.get("open") and b.get("close")]
        bars.sort(key=lambda b: b["date"])
        if len(bars) >= 30:
            series[fn[:-5]] = bars
    return series

def breadth_series(series):
    per_date = defaultdict(lambda: [0, 0])
    for bars in series.values():
        for i in range(1, len(bars)):
            pc = bars[i - 1]["close"]
            if not pc:
                continue
            rec = per_date[bars[i]["date"]]
            rec[0] += 1
            if bars[i]["open"] / pc - 1 <= -0.03:
                rec[1] += 1
    return {d: v[1] / v[0] for d, v in per_date.items() if v[0] >= 200}

def stats(rows):
    return None if not rows else {"n": len(rows), "mean": st.mean(rows), "median": st.median(rows),
                                  "win": sum(1 for r in rows if r > 0) / len(rows)}

def run_era(name, sub):
    series = load_cache(sub)
    spy = series["SPY"]
    share = breadth_series(series)
    dates = [b["date"] for b in spy]
    close = {b["date"]: b["close"] for b in spy}
    idx = {d: i for i, d in enumerate(dates)}
    is_ext = {d: share.get(d, 0) >= 0.10 for d in dates}
    def fwd(d, h):
        i = idx[d]
        return None if i + h >= len(dates) else close[dates[i + h]] / close[d] - 1
    groups = {"ISOLATED (0 EXTREME trong 10 phien truoc)": [], "CLUSTERED (>=1 EXTREME trong 10 phien truoc)": []}
    detail = []
    for d in dates:
        if not is_ext[d] or d not in share:
            continue
        i = idx[d]
        prior_ext = sum(1 for j in range(max(0, i - 10), i) if is_ext[dates[j]])
        key = "ISOLATED (0 EXTREME trong 10 phien truoc)" if prior_ext == 0 else "CLUSTERED (>=1 EXTREME trong 10 phien truoc)"
        groups[key].append(d)
        detail.append({"date": d, "share3": round(share[d], 3), "prior_ext_10": prior_ext,
                       "type": "ISOLATED" if prior_ext == 0 else "CLUSTERED",
                       "fwd1": fwd(d, 1), "fwd5": fwd(d, 5), "fwd10": fwd(d, 10)})
    out = {"era": name, "groups": {}, "detail": detail}
    for k, sel in groups.items():
        out["groups"][k] = {f"fwd{h}": stats([r for d in sel if (r := fwd(d, h)) is not None]) for h in [1, 3, 5, 10]}
        out["groups"][k]["n"] = len(sel)
    return out

res = {"split": "EXTREME isolated vs clustered (prior-10 causal)", "eras": [run_era("2025-2026", "data_cache_2025_2026"),
                                                                            run_era("2018-2022", "data_cache_2018_2022")]}
json.dump(res, open(os.path.join(BASE, "reports", "breadth_isolated.json"), "w"), indent=1)
def f(s):
    return "n/a" if not s else f"n={s['n']:<3} mean {s['mean']*100:+.2f}%  med {s['median']*100:+.2f}%  win {s['win']*100:.0f}%"
for e in res["eras"]:
    print(f"\n===== {e['era']} =====")
    for k, v in e["groups"].items():
        print(f"[{k}] n={v['n']}")
        for h in [1, 3, 5, 10]:
            print(f"   fwd{h:<2} {f(v[f'fwd{h}'])}")
    iso = [x for x in e["detail"] if x["type"] == "ISOLATED"]
    print("   -- ngay ISOLATED:", ", ".join(f"{x['date']}(fwd5 {x['fwd5']*100:+.1f}%)" if x["fwd5"] is not None else x["date"] for x in iso))
