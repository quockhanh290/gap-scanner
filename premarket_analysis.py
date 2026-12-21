#!/usr/bin/env python3
"""EXP-09 analyses on reports/premarket_features.csv.
1) pre-gap calibration 08:00/09:29 vs realized open gap
2) univariate A-vs-D discrimination (fully labeled only), AUC + medians
3) premarket volume quartiles vs A/D rates
4) enter-at-open (premarket filter, fit on train <2026-05-01) vs wait-for-close,
   yardstick: recovery-to-prev-close if <=20 sessions else T+20 close, -0.30% costs
5) frozen filter precision/recall on test; futures (NQ context) variant layered on top
"""
import csv, json, statistics as st

rows = []
for r in csv.DictReader(open("reports/premarket_features.csv")):
    for k, v in r.items():
        if k in ("symbol", "date", "tier", "group"):
            continue
        r[k] = float(v) if v not in ("", None) else None
    rows.append(r)
full = [r for r in rows if r["fully_labeled"] == 1]
train = [r for r in full if r["date"] < "2026-05-01"]
test = [r for r in full if r["date"] >= "2026-05-01"]
print(f"rows={len(rows)} fully_labeled={len(full)} train={len(train)} test={len(test)}")

def auc(xs, ys):
    """P(x>y) with tie=0.5, xs=group A values, ys=group D values."""
    wins = ties = 0
    for x in xs:
        for y in ys:
            if x > y: wins += 1
            elif x == y: ties += 1
    return (wins + 0.5 * ties) / (len(xs) * len(ys))

def med(v):
    return st.median(v) if v else None

print("\n== 1) CALIBRATION: pre-gap vs realized open gap (pp) ==")
for f in ["pre_gap_0700", "pre_gap_0800", "pre_gap_0900", "pre_gap_0929"]:
    errs = [(r[f] * 100 - r["gap_pct"]) for r in rows if r[f] is not None]
    mae = st.mean(abs(e) for e in errs)
    print(f"  {f}: n={len(errs)} bias {st.mean(errs):+.2f}pp MAE {mae:.2f}pp | within1pp {sum(1 for e in errs if abs(e)<=1)/len(errs)*100:.0f}%")

FEATS = ["pre_gap_0700", "pre_gap_0800", "pre_gap_0900", "pre_gap_0929", "traj_07_09", "traj_08_0929",
         "pre_low_gap", "rec_from_low_0900", "rec_from_low_0929", "vol_0800", "vol_0929",
         "first_trade_min", "active_min", "nq_overnight", "nq_bounce"]
A = [r for r in full if r["group"] == "A"]; D = [r for r in full if r["group"] == "D"]
print(f"\n== 2) A (n={len(A)}) vs D (n={len(D)}) — AUC>0.5 means higher value -> A ==")
for f in FEATS:
    xa = [r[f] for r in A if r[f] is not None]; xd = [r[f] for r in D if r[f] is not None]
    if len(xa) < 20 or len(xd) < 20:
        continue
    print(f"  {f:18s} AUC {auc(xa, xd):.3f} | medA {med(xa):+.4f} medD {med(xd):+.4f}")

