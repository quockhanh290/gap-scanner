"""EXP-27 (pre-registered in EXPERIMENTS.md at commit 96b64b4): can features known before 09:30
select gap-down names bought at the open (hold 5 sessions) that beat buying all of them?"""
import datetime as dt
import glob
import json
import math
import os
import random
import statistics as st
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, r"D:\gap-scanner")
from gapscan.yahoo import fetch_bars  # noqa: E402

PM, HOME, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FEE, SPLIT = 0.0015, "2026-04-30"
FEATS = ["gap", "pm_gap", "open_vs_pm", "pm_trend", "log_pm_dollar_vol", "dist_high60", "dist_low60",
         "ret5", "relvol_prev", "atr_pct", "breadth", "spy_gap"]
drops = Counter()


def daily(sym):
    bars, err = fetch_bars(sym, "2025-08-01", "2026-12-18", HOME)  # cache already filled by EXP-25
    return None if err else {b["date"]: b for b in bars}


spy = daily("SPY")
S = sorted(spy)
ix = {d: i for i, d in enumerate(S)}
events = []
for f in sorted(glob.glob(os.path.join(PM, "*_*.json"))):
    sym, d = os.path.basename(f)[:-5].rsplit("_", 1)
    db = daily(sym)
    if d not in ix or not db:
        drops["no_session_or_daily"] += 1
        continue
    i = ix[d]
    raw = json.load(open(f, encoding="utf-8"))
    pre, rth = [], []
    for b in raw:
        t = dt.datetime.fromisoformat(b["date"])
        if t.date().isoformat() != d:
            continue
        if t.time() < dt.time(9, 30):
            pre.append(b)
        elif t.time() < dt.time(16, 0):
            rth.append((t, b))
    if not rth or rth[0][0].time() != dt.time(9, 30):
        drops["no_0930_bar"] += 1
        continue
    op = rth[0][1]["open"]
    prev = [db[s] for s in S[max(0, i - 61):i] if s in db]
    if len(prev) < 61 or S[i - 1] not in db or d not in db or abs(db[d]["open"] / op - 1) > 0.01:
        drops["short_history_or_open_mismatch"] += 1
        continue
    pc = prev[-1]["close"]
    if pc < 10 or op / pc - 1 > -0.03:
        drops["not_gap"] += 1
        continue
    if not pre:
        drops["no_premarket_bars"] += 1
        continue
    j5 = i + 5
    if j5 >= len(S) or S[j5] not in db:
        drops["no_exit"] += 1
        continue
    last15 = prev[-15:]
    trs = [max(b["high"] - b["low"], abs(b["high"] - a["close"]), abs(b["low"] - a["close"]))
           for a, b in zip(last15, last15[1:])]
    v10 = [b["volume"] for b in prev[-12:-2] if b["volume"]]
    pm_last = pre[-1]["close"]
    events.append({
        "sym": sym, "date": d, "split": "train" if d <= SPLIT else "test",
        "y": (db[S[j5]]["close"] / op - 1 - 2 * FEE) * 100,
        "gap": op / pc - 1, "pm_gap": pm_last / pc - 1, "open_vs_pm": op / pm_last - 1,
        "pm_trend": pm_last / pre[0]["open"] - 1,
        "log_pm_dollar_vol": math.log1p(sum(b["volume"] * b.get("wap", b["close"]) for b in pre)),
        "dist_high60": pc / max(b["high"] for b in prev[-60:]) - 1,
        "dist_low60": pc / min(b["low"] for b in prev[-60:]) - 1,
        "ret5": pc / prev[-6]["close"] - 1,
        "relvol_prev": (prev[-1]["volume"] / st.mean(v10)) if v10 and prev[-1]["volume"] else 1.0,
        "atr_pct": (sum(trs) / 14) / pc,
        "spy_gap": spy[d]["open"] / spy[S[i - 1]]["close"] - 1,
    })
