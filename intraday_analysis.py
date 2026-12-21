"""EXP-15 - Intraday entry rules on gap-down days (fast, same-day exit).

Data: data_cache_premarket/<SYM>_<DATE>.json (1-min bars 04:00-20:00 ET,
pulled for EXP-09) sliced to RTH 09:30-16:00, joined with
reports/premarket_features.csv (gap_pct, entry_open, pre_gap_0929).

Frozen rules (registered in EXPERIMENTS.md before running):
  B0: buy 09:30 open -> exit at session close (all events)
  R1: at 09:45 close, buy only if price >= open -> exit close
  R2: at 10:00 close, buy only if fill >= 30% -> exit close
  R3: at 10:00 close, buy only if 30% <= fill <= 70% -> exit close
  R4: B0 + premarket gate |pre_gap_0929 - actual gap| <= 1pp
fill(t) = (px(t) - open) / (prev_close - open); costs 0.15%/side.
Splits: train <= 2026-04-30, test >= 2026-05-01 (same as EXP-09).
Verdict bar: usable only if test net expectancy > 0 AND beats matched-B0.
"""
import csv, json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(BASE, "data_cache_premarket")
FEAT = os.path.join(BASE, "reports", "premarket_features.csv")
OUT = os.path.join(BASE, "reports", "exp15_intraday.json")
COST = 0.003  # 0.15% per side, round trip

def hhmm(ts):
    return ts[11:16]

def stats(rets):
    if not rets:
        return {"n": 0}
    return {
        "n": len(rets),
        "win_pct": round(100.0 * sum(1 for r in rets if r > 0) / len(rets), 1),
        "mean_pct": round(100.0 * st.mean(rets), 3),
        "median_pct": round(100.0 * st.median(rets), 3),
    }

def main():
    rows = list(csv.DictReader(open(FEAT)))
    events = []  # per-event computed pieces
    n_no_cache = n_bad = n_halfday = 0
    open_diffs, close_diffs = [], []
    for r in rows:
        sym, d = r["symbol"], r["date"]
        path = os.path.join(CACHE, f"{sym}_{d}.json")
        if not os.path.exists(path):
            n_no_cache += 1
            continue
        bars = json.load(open(path))
        rth = {hhmm(b["date"]): b for b in bars if "09:30" <= hhmm(b["date"]) <= "16:00"}
        if "09:30" not in rth or len(rth) < 60:
            n_bad += 1
            continue
        times = sorted(rth)
        open_px = rth["09:30"]["open"]
        close_px = rth[times[-1]]["close"]
        if times[-1] < "15:55":
            n_halfday += 1
        try:
            gap = float(r["gap_pct"])
            entry_open = float(r["entry_open"])
        except (TypeError, ValueError):
            n_bad += 1
            continue
        prev_close = entry_open / (1.0 + gap / 100.0)
        open_diffs.append(abs(open_px / entry_open - 1) * 100)
        if r.get("entry_close"):
            try:
                close_diffs.append(abs(close_px / float(r["entry_close"]) - 1) * 100)
            except ValueError:
                pass

        def px_at(cp):
            if cp in rth:
                return rth[cp]["close"]
            earlier = [t for t in times if t <= cp]
            return rth[earlier[-1]]["close"] if earlier else None

        px945, px1000 = px_at("09:45"), px_at("10:00")
        if px945 is None or px1000 is None or prev_close <= open_px:
            n_bad += 1
            continue
        fill1000 = (px1000 - open_px) / (prev_close - open_px)
        pre29 = r.get("pre_gap_0929")
        try:
            pre29 = float(pre29) if pre29 not in (None, "") else None
        except ValueError:
            pre29 = None

        ev = {"symbol": sym, "date": d, "tier": r.get("tier", ""),
              "split": "train" if d <= "2026-04-30" else "test",
              "b0": close_px / open_px - 1 - COST}
        if px945 >= open_px:
            ev["R1"] = close_px / px945 - 1 - COST
        if fill1000 >= 0.30:
            ev["R2"] = close_px / px1000 - 1 - COST
        if 0.30 <= fill1000 <= 0.70:
            ev["R3"] = close_px / px1000 - 1 - COST
        if pre29 is not None and abs(pre29 * 100.0 - gap) <= 1.0:  # pre_gap is decimal, gap_pct is percent
            ev["R4"] = ev["b0"]
        events.append(ev)

    print(f"events usable={len(events)} no_cache={n_no_cache} bad={n_bad} halfday={n_halfday}")
    print(f"open cross-check: median |bar_open/entry_open-1| = {st.median(open_diffs):.3f}%  "
          f"close: {st.median(close_diffs):.3f}%")

    report = {"events": len(events), "no_cache": n_no_cache, "bad": n_bad,
              "halfday": n_halfday, "rules": {}}
    for split in ("train", "test"):
        part = [e for e in events if e["split"] == split]
        b0_all = [e["b0"] for e in part]
        print(f"\n== {split} (n_events={len(part)})  B0 all: {stats(b0_all)}")
        report.setdefault(split, {})["B0_all"] = stats(b0_all)
        for rule in ("R1", "R2", "R3", "R4"):
            sel = [e for e in part if rule in e]
            rets = [e[rule] for e in sel]
            matched = [e["b0"] for e in sel]
            s, m = stats(rets), stats(matched)
            report[split][rule] = {"rule": s, "matched_B0": m}
            print(f"  {rule}: {s}  | matched B0: mean {m.get('mean_pct')}% median {m.get('median_pct')}%")
    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nwrote {OUT}")

if __name__ == "__main__":
    main()
