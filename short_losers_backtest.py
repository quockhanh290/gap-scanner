"""EXP-21 - Short the non-recovering gap-down group (RULE-01 forbidden zone).

Events: gap-down open/prev_close - 1 <= -3%, close >= $10, from the daily
caches. Arms (short at gap-day close, cover at close of session +20):
  S0: all events | S1: close < open (fill < 0%) | S2: S1 and rel_vol10 > 4
Costs: 0.30% round-trip trading + 0.50% borrow per 20-session hold.
Short-baseline (short a random day): -(long baseline) - 0.80 -> A -1.65, B -2.89
(long baselines recomputed here from the same caches, all symbol-days T+20).
Tail diagnostics: worst trade, share of trades with price up > +20% against,
max adverse excursion (highest high within the hold vs entry).
"""
import json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
ERAS = {"A_2018_2022": "data_cache_2018_2022", "B_2025_2026": "data_cache_2025_2026"}
MIN_PRICE, COST_RT, BORROW = 10.0, 0.30, 0.50
OUT = os.path.join(BASE, "reports", "exp21_short_losers.json")

def find_events(bars):
    evs = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if not prev["close"]:
            continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap > -3.0 or cur["close"] < MIN_PRICE:
            continue
        fwd = bars[i + 1:]
        if len(fwd) < 20:
            continue
        exit_close = fwd[19]["close"]
        ev = {"date": cur["date"], "gap_pct": round(gap, 2),
              "close": cur["close"], "open": cur["open"],
              "short_ret": (1 - exit_close / cur["close"]) * 100 - COST_RT - BORROW,
              "mae": (max(b["high"] for b in fwd[:20]) / cur["close"] - 1) * 100,
              "against20": (exit_close / cur["close"] - 1) * 100 > 20}
        vols = [b["volume"] for b in bars[max(0, i - 10):i] if b.get("volume")]
        ev["rel_vol"] = (cur["volume"] / (sum(vols) / len(vols))) if vols and cur.get("volume") else None
        evs.append(ev)
    return evs

def s_stats(evs, key="short_ret"):
    if not evs:
        return {"n": 0}
    vals = [e[key] for e in evs]
    return {"n": len(evs), "mean": round(st.mean(vals), 3),
            "median": round(st.median(vals), 3),
            "win": round(100.0 * sum(1 for v in vals if v > 0) / len(vals), 1)}

def main():
    report = {}
    short_base = {"A_2018_2022": -1.65, "B_2025_2026": -2.89}
    for era, cache in ERAS.items():
        cdir = os.path.join(BASE, cache)
        events, base_rets = [], []
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            bars = json.load(open(os.path.join(cdir, fn)))
            events.extend(find_events(bars))
            for i, b in enumerate(bars):
                if b["close"] and b["close"] >= MIN_PRICE and i + 20 < len(bars):
                    base_rets.append((bars[i + 20]["close"] / b["close"] - 1) * 100)
        long_base = st.mean(base_rets)
        sb = -(long_base) - (COST_RT + BORROW)
        arms = {"S0_all": events,
                "S1_below_open": [e for e in events if e["close"] < e["open"]],
                "S2_+relvol4": [e for e in events if e["close"] < e["open"]
                                and e["rel_vol"] is not None and e["rel_vol"] > 4]}
        print(f"\n== {era}: {len(events)} gap-down events | long baseline {long_base:+.3f}% -> short baseline {sb:+.3f}%")
        report[era] = {"short_baseline": round(sb, 3)}
        for name, part in arms.items():
            s = s_stats(part)
            exc = round(s["mean"] - sb, 3) if s.get("n") else None
            tail = {}
            if part:
                rets = sorted(e["short_ret"] for e in part)
                tail = {"worst_trade_pct": round(rets[0], 1),
                        "pct_against_gt20": round(100.0 * sum(1 for e in part if e["against20"]) / len(part), 1),
                        "mae_median_pct": round(st.median([e["mae"] for e in part]), 1),
                        "mae_p90_pct": round(sorted(e["mae"] for e in part)[int(0.9 * len(part))], 1)}
            report[era][name] = {**s, "excess_vs_short_base": exc, "tail": tail}
            print(f"   {name}: n={s.get('n')} net mean {s.get('mean'):+.3f}% med {s.get('median'):+.3f}% "
                  f"win {s.get('win')}% excess {exc} | tail {tail}")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
