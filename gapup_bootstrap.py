"""G0b bootstrap - sampling distribution of the cohort mean + paired excess.

Units = nightly cohorts (EXP-16 skeptic checks). Two series per era:
  RAW:    cohort mean net T+20 return (ret_t20 - 0.30% costs)
  EXCESS: cohort mean minus the SAME night's all-universe baseline mean
          (all symbol-days starting that date, close >= $10, T+20 net)
Bootstrap: resample cohorts with replacement, 10,000 draws, seed 42.
Also: distribution of a 60-cohort forward-paper mean under the RAW series.
"""
import json, os, random, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, MIN_PRICE, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp16_bootstrap.json")
N_BOOT = 10000

def pct(sorted_vals, q):
    i = min(len(sorted_vals) - 1, max(0, int(q * len(sorted_vals))))
    return sorted_vals[i]

def boot_stats(series, rng):
    n = len(series)
    means = []
    for _ in range(N_BOOT):
        means.append(st.mean(series[rng.randrange(n)] for _ in range(n)))
    means.sort()
    return {"mean_of_means": round(st.mean(means), 3),
            "ci95": [round(pct(means, 0.025), 3), round(pct(means, 0.975), 3)],
            "p_le_zero": round(100.0 * sum(1 for m in means if m <= 0) / N_BOOT, 2)}

def main():
    rng = random.Random(42)
    report = {}
    for era, cache in ERAS.items():
        cdir = os.path.join(BASE, cache)
        ev_by_date, base_by_date = {}, {}
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            bars = json.load(open(os.path.join(cdir, fn)))
            for ev in find_events(bars):
                r = ev.get("ret_t20")
                if r is not None:
                    ev_by_date.setdefault(ev["date"], []).append(r - COST * 100)
            for i, b in enumerate(bars):
                if b["close"] and b["close"] >= MIN_PRICE and i + 20 < len(bars):
                    base_by_date.setdefault(b["date"], []).append(
                        (bars[i + 20]["close"] / b["close"] - 1) * 100 - COST * 100)
        dates = sorted(d for d in ev_by_date if d in base_by_date)
        raw = [st.mean(ev_by_date[d]) for d in dates]
        excess = [st.mean(ev_by_date[d]) - st.mean(base_by_date[d]) for d in dates]
        rep = {"n_cohorts": len(dates),
               "raw": {"observed_mean": round(st.mean(raw), 3), **boot_stats(raw, rng)},
               "excess": {"observed_mean": round(st.mean(excess), 3), **boot_stats(excess, rng)}}
        # forward-paper: distribution of a 60-cohort mean (RAW)
        n60 = []
        for _ in range(N_BOOT):
            n60.append(st.mean(raw[rng.randrange(len(raw))] for _ in range(60)))
        n60.sort()
        rep["paper60_raw"] = {"ci95": [round(pct(n60, 0.025), 3), round(pct(n60, 0.975), 3)],
                              "median": round(pct(n60, 0.5), 3),
                              "p_le_zero": round(100.0 * sum(1 for m in n60 if m <= 0) / N_BOOT, 2)}
        report[era] = rep
        print(f"\n== {era}: {len(dates)} paired cohorts")
        print(f"   RAW    mean {rep['raw']['observed_mean']:+.3f}%  CI95 {rep['raw']['ci95']}  P(<=0) {rep['raw']['p_le_zero']}%")
        print(f"   EXCESS mean {rep['excess']['observed_mean']:+.3f}%  CI95 {rep['excess']['ci95']}  P(<=0) {rep['excess']['p_le_zero']}%")
        print(f"   PAPER-60 (raw): median {rep['paper60_raw']['median']:+.3f}%  CI95 {rep['paper60_raw']['ci95']}  P(<=0) {rep['paper60_raw']['p_le_zero']}%")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
