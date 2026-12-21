"""G0b sizing ladder - the risk dial (NOT a new strategy rule).

Same pot sim as gapup_concentration.py (pot $10,000, equal split per night,
enter close, exit close +20 sessions, 0.30% RT cost) run at several nightly
cohort sizes. Drawdown scales with deployment; this traces the dial so a
size can be chosen against a stated drawdown budget (era A = stress case).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp16_sizing_ladder.json")
POT, HOLD = 10000.0, 20
SIZES = [500, 375, 300, 250, 200]

def sim(calendar, cal_idx, entries, close_at, cohort_usd):
    cash, positions = POT, []
    eq = []
    for d in calendar:
        i = cal_idx[d]
        still = []
        for p in positions:
            if p["exit_i"] == i:
                px = close_at(p["sym"], d)
                if px:
                    cash += p["shares"] * px * (1 - COST)
                else:
                    still.append(p)
            else:
                still.append(p)
        positions = still
        todays = entries.get(d, [])
        if todays and cash > 0:
            budget = min(cohort_usd, cash)
            per = budget / len(todays)
            for ev in todays:
                if ev["close"]:
                    positions.append({"sym": ev["symbol"], "shares": per / ev["close"],
                                      "exit_i": i + HOLD})
                    cash -= per
        eq.append(cash + sum(p["shares"] * (close_at(p["sym"], d) or 0) for p in positions))
    peak, maxdd = eq[0], 0.0
    for v in eq:
        peak = max(peak, v)
        maxdd = min(maxdd, v / peak - 1)
    uw, cur, peak = 0, 0, eq[0]
    for v in eq:
        if v >= peak:
            peak, cur = v, 0
        else:
            cur += 1
            uw = max(uw, cur)
    return {"final": round(eq[-1], 0), "ret_pct": round((eq[-1] / POT - 1) * 100, 1),
            "maxdd_pct": round(maxdd * 100, 1), "underwater_sessions": uw}

def main():
    report = {}
    for era, cache in ERAS.items():
        cdir = os.path.join(BASE, cache)
        closes, events = {}, []
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            sym = fn[:-5]
            bars = json.load(open(os.path.join(cdir, fn)))
            closes[sym] = {b["date"]: b["close"] for b in bars if b["close"]}
            for ev in find_events(bars):
                ev["symbol"] = sym
                events.append(ev)
        calendar = sorted({d for m in closes.values() for d in m})
        cal_idx = {d: i for i, d in enumerate(calendar)}

        def close_at(sym, date):
            m = closes.get(sym, {})
            if date in m:
                return m[date]
            earlier = [d for d in m if d <= date]
            return m[max(earlier)] if earlier else None

        entries = {}
        for ev in events:
            entries.setdefault(ev["date"], []).append(ev)
        report[era] = {}
        print(f"\n== {era} (pot $10,000)")
        for s in SIZES:
            r = sim(calendar, cal_idx, entries, close_at, float(s))
            report[era][str(s)] = r
            print(f"   cohort ${s}/dem: final ${r['final']:,.0f} ({r['ret_pct']:+.1f}%) maxDD {r['maxdd_pct']}% underwater max {r['underwater_sessions']} phien")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