print("\n== 3) PREMARKET VOLUME vol_0929 quartiles (fully labeled) ==")
vs = sorted(r["vol_0929"] for r in full if r["vol_0929"] is not None)
qs = [vs[len(vs) // 4], vs[len(vs) // 2], vs[3 * len(vs) // 4]]
for lo, hi, lb in [(0, qs[0], "Q1 smallest"), (qs[0], qs[1], "Q2"), (qs[1], qs[2], "Q3"), (qs[2], float("inf"), "Q4 largest")]:
    g = [r for r in full if r["vol_0929"] is not None and lo <= r["vol_0929"] < hi]
    ar = sum(1 for r in g if r["group"] == "A") / len(g); dr = sum(1 for r in g if r["group"] == "D") / len(g)
    print(f"  {lb}: n={len(g)} A {ar*100:.0f}% D {dr*100:.0f}%")

def outcome(r, entry):
    pc = r["entry_open"] / (1 + r["gap_pct"] / 100)
    ep = r["entry_open"] if entry == "open" else r["entry_close"]
    if ep is None:
        return None
    if r["recovery_sessions"] is not None and r["recovery_sessions"] <= 20:
        return pc / ep - 1 - 0.003
    close_t20 = r["entry_close"] * (1 + r["ret_t20"] / 100)
    return close_t20 / ep - 1 - 0.003

def expectancy(pop, entry):
    os_ = [outcome(r, entry) for r in pop]
    os_ = [o for o in os_ if o is not None]
    return (len(os_), st.mean(os_), med(os_), sum(1 for o in os_ if o > 0) / len(os_)) if os_ else (0, 0, 0, 0)

print("\n== 4) EXPECTANCY (recovery-or-T20 yardstick, net of costs) ==")
for lb, pop in [("train", train), ("test", test), ("all", full)]:
    n, m, md, w = expectancy(pop, "close")
    n2, m2, md2, w2 = expectancy(pop, "open")
    print(f"  {lb}: buy-at-CLOSE n={n} mean {m*100:+.2f}% med {md*100:+.2f}% win {w*100:.0f}% | buy-at-OPEN n={n2} mean {m2*100:+.2f}% med {md2*100:+.2f}% win {w2*100:.0f}%")

def passes(r, t1, t2, t3):
    return (r["traj_08_0929"] is not None and r["traj_08_0929"] >= t1
            and r["rec_from_low_0929"] is not None and r["rec_from_low_0929"] >= t2
            and r["pre_gap_0929"] is not None and r["pre_gap_0929"] >= t3)

best = None
for t1 in (-0.01, 0.0, 0.005):
    for t2 in (0.01, 0.02, 0.03):
        for t3 in (-0.12, -0.10, -0.08):
            pop = [r for r in train if passes(r, t1, t2, t3)]
            n, m, md, w = expectancy(pop, "open")
            if n >= 40 and (best is None or m > best[0]):
                best = (m, t1, t2, t3, n)
_, T1, T2, T3, ntr = best
print(f"\n  Frozen filter (fit on train): traj_08_0929>={T1:+.3f} AND rec_from_low_0929>={T2:.2f} AND pre_gap_0929>={T3:.2f} | train n={ntr}")

def variant(pop, mode):
    if mode == "base":
        return [r for r in pop if passes(r, T1, T2, T3)]
    if mode == "nq_bounce":
        return [r for r in pop if passes(r, T1, T2, T3) and r["nq_bounce"] is not None and r["nq_bounce"] >= 0.003]
    return [r for r in pop if passes(r, T1, T2, T3) and r["nq_overnight"] is not None and r["nq_overnight"] >= -0.005]

print("\n== 5) FILTER ON TEST (buy at open) + futures variants ==")
for mode in ["base", "nq_bounce", "nq_calm"]:
    for lb, pop0 in [("train", train), ("test", test)]:
        pop = variant(pop0, mode)
        n, m, md, w = expectancy(pop, "open")
        ar = sum(1 for r in pop if r["group"] == "A") / len(pop) if pop else 0
        dr = sum(1 for r in pop if r["group"] == "D") / len(pop) if pop else 0
        print(f"  {mode:9s} {lb}: n={n} mean {m*100:+.2f}% med {md*100:+.2f}% win {w*100:.0f}% | A {ar*100:.0f}% D {dr*100:.0f}%")
pop_t = variant(test, "base")
baseA = sum(1 for r in test if r["group"] == "A") / len(test); baseD = sum(1 for r in test if r["group"] == "D") / len(test)
rec = sum(1 for r in pop_t if r["group"] == "A") / max(1, sum(1 for r in test if r["group"] == "A"))
print(f"  test base rates: A {baseA*100:.0f}% D {baseD*100:.0f}% | filter recall of A: {rec*100:.0f}%")
json.dump({"filter": {"traj": T1, "rec_low": T2, "pre_gap": T3}}, open("reports/premarket_filter.json", "w"))
