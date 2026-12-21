"""EXP-16 - Gap-UP forward path + frozen trading rules (mirror of EXP-01/02).

Events: open/prev_close - 1 >= +3%, gap-day close >= $10, from the daily-bar
caches (data_cache_2025_2026 = era B, data_cache_2018_2022 = era A).
Parts: (A) forward path from gap-day close + gap-fill timing,
(B) rules G0a close->T+5, G0b close->T+20, G1 open->close (cost 0.15%/side),
(C) characteristics: HOLDERS (no fill <=20 sessions) vs FILLERS.
Survivorship bias: universe = today's top 600 - upside numbers are inflated.
Spec frozen in EXPERIMENTS.md (EXP-16) before this run.
"""
import json, os, statistics as st

BASE = os.path.dirname(os.path.abspath(__file__))
ERAS = {"A_2018_2022": "data_cache_2018_2022", "B_2025_2026": "data_cache_2025_2026"}
MIN_PRICE = 10.0
COST = 0.003

def tier(g):
    if g >= 8: return "EXTREME"
    if g >= 5: return "STRONG"
    return "WATCH"

def find_events(bars):
    evs = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if not prev["close"]:
            continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap < 3.0 or cur["close"] < MIN_PRICE:
            continue
        fwd = bars[i + 1:]
        ev = {"date": cur["date"], "gap_pct": round(gap, 2), "tier": tier(gap),
              "prev_close": prev["close"], "open": cur["open"], "close": cur["close"]}
        for k in (1, 5, 20):
            if len(fwd) >= k:
                ev[f"ret_t{k}"] = (fwd[k - 1]["close"] / cur["close"] - 1) * 100
        if len(fwd) >= 10:
            ev["max_up_10"] = (max(b["high"] for b in fwd[:10]) / cur["close"] - 1) * 100
            ev["max_dn_10"] = (min(b["low"] for b in fwd[:10]) / cur["close"] - 1) * 100
        fill = None
        for s, b in enumerate(fwd[:60], start=1):
            if b["close"] <= prev["close"]:
                fill = s
                break
        ev["fill_sessions"] = fill
        # characteristics
        rng = cur["high"] - cur["low"]
        ev["close_pos"] = (cur["close"] - cur["low"]) / rng if rng > 0 else None
        vols = [b["volume"] for b in bars[max(0, i - 10):i] if b.get("volume")]
        ev["rel_vol"] = (cur["volume"] / (sum(vols) / len(vols))) if vols and cur.get("volume") else None
        highs = [b["high"] for b in bars[max(0, i - 60):i] if b.get("high")]
        ev["dist_high60"] = (cur["close"] / max(highs) - 1) * 100 if highs else None
        evs.append(ev)
    return evs

def s_stats(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {"n": len(vals), "mean": round(st.mean(vals), 3),
            "median": round(st.median(vals), 3),
            "win": round(100.0 * sum(1 for v in vals if v > 0) / len(vals), 1)}

def rule_ret(ev, kind):
    if kind == "G1":
        return (ev["close"] / ev["open"] - 1) * 100 - COST * 100
    k = 5 if kind == "G0a" else 20
    r = ev.get(f"ret_t{k}")
    return None if r is None else r - COST * 100

def main():
    out = {}
    for era, cache in ERAS.items():
        events = []
        cdir = os.path.join(BASE, cache)
        for fn in sorted(os.listdir(cdir)):
            if not fn.endswith(".json"):
                continue
            bars = json.load(open(os.path.join(cdir, fn)))
            for ev in find_events(bars):
                ev["symbol"] = fn[:-5]
                events.append(ev)
        out[era] = {"n": len(events)}
        print(f"\n===== ERA {era}: {len(events)} gap-up events =====")
        for t in ("WATCH", "STRONG", "EXTREME", "ALL"):
            part = events if t == "ALL" else [e for e in events if e["tier"] == t]
            if not part:
                continue
            fills = [e["fill_sessions"] for e in part]
            f5 = 100.0 * sum(1 for f in fills if f is not None and f <= 5) / len(part)
            f20 = 100.0 * sum(1 for f in fills if f is not None and f <= 20) / len(part)
            hold = 100.0 - f20
            line = {"tier": t, "n": len(part),
                    "ret_t1": s_stats([e.get("ret_t1") for e in part]),
                    "ret_t5": s_stats([e.get("ret_t5") for e in part]),
                    "ret_t20": s_stats([e.get("ret_t20") for e in part]),
                    "fill_le5_pct": round(f5, 1), "fill_le20_pct": round(f20, 1),
                    "hold_gt20_pct": round(hold, 1),
                    "max_up_10": s_stats([e.get("max_up_10") for e in part]),
                    "max_dn_10": s_stats([e.get("max_dn_10") for e in part]),
                    "G0a": s_stats([rule_ret(e, "G0a") for e in part]),
                    "G0b": s_stats([rule_ret(e, "G0b") for e in part]),
                    "G1": s_stats([rule_ret(e, "G1") for e in part])}
            out[era][t] = line
            print(f"[{t}] n={line['n']} fill<=5 {f5:.0f}% fill<=20 {f20:.0f}% hold>20 {hold:.0f}%")
            for k in ("ret_t1", "ret_t5", "ret_t20"):
                s = line[k]
                if s: print(f"   {k}: mean {s['mean']:+.2f}% med {s['median']:+.2f}% win {s['win']}% (n={s['n']})")
            for k in ("G0a", "G0b", "G1"):
                s = line[k]
                if s: print(f"   {k} (net): mean {s['mean']:+.3f}% med {s['median']:+.3f}% win {s['win']}% (n={s['n']})")
        # characteristics: holders vs fillers (events with >=20 fwd sessions observed via fill or ret_t20)
        obs = [e for e in events if e.get("ret_t20") is not None or (e["fill_sessions"] is not None and e["fill_sessions"] <= 20)]
        holders = [e for e in obs if e["fill_sessions"] is None or e["fill_sessions"] > 20]
        fillers = [e for e in obs if e["fill_sessions"] is not None and e["fill_sessions"] <= 20]
        print(f"   [CHAR] holders n={len(holders)} vs fillers n={len(fillers)}")
        char = {}
        for name, grp in (("holders", holders), ("fillers", fillers)):
            char[name] = {
                "close_pos_med": round(st.median([e['close_pos'] for e in grp if e['close_pos'] is not None]), 3) if grp else None,
                "rel_vol_med": round(st.median([e['rel_vol'] for e in grp if e['rel_vol'] is not None]), 2) if grp else None,
                "dist_high60_med": round(st.median([e['dist_high60'] for e in grp if e['dist_high60'] is not None]), 1) if grp else None,
                "gap_med": round(st.median([e['gap_pct'] for e in grp]), 2) if grp else None}
            print(f"   {name}: close_pos {char[name]['close_pos_med']} rel_vol {char[name]['rel_vol_med']} dist_high60 {char[name]['dist_high60_med']}% gap {char[name]['gap_med']}%")
        out[era]["char"] = char
    path = os.path.join(BASE, "reports", "exp16_gapup.json")
    json.dump(out, open(path, "w"), indent=1, ensure_ascii=False)
    print(f"\nwrote {path}")

if __name__ == "__main__":
    main()
