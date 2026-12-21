"""EXP-19 - Filter refinement on G0b (EXP-16) using its own characteristics.

Events/features imported from gapup_backtest.find_events (identical to EXP-16;
base G0b must reproduce A +2.70 / B +5.27 net). Frozen filters:
  F1: close_pos >= 0.6
  F2: F1 and dist_high60 >= -15 (%)
  F3: F1 and rel_vol10 >= 1.2
Baseline per era: all trading days in the same cache (close >= $10, >=20 fwd
bars), T+20 net of 0.30% round-trip cost. Spec in EXPERIMENTS.md EXP-19.
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, MIN_PRICE, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp19_gapup_filters.json")

def s_stats(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return {"n": 0}
    return {"n": len(vals), "mean": round(st.mean(vals), 3),
            "median": round(st.median(vals), 3),
            "win": round(100.0 * sum(1 for v in vals if v > 0) / len(vals), 1)}

def net20(ev):
    r = ev.get("ret_t20")
    return None if r is None else r - COST * 100

FILTERS = {
    "F1_closepos": lambda e: e["close_pos"] is not None and e["close_pos"] >= 0.6,
    "F2_+nearhigh": lambda e: e["close_pos"] is not None and e["close_pos"] >= 0.6
                              and e["dist_high60"] is not None and e["dist_high60"] >= -15.0,
    "F3_+relvol": lambda e: e["close_pos"] is not None and e["close_pos"] >= 0.6
                            and e["rel_vol"] is not None and e["rel_vol"] >= 1.2,
}

def main():
    report = {}
    for era, cache in ERAS.items():
        cdir = os.path.join(BASE, cache)
        events, base_rets = [], []
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            bars = json.load(open(os.path.join(cdir, fn)))
            events.extend(find_events(bars))
            for i, b in enumerate(bars):
                fwd = bars[i + 1:]
                if len(fwd) >= 20 and b["close"] and b["close"] >= MIN_PRICE:
                    base_rets.append((fwd[19]["close"] / b["close"] - 1) * 100 - COST * 100)
        bl = s_stats(base_rets)
        print(f"\n===== ERA {era}: baseline T+20 net mean {bl['mean']:+.3f}% (n={bl['n']})")
        report[era] = {"baseline": bl}
        arms = {"G0b_base": events}
        for name, f in FILTERS.items():
            arms[name] = [e for e in events if f(e)]
        for name, part in arms.items():
            s = s_stats([net20(e) for e in part])
            exc = round(s["mean"] - bl["mean"], 3) if s.get("n") else None
            report[era][name] = {**s, "excess": exc}
            print(f"  {name}: n={s.get('n')} net mean {s.get('mean'):+.3f}% med {s.get('median'):+.3f}% "
                  f"win {s.get('win')}% excess {exc:+.3f}pp")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
