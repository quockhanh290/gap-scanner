"""EXP-25 (pre-registered in EXPERIMENTS.md, commits on vps-port up to bc2a867).
Intraday entry on gap-down names at first 1-min close with fill >= threshold (09:31-15:30 ET),
exits: hold to close of 5th session (no stop) and the bracket variant. Benchmarks M and N.
Data: data_cache_premarket (IBKR 1-min, ET-aware) + Yahoo daily bars (cached). Read-only, no IBKR."""
import datetime as dt
import glob
import json
import os
import statistics as st
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, r"D:\gap-scanner")
from gapscan.yahoo import fetch_bars  # noqa: E402

PM = sys.argv[1]
HOME = sys.argv[2]
OUT = sys.argv[3]
FEE = 0.0015
SPLIT = "2026-04-30"
T0, T_LAST = dt.time(9, 31), dt.time(15, 30)
drops = Counter()


def daily(sym):
    for attempt in range(3):
        bars, err = fetch_bars(sym, "2025-08-01", "2026-12-18", HOME)
        if not err:
            return {b["date"]: b for b in bars}
        time.sleep(2)  # allow-wait
    return None


spy = daily("SPY")
sessions = sorted(spy)
sidx = {d: i for i, d in enumerate(sessions)}

files = sorted(f for f in glob.glob(os.path.join(PM, "*.json")) if "_" in os.path.basename(f))
events = []
cache = {}
for f in files:
    sym, d = os.path.basename(f)[:-5].rsplit("_", 1)
    if d not in sidx:
        drops["not_a_session"] += 1
        continue
    if sym not in cache:
        cache[sym] = daily(sym)
        time.sleep(0.3)  # allow-wait
    db = cache[sym]
    if not db:
        drops["no_daily"] += 1
        continue
    raw = json.load(open(f, encoding="utf-8"))
    bars = []
    for b in raw:
        t = dt.datetime.fromisoformat(b["date"])
        if dt.time(9, 30) <= t.time() < dt.time(16, 0) and t.date().isoformat() == d:
            bars.append({**b, "t": t})
    if not bars or bars[0]["t"].time() != dt.time(9, 30):
        drops["no_0930_bar"] += 1
        continue
    i = sidx[d]
    prev_d = sessions[i - 1]
    if prev_d not in db or d not in db:
        drops["daily_missing_prev_or_day"] += 1
        continue
    op = bars[0]["open"]
    if abs(db[d]["open"] / op - 1) > 0.01:
        drops["open_mismatch_gt1pct"] += 1
        continue
    pc = db[prev_d]["close"]
    gap = op / pc - 1
    if pc < 10 or gap > -0.03:
        drops["not_gap_down_3pct_or_px_lt10"] += 1
        continue
    # ATR14 (simple mean TR over 14 sessions before d)
    prior = [db[s] for s in sessions[max(0, i - 15):i] if s in db]
    atr = None
    if len(prior) == 15:
        trs = [max(b["high"] - b["low"], abs(b["high"] - a["close"]), abs(b["low"] - a["close"]))
               for a, b in zip(prior, prior[1:])]
        atr = sum(trs) / 14

    def exit_close(k):
        j = i + k
        if j >= len(sessions) or sessions[j] not in db:
            return None, None
        return db[sessions[j]]["close"], sessions[j]

    ev = {"sym": sym, "date": d, "open": op, "prev_close": pc, "gap": gap, "atr": atr,
          "split": "train" if d <= SPLIT else "test", "bars": bars, "i": i, "db": db}
    ev["x5"], ev["x5_date"] = exit_close(5)
    ev["x3"], _ = exit_close(3)
    ev["x10"], _ = exit_close(10)
    events.append(ev)


def net(entry, exit_):
    return (exit_ / entry - 1 - 2 * FEE) * 100


def entry_for(ev, thr):
    rng = ev["prev_close"] - ev["open"]
    for k, b in enumerate(ev["bars"]):
        if T0 <= b["t"].time() <= T_LAST and (b["close"] - ev["open"]) / rng >= thr - 1e-9:
            return k, b
    return None, None


