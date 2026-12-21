"""G0b skeptic check - COHORT-level analysis (the real bet unit is one night).

Events from gapup_backtest.find_events (identical to EXP-16/19). Events are
grouped by session date into cohorts; per cohort: mean net T+20 return
(ret_t20 - 0.30% costs). Reports cohort distribution, win rate, top-night
contribution, and era-B split halves. Question: does the edge survive when
counted per-night instead of per-event (events cluster on hot days)?
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp16_cohort_check.json")

def main():
    report = {}
    for era, cache in ERAS.items():
        cdir = os.path.join(BASE, cache)
        by_date = {}
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            bars = json.load(open(os.path.join(cdir, fn)))
            for ev in find_events(bars):
                r = ev.get("ret_t20")
                if r is None:
                    continue
                by_date.setdefault(ev["date"], []).append(r - COST * 100)
        dates = sorted(by_date)
        cohorts = [(d, st.mean(v), len(v)) for d, v in by_date.items()]
        means = [c[1] for c in cohorts]
        sizes = [c[2] for c in cohorts]
        tot = sum(means)
        top10 = sum(sorted(means, reverse=True)[:10])
        half = len(cohorts) // 2
        h1 = st.mean([c[1] for c in cohorts[:half]]) if half else None
        h2 = st.mean([c[1] for c in cohorts[half:]]) if half else None
        sem = st.stdev(means) / len(means) ** 0.5 if len(means) > 1 else None
        rep = {"n_cohorts": len(cohorts), "n_events": sum(sizes),
               "events_per_night_mean": round(st.mean(sizes), 1),
               "events_per_night_max": max(sizes),
               "cohort_mean_pct": round(st.mean(means), 3),
               "cohort_median_pct": round(st.median(means), 3),
               "cohort_win_pct": round(100.0 * sum(1 for m in means if m > 0) / len(means), 1),
               "cohort_sd_pct": round(st.stdev(means), 2) if len(means) > 1 else None,
               "t_stat": round(st.mean(means) / sem, 2) if sem else None,
               "top10_nights_share_of_total_pct": round(100.0 * top10 / tot, 1) if tot > 0 else None,
               "best_cohort": [max(cohorts, key=lambda c: c[1])[0], round(max(cohorts, key=lambda c: c[1])[1], 2)],
               "worst_cohort": [min(cohorts, key=lambda c: c[1])[0], round(min(cohorts, key=lambda c: c[1])[1], 2)],
               "split_half_means": [round(h1, 3) if h1 is not None else None,
                                    round(h2, 3) if h2 is not None else None]}
        report[era] = rep
        print(f"\n== {era}: {rep['n_cohorts']} cohorts, {rep['n_events']} events "
              f"(TB {rep['events_per_night_mean']}/dem, max {rep['events_per_night_max']})")
        print(f"   cohort mean {rep['cohort_mean_pct']:+.3f}% med {rep['cohort_median_pct']:+.3f}% "
              f"win {rep['cohort_win_pct']}% sd {rep['cohort_sd_pct']} t={rep['t_stat']}")
        print(f"   top-10 dem chiem {rep['top10_nights_share_of_total_pct']}% tong loi nhuan cohort")
        print(f"   best {rep['best_cohort']} | worst {rep['worst_cohort']} | split-half {rep['split_half_means']}")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