cnt = Counter(e["date"] for e in events)
for e in events:
    e["breadth"] = cnt[e["date"]]

tr = [e for e in events if e["split"] == "train"]
te = [e for e in events if e["split"] == "test"]
Xtr = np.array([[e[k] for k in FEATS] for e in tr], float)
Xte = np.array([[e[k] for k in FEATS] for e in te], float)
mu, sd = Xtr.mean(0), Xtr.std(0)
sd[sd == 0] = 1
Ztr, Zte = (Xtr - mu) / sd, (Xte - mu) / sd
ytr = np.clip(np.array([e["y"] for e in tr]), -30, 30)
A = np.c_[np.ones(len(Ztr)), Ztr]
reg = 10 * np.eye(A.shape[1])
reg[0, 0] = 0
beta = np.linalg.solve(A.T @ A + reg, A.T @ ytr)
str_ = A @ beta
ste = np.c_[np.ones(len(Zte)), Zte] @ beta
cut = np.quantile(str_, 2 / 3)


def summ(rows):
    xs = [r["y"] for r in rows]
    if not xs:
        return {"n": 0}
    byd = defaultdict(list)
    for r in rows:
        byd[r["date"]].append(r["y"])
    return {"n": len(xs), "dates": len(byd), "mean": round(st.mean(xs), 3), "median": round(st.median(xs), 3),
            "win": round(100 * sum(x > 0 for x in xs) / len(xs), 1), "worst": round(min(xs), 2),
            "date_mean": round(st.mean(st.mean(v) for v in byd.values()), 3)}


top_tr = [e for e, s in zip(tr, str_) if s >= cut]
top_te = [e for e, s in zip(te, ste) if s >= cut]
# date-block bootstrap of (mean top - mean all) on test
rng = random.Random(27)
dates = sorted({e["date"] for e in te})
byd_all = defaultdict(list)
byd_top = defaultdict(list)
for e, s in zip(te, ste):
    byd_all[e["date"]].append(e["y"])
    if s >= cut:
        byd_top[e["date"]].append(e["y"])
diffs = []
for _ in range(2000):
    pick = [rng.choice(dates) for _ in dates]
    a = [y for d in pick for y in byd_all[d]]
    t = [y for d in pick for y in byd_top[d]]
    if t:
        diffs.append(st.mean(t) - st.mean(a))
diffs.sort()
ci = (round(diffs[int(0.05 * len(diffs))], 3), round(diffs[int(0.95 * len(diffs)) - 1], 3))
st_all, st_top = summ(te), summ(top_te)
verdict = ("UNG_VIEN" if st_top["mean"] > st_all["mean"] and ci[0] > 0 and st_top["date_mean"] > 0 else "FAIL")

univ = {}
for k in FEATS:
    q1, q2 = np.quantile([e[k] for e in tr], [1 / 3, 2 / 3])
    row = {}
    for s, rows in (("train", tr), ("test", te)):
        g = {"low": [], "mid": [], "high": []}
        for e in rows:
            g["low" if e[k] <= q1 else "mid" if e[k] <= q2 else "high"].append(e["y"])
        row[s] = {b: (round(st.mean(v), 2), len(v)) for b, v in g.items() if v}
    univ[k] = row

res = {"drops": dict(drops), "n_train": len(tr), "n_test": len(te),
       "train_all": summ(tr), "train_top": summ(top_tr), "test_all": st_all, "test_top": st_top,
       "test_diff_ci90_date_bootstrap": ci, "verdict": verdict,
       "coef_std": {k: round(float(b), 3) for k, b in zip(["const"] + FEATS, beta)},
       "univariate_terciles_train_cuts": univ}
assert len(tr) > 300 and len(te) > 400, "sample shrank unexpectedly"
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "univariate_terciles_train_cuts"}, indent=1))
for k, v in univ.items():
    print(f"{k:18} train {v['train']}  |  test {v['test']}")
