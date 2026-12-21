"""G0b concentration risk pack.

1) Cohort sizes: share of nights with <=3 names (single-name cohort risk).
2) Per-symbol profit concentration: top-1/top-10 symbols' share of total net.
3) Time concentration: top-decile cohorts' share of total cohort profit.
4) Portfolio sim on a $10,000 pot, exact ticket rule: each session deploy
   $500 split equally across that night's gap-up names (scaled down if cash
   is short), enter at that close, exit at close 20 sessions later on the
   era calendar, 0.30% round-trip cost at exit. Daily mark-to-market ->
   max drawdown, worst rolling 20-session window, longest underwater run,
   peak concurrent positions. Sector data is NOT in the caches (unmeasured).
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp16_concentration.json")
POT, COHORT_USD, HOLD = 10000.0, 500.0, 20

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

        # 1) cohort sizes + 3) cohort profit time concentration
        by_date = {}
        for ev in events:
            if ev.get("ret_t20") is not None:
                by_date.setdefault(ev["date"], []).append(ev["ret_t20"] - COST * 100)
        sizes = [len(v) for v in by_date.values()]
        cmeans = sorted((st.mean(v) for v in by_date.values()), reverse=True)
        tot_c = sum(cmeans)
        top_dec = sum(cmeans[:max(1, len(cmeans) // 10)])
        # 2) per-symbol profit concentration
        sym_profit = {}
        for ev in events:
            if ev.get("ret_t20") is not None:
                sym_profit[ev["symbol"]] = sym_profit.get(ev["symbol"], 0.0) + (ev["ret_t20"] - COST * 100)
        tot_s = sum(sym_profit.values())
        top_syms = sorted(sym_profit.items(), key=lambda kv: -kv[1])[:10]

        # 4) portfolio sim
        entries = {}
        for ev in events:
            entries.setdefault(ev["date"], []).append(ev)
        cash, positions = POT, []  # positions: dict(sym, shares, exit_i)
        equity_curve, peak_conc = [], 0
        for d in calendar:
            i = cal_idx[d]
            positions = [p for p in positions if p["exit_i"] > i or True]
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
                budget = min(COHORT_USD, cash)
                per = budget / len(todays)
                for ev in todays:
                    px = ev["close"]
                    if px:
                        positions.append({"sym": ev["symbol"], "shares": per / px,
                                          "exit_i": i + HOLD})
                        cash -= per
            peak_conc = max(peak_conc, len(positions))
            mtm = cash + sum(p["shares"] * (close_at(p["sym"], d) or 0) for p in positions)
            equity_curve.append((d, mtm))
        eq = [v for _, v in equity_curve]
        peak, maxdd = eq[0], 0.0
        for v in eq:
            peak = max(peak, v)
            maxdd = min(maxdd, v / peak - 1)
        worst20 = min(eq[j] / eq[j - 20] - 1 for j in range(20, len(eq))) if len(eq) > 20 else None
        uw, cur = 0, 0
        peak = eq[0]
        for v in eq:
            if v >= peak:
                peak, cur = v, 0
            else:
                cur += 1
                uw = max(uw, cur)
        rep = {"cohort_nights": len(sizes),
               "nights_le3_names_pct": round(100.0 * sum(1 for s in sizes if s <= 3) / len(sizes), 1),
               "median_names": int(st.median(sizes)), "max_names": max(sizes),
               "top1_symbol_share_pct": round(100.0 * top_syms[0][1] / tot_s, 1) if tot_s > 0 else None,
               "top1_symbol": top_syms[0][0],
               "top10_symbols_share_pct": round(100.0 * sum(v for _, v in top_syms) / tot_s, 1) if tot_s > 0 else None,
               "top_decile_cohorts_share_pct": round(100.0 * top_dec / tot_c, 1) if tot_c > 0 else None,
               "sim_final_equity": round(eq[-1], 0), "sim_total_return_pct": round((eq[-1] / POT - 1) * 100, 1),
               "sim_maxdd_pct": round(maxdd * 100, 1), "sim_worst_20sess_pct": round(worst20 * 100, 1) if worst20 is not None else None,
               "sim_longest_underwater_sessions": uw, "sim_peak_concurrent_positions": peak_conc}
        report[era] = rep
        print(f"\n== {era}: {rep}")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