def bracket(ev, k, entry):
    if ev["atr"] is None:
        return None
    sl = min(b["low"] for b in ev["bars"][:k + 1]) - 0.1 * ev["atr"]
    tp = ev["prev_close"]
    if entry >= tp:
        drops["bracket_entry_at_or_above_tp"] += 1
        return net(entry, entry), "tp_at_entry"
    for b in ev["bars"][k + 1:]:
        if b["low"] <= sl:
            return net(entry, sl), "sl_d0"
        if b["high"] >= tp:
            return net(entry, tp), "tp_d0"
    for n in range(1, 6):
        j = ev["i"] + n
        if j >= len(sessions) or sessions[j] not in ev["db"]:
            return None
        b = ev["db"][sessions[j]]
        if b["open"] <= sl:
            return net(entry, b["open"]), "sl_gap"
        if b["open"] >= tp:
            return net(entry, b["open"]), "tp_gap"
        if b["low"] <= sl:
            return net(entry, sl), "sl"
        if b["high"] >= tp:
            return net(entry, tp), "tp"
        if n == 5:
            return net(entry, b["close"]), "time"
    return None


def stats(rows):
    xs = [r["net"] for r in rows]
    if not xs:
        return {"n": 0}
    pos = sum(x for x in xs if x > 0)
    top5 = sum(sorted(xs, reverse=True)[:5])
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r["net"])
    return {"n": len(xs), "dates": len(by_date), "mean": round(st.mean(xs), 3),
            "median": round(st.median(xs), 3), "win": round(100 * sum(x > 0 for x in xs) / len(xs), 1),
            "worst": round(min(xs), 2), "best": round(max(xs), 2),
            "top5_share_of_total": round(top5 / sum(xs), 2) if sum(xs) > 0 else None,
            "date_mean": round(st.mean(st.mean(v) for v in by_date.values()), 3)}


res = {"drops": dict(drops), "events_clean": len(events),
       "events_by_split": dict(Counter(e["split"] for e in events)), "arms": {}}
# self-check: impossible values
assert all(-0.6 < e["gap"] <= -0.03 for e in events), "gap outside plausible range"

N = [{"date": e["date"], "split": e["split"], "net": net(e["open"], e["x5"])} for e in events if e["x5"]]
res["arms"]["N_all_open_T5"] = {s: stats([r for r in N if r["split"] == s]) for s in ("train", "test")}
for thr in (0.40, 0.30):
    main, M, b3, b10, br, reasons, etimes = [], [], [], [], [], Counter(), []
    for e in events:
        k, b = entry_for(e, thr)
        if b is None or not e["x5"]:
            continue
        etimes.append(b["t"].hour * 60 + b["t"].minute - 570)
        main.append({"date": e["date"], "split": e["split"], "net": net(b["close"], e["x5"])})
        M.append({"date": e["date"], "split": e["split"], "net": net(e["open"], e["x5"])})
        if e["x3"]:
            b3.append({"date": e["date"], "split": e["split"], "net": net(b["close"], e["x3"])})
        if e["x10"]:
            b10.append({"date": e["date"], "split": e["split"], "net": net(b["close"], e["x10"])})
        r = bracket(e, k, b["close"])
        if r:
            br.append({"date": e["date"], "split": e["split"], "net": r[0]})
            reasons[(e["split"], r[1])] += 1
        else:
            drops[f"bracket_unresolved_{int(thr*100)}"] += 1
    tag = f"fill{int(thr*100)}"
    for name, rows in ((f"{tag}_hold5", main), (f"{tag}_M_open_same_events", M), (f"{tag}_bracket", br),
                       (f"{tag}_hold3_descr", b3), (f"{tag}_hold10_descr", b10)):
        res["arms"][name] = {s: stats([r for r in rows if r["split"] == s]) for s in ("train", "test")}
    res["arms"][f"{tag}_bracket"]["exit_reasons"] = {f"{a}:{b}": c for (a, b), c in sorted(reasons.items())}
    res["arms"][f"{tag}_hold5"]["entry_minute_after_open_median"] = st.median(etimes) if etimes else None
    res["arms"][f"{tag}_hold5"]["triggered_share_of_events"] = round(len(main) / len(N), 3)
res["drops"] = dict(drops)


def verdict(arm):
    a, n = res["arms"][arm], res["arms"]["N_all_open_T5"]
    ok = a["train"].get("mean", -1) > 0 and a["test"].get("mean", -1) > 0 and a["test"]["mean"] > n["test"]["mean"]
    return "UNG_VIEN" if ok else "FAIL"


res["verdicts"] = {arm: verdict(arm) for arm in ("fill40_hold5", "fill40_bracket", "fill30_hold5", "fill30_bracket")}
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps(res, indent=1))
