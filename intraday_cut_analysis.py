"""EXP-17 - Early-CUT intraday rules on gap-down days (exit side of EXP-15).

Same data as EXP-15: data_cache_premarket 1-min bars + premarket_features.csv.
Frozen rules (EXPERIMENTS.md EXP-17): enter ALL events at 09:30 open;
  X1: at 09:45 close, exit if price < open, else hold to session close.
  X2: same with the 10:00 checkpoint.
  B0: hold everything to close (must reproduce EXP-15: train +0.575 / test -0.346).
Costs 0.15%/side. Splits: train <= 2026-04-30, test >= 2026-05-01.
"""
import csv, json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_premarket")
FEAT = os.path.join(BASE, "reports", "premarket_features.csv")
OUT = os.path.join(BASE, "reports", "exp17_intraday_cut.json")
COST = 0.003

def stats(rets):
    if not rets:
        return {"n": 0}
    return {"n": len(rets),
            "win_pct": round(100.0 * sum(1 for r in rets if r > 0) / len(rets), 1),
            "mean_pct": round(100.0 * st.mean(rets), 3),
            "median_pct": round(100.0 * st.median(rets), 3)}

def main():
    rows = list(csv.DictReader(open(FEAT)))
    events = []
    for r in rows:
        path = os.path.join(CACHE, f"{r['symbol']}_{r['date']}.json")
        if not os.path.exists(path):
            continue
        bars = json.load(open(path))
        rth = {b["date"][11:16]: b for b in bars if "09:30" <= b["date"][11:16] <= "16:00"}
        if "09:30" not in rth or len(rth) < 60:
            continue
        times = sorted(rth)
        open_px = rth["09:30"]["open"]
        close_px = rth[times[-1]]["close"]

        def px_at(cp):
            if cp in rth:
                return rth[cp]["close"]
            earlier = [t for t in times if t <= cp]
            return rth[earlier[-1]]["close"] if earlier else None

        p945, p1000 = px_at("09:45"), px_at("10:00")
        if p945 is None or p1000 is None:
            continue
        ev = {"date": r["date"], "split": "train" if r["date"] <= "2026-04-30" else "test",
              "b0": close_px / open_px - 1 - COST}
        # X1: cut at 09:45 if below open
        ev["x1"] = (p945 / open_px - 1 - COST) if p945 < open_px else ev["b0"]
        ev["x1_cut"] = p945 < open_px
        ev["x1_cut_ret"] = p945 / open_px - 1 - COST
        ev["x1_cut_b0"] = ev["b0"]
        # X2: cut at 10:00 if below open
        ev["x2"] = (p1000 / open_px - 1 - COST) if p1000 < open_px else ev["b0"]
        ev["x2_cut"] = p1000 < open_px
        ev["x2_cut_ret"] = p1000 / open_px - 1 - COST
        ev["x2_cut_b0"] = ev["b0"]
        events.append(ev)

    print(f"events usable={len(events)}")
    report = {}
    for split in ("train", "test"):
        part = [e for e in events if e["split"] == split]
        print(f"\n== {split} (n={len(part)})")
        report[split] = {}
        for key in ("b0", "x1", "x2"):
            s = stats([e[key] for e in part])
            report[split][key.upper()] = s
            print(f"  {key.upper()}: {s}")
        for xk in ("x1", "x2"):
            cuts = [e for e in part if e[f"{xk}_cut"]]
            kept = [e for e in part if not e[f"{xk}_cut"]]
            cs = stats([e[f"{xk}_cut_ret"] for e in cuts])
            cb = stats([e[f"{xk}_cut_b0"] for e in cuts])
            ks = stats([e["b0"] for e in kept])
            report[split][xk.upper() + "_detail"] = {"cut": cs, "cut_if_held": cb, "kept_b0": ks}
            print(f"  {xk.upper()} detail: cut n={cs.get('n')} ret_at_cut mean {cs.get('mean_pct')}% | "
                  f"same names held-to-close mean {cb.get('mean_pct')}% | kept n={ks.get('n')} B0 mean {ks.get('mean_pct')}%")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
