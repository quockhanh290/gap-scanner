"""EXP-18 - Excavation INSIDE the first 15 minutes on gap-down days.

Same data as EXP-15/17 (data_cache_premarket 1-min bars + features CSV).
Frozen rules (EXPERIMENTS.md EXP-18); entry at signal bar close, exit at
session close, costs 0.15%/side, splits train <= 2026-04-30 / test >= 2026-05-01:
  M1: 09:35 close >= open -> enter
  M2: 09:30 bar close >= open -> enter at that close
  M3: first bar in 09:31-09:40 closing >= open after some bar closed < open -> enter
  M4: first bar in 09:35-09:44 closing > high of first 5 min -> enter
  M5: fill at 09:35 >= 10% -> enter
B0 (enter open, exit close) must reproduce EXP-15/17 numbers.
"""
import csv, json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_premarket")
FEAT = os.path.join(BASE, "reports", "premarket_features.csv")
OUT = os.path.join(BASE, "reports", "exp18_first15.json")
COST = 0.003

def stats(rets):
    if not rets:
        return {"n": 0}
    return {"n": len(rets),
            "win_pct": round(100.0 * sum(1 for r in rets if r > 0) / len(rets), 1),
            "mean_pct": round(100.0 * st.mean(rets), 3),
            "median_pct": round(100.0 * st.median(rets), 3)}

def minutes(t0, t1):
    a = int(t0[:2]) * 60 + int(t0[3:]); b = int(t1[:2]) * 60 + int(t1[3:])
    return [f"{m // 60:02d}:{m % 60:02d}" for m in range(a, b + 1)]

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
        try:
            gap = float(r["gap_pct"]); entry_open = float(r["entry_open"])
        except (TypeError, ValueError):
            continue
        prev_close = entry_open / (1.0 + gap / 100.0)
        if prev_close <= open_px:
            continue

        def bar_at(cp):
            if cp in rth:
                return rth[cp]
            earlier = [t for t in times if t <= cp]
            return rth[earlier[-1]] if earlier else None

        ev = {"split": "train" if r["date"] <= "2026-04-30" else "test",
              "b0": close_px / open_px - 1 - COST}
        b930 = rth["09:30"]
        b935 = bar_at("09:35")
        if b935 is None:
            continue
        p935 = b935["close"]
        # M2: first bar closes >= open
        if b930["close"] >= open_px:
            ev["M2"] = close_px / b930["close"] - 1 - COST
        # M1: 09:35 close >= open
        if p935 >= open_px:
            ev["M1"] = close_px / p935 - 1 - COST
        # M5: fill at 09:35 >= 10%
        if (p935 - open_px) / (prev_close - open_px) >= 0.10:
            ev["M5"] = close_px / p935 - 1 - COST
        # M3: dip then reclaim within 09:31-09:40
        seen_below = b930["close"] < open_px
        for t in minutes("09:31", "09:40"):
            if t not in rth:
                continue
            c = rth[t]["close"]
            if c >= open_px and seen_below:
                ev["M3"] = close_px / c - 1 - COST
                break
            if c < open_px:
                seen_below = True
        # M4: break of first-5-min high within 09:35-09:44
        first5 = [rth[t] for t in minutes("09:30", "09:34") if t in rth]
        if first5:
            hi5 = max(b["high"] for b in first5)
            for t in minutes("09:35", "09:44"):
                if t not in rth:
                    continue
                c = rth[t]["close"]
                if c > hi5:
                    ev["M4"] = close_px / c - 1 - COST
                    break
        events.append(ev)

    print(f"events usable={len(events)}")
    report = {}
    for split in ("train", "test"):
        part = [e for e in events if e["split"] == split]
        print(f"\n== {split} (n_events={len(part)})  B0: {stats([e['b0'] for e in part])}")
        report[split] = {"B0": stats([e["b0"] for e in part])}
        for rule in ("M1", "M2", "M3", "M4", "M5"):
            sel = [e for e in part if rule in e]
            s = stats([e[rule] for e in sel])
            m = stats([e["b0"] for e in sel])
            report[split][rule] = {"rule": s, "matched_B0": m}
            print(f"  {rule}: {s} | matched B0 mean {m.get('mean_pct')}% med {m.get('median_pct')}%")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
