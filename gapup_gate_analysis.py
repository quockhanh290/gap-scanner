"""EXP-20 - Regime gate for G0b ('only trade era-B-like tape').

Proxy index = equal-weight index built from the cache itself (mean daily
return of all symbols per session). Frozen gate, evaluated on entry date:
trade the cohort ONLY if proxy > its MA200 AND proxy 20-session return > -8%
(mirror of X2G1's G1 halt). <200 sessions of history -> no trading.
Arms: BASE (must reproduce concentration sim: A +97.8%/DD -24.3,
B +89.3%/DD -8.0) vs GATED. Pot sim identical to gapup_concentration.py.
"""
import json, os, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gapup_backtest import find_events, ERAS, MIN_PRICE, COST

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "reports", "exp20_gate.json")
POT, COHORT_USD, HOLD = 10000.0, 500.0, 20

def run_sim(calendar, cal_idx, entries, closes, close_at, allowed):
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
        if todays and cash > 0 and allowed(d):
            budget = min(COHORT_USD, cash)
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
            "maxdd_pct": round(maxdd * 100, 1), "underwater": uw}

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

        # EW proxy index from per-symbol daily returns
        rets_by_date = {}
        for sym, m in closes.items():
            ds = sorted(m)
            for a, b in zip(ds, ds[1:]):
                if m[a]:
                    rets_by_date.setdefault(b, []).append(m[b] / m[a] - 1)
        level, levels = 1.0, {}
        for d in calendar:
            if d in rets_by_date:
                level *= (1 + st.mean(rets_by_date[d]))
            levels[d] = level
        lv = [levels[d] for d in calendar]

        def gate(d):
            i = cal_idx[d]
            if i < 200:
                return False
            ma200 = st.mean(lv[i - 199:i + 1])
            r20 = lv[i] / lv[i - 20] - 1
            return lv[i] > ma200 and r20 > -0.08

        # cohort stats + paired excess
        ev_by_date, base_by_date = {}, {}
        for ev in events:
            if ev.get("ret_t20") is not None:
                ev_by_date.setdefault(ev["date"], []).append(ev["ret_t20"] - COST * 100)
        for sym, m in closes.items():
            ds = sorted(m)
            for j, d in enumerate(ds):
                if m[d] and m[d] >= MIN_PRICE and j + 20 < len(ds):
                    base_by_date.setdefault(d, []).append((m[ds[j + 20]] / m[d] - 1) * 100 - COST * 100)
        all_nights = sorted(ev_by_date)
        traded = [d for d in all_nights if gate(d)]
        def cstats(ds):
            if not ds:
                return {"n": 0}
            raw = [st.mean(ev_by_date[d]) for d in ds]
            exc = [st.mean(ev_by_date[d]) - st.mean(base_by_date[d]) for d in ds if d in base_by_date]
            return {"n": len(ds), "raw_mean": round(st.mean(raw), 3),
                    "raw_win": round(100.0 * sum(1 for r in raw if r > 0) / len(raw), 1),
                    "excess_mean": round(st.mean(exc), 3) if exc else None}
        means_all = sorted(((st.mean(ev_by_date[d]), d) for d in all_nights), reverse=True)
        top_dec_dates = {d for _, d in means_all[:max(1, len(means_all) // 10)]}
        kept_top = sum(1 for d in top_dec_dates if gate(d))
        entries = {}
        for ev in events:
            entries.setdefault(ev["date"], []).append(ev)
        rep = {"nights_all": cstats(all_nights), "nights_gated": cstats(traded),
               "nights_blocked": len(all_nights) - len(traded),
               "top_decile_nights_kept": f"{kept_top}/{len(top_dec_dates)}",
               "worst_night_2020-02-13_gated": gate("2020-02-13") if "2020-02-13" in cal_idx else None,
               "sim_base": run_sim(calendar, cal_idx, entries, closes, close_at, lambda d: True),
               "sim_gated": run_sim(calendar, cal_idx, entries, closes, close_at, gate)}
        report[era] = rep
        print(f"\n== {era}")
        print(f"   nights all {rep['nights_all']} | gated {rep['nights_gated']} | blocked {rep['nights_blocked']}")
        print(f"   top-decile nights kept {rep['top_decile_nights_kept']} | worst-night 2020-02-13 traded: {rep['worst_night_2020-02-13_gated']}")
        print(f"   SIM base  {rep['sim_base']}")
        print(f"   SIM gated {rep['sim_gated']}")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
