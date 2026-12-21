#!/usr/bin/env python3
"""EXP-24 — gap-down -> overnight continuation -> day-1 opening behavior.

Population: EXP-09 events (reports/premarket_events.json) with day-0
gap <= -3% and day-0 close >= $10 (daily cache).

Per event:
  AH_ret  = day-0 after-hours leg: last 1-min close at/before 20:00 (premarket
            cache, day 0) vs the 16:00 close (last RTH bar close).
  ON_ret  = day-1 open / day-0 close - 1 (daily cache) — total overnight move.
  Groups by ON_ret: CONT buckets [0,-1%), [-1,-3%), <-3%; UP = ON_ret >= 0.
Day-1 outcomes:
  PRIMARY (needs data_cache_nextday/ 1-min bars): open -> 10:30 ET close,
            open -> 09:45 close.
  SECONDARY (daily bars, full population): open->close, close_position,
            close-to-close.
Exploratory arm: buy day-1 open in CONT, sell 10:30 / sell close, -0.30% fees.

Usage:
  python3 exp24_overnight_chain.py prepare   # local-only tables + pull list
  python3 exp24_overnight_chain.py analyze   # full report (uses nextday cache)
Outputs: reports/exp24_overnight_chain.json (+ .md in analyze mode),
         reports/exp24_pull_list.json (prepare mode).
"""
import json, os, statistics, sys
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
EVENTS = os.path.join(BASE, "reports", "premarket_events.json")
PRE = os.path.join(BASE, "data_cache_premarket")
NEXT = os.path.join(BASE, "data_cache_nextday")
DAILY = os.path.join(BASE, "data_cache_2025_2026")
OUT_JSON = os.path.join(BASE, "reports", "exp24_overnight_chain.json")
OUT_MD = os.path.join(BASE, "reports", "exp24_overnight_chain.md")
PULL_LIST = os.path.join(BASE, "reports", "exp24_pull_list.json")

FEE_ROUNDTRIP = 0.30  # % (0.15%/side x 2)


def load_daily(sym):
    p = os.path.join(DAILY, f"{sym}.json")
    if not os.path.exists(p):
        return None
    bars = json.load(open(p))
    return {b["date"]: b for b in bars}, [b["date"] for b in bars]


def bar_time(b):
    return datetime.fromisoformat(b["date"])


def ah_ret(sym, date):
    """After-hours leg from day-0 1-min cache. Returns (ah_pct, has_vol) or None."""
    p = os.path.join(PRE, f"{sym}_{date}.json")
    if not os.path.exists(p):
        return None
    bars = json.load(open(p))
    rth = [b for b in bars if bar_time(b).strftime("%H:%M") <= "16:00"]
    ah = [b for b in bars if "16:00" < bar_time(b).strftime("%H:%M") <= "19:59"]
    if not rth or not ah:
        return None
    c1600 = rth[-1]["close"]
    last = ah[-1]["close"]
    if not c1600:
        return None
    has_vol = any((b.get("volume") or 0) > 0 for b in ah)
    return (last / c1600 - 1) * 100, has_vol


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0, "mean": None, "median": None, "win_pct": None}
    return {"n": len(xs),
            "mean": round(statistics.mean(xs), 3),
            "median": round(statistics.median(xs), 3),
            "win_pct": round(100.0 * sum(1 for x in xs if x > 0) / len(xs), 1)}


def build_events():
    events = json.load(open(EVENTS))
    spy = load_daily("SPY")
    spy_by_date, spy_dates = spy if spy else ({}, [])
    out, excluded = [], {"no_daily": 0, "close_lt_10": 0, "no_day1": 0, "no_day0_bar": 0}
    for e in events:
        if e["gap_pct"] > -3.0:
            continue
        got = load_daily(e["symbol"])
        if not got:
            excluded["no_daily"] += 1
            continue
        by_date, dates = got
        d0 = by_date.get(e["date"])
        if d0 is None:
            excluded["no_day0_bar"] += 1
            continue
        if d0["close"] < 10.0:
            excluded["close_lt_10"] += 1
            continue
        rec = {"symbol": e["symbol"], "date": e["date"], "gap_pct": e["gap_pct"],
               "prev_close": e["prev_close"], "day0_close": d0["close"]}
        i = dates.index(e["date"])
        if i + 1 >= len(dates):
            excluded["no_day1"] += 1
            rec["day1_date"] = None
        else:
            d1d = dates[i + 1]
            d1 = by_date[d1d]
            rec["day1_date"] = d1d
            rec["on_ret"] = (d1["open"] / d0["close"] - 1) * 100
            rec["d1_oc"] = (d1["close"] / d1["open"] - 1) * 100
            rng = d1["high"] - d1["low"]
            rec["d1_close_pos"] = (d1["close"] - d1["low"]) / rng if rng > 0 else 0.5
            rec["d1_cc"] = (d1["close"] / d0["close"] - 1) * 100
            sd0 = spy_by_date.get(e["date"])
            sd1 = spy_by_date.get(d1d)
            rec["spy_on_ret"] = ((sd1["open"] / sd0["close"] - 1) * 100
                                 if sd0 and sd1 else None)
        ah = ah_ret(e["symbol"], e["date"])
        rec["ah_ret"] = round(ah[0], 3) if ah else None
        rec["ah_has_vol"] = ah[1] if ah else None
        out.append(rec)
    return out, excluded


def group_of(on):
    if on is None:
        return None
    if on >= 0:
        return "UP"
    if on > -1.0:
        return "CONT [0,-1%)"
    if on > -3.0:
        return "CONT [-1,-3%)"
    return "CONT <-3%"


GROUPS = ["CONT [0,-1%)", "CONT [-1,-3%)", "CONT <-3%", "UP"]


def nextday_outcomes(rec):
    """First-hour outcomes from day-1 1-min bars. Returns dict or None."""
    if not rec.get("day1_date"):
        return None
    p = os.path.join(NEXT, f"{rec['symbol']}_{rec['day1_date']}.json")
    if not os.path.exists(p):
        return None
    bars = json.load(open(p))
    if not bars:
        return None
    rth = [b for b in bars if "09:30" <= bar_time(b).strftime("%H:%M") <= "10:29"]
    if not rth:
        return None
    o = rth[0]["open"]

    def close_at(hhmm):
        cand = [b for b in rth if bar_time(b).strftime("%H:%M") <= hhmm]
        return cand[-1]["close"] if cand else None

    c1030 = close_at("10:29")  # bar starting 10:29 ends at 10:30
    c0945 = close_at("09:44")  # bar starting 09:44 ends at 09:45
    return {"fh": (c1030 / o - 1) * 100 if c1030 else None,
            "f15": (c0945 / o - 1) * 100 if c0945 else None,
            "nd_open": o}


def group_table(recs, keys):
    tbl = {}
    for g in GROUPS + ["ALL", "CONT_ALL"]:
        if g == "ALL":
            sub = recs
        elif g == "CONT_ALL":
            sub = [r for r in recs if r.get("group", "").startswith("CONT")]
        else:
            sub = [r for r in recs if r.get("group") == g]
        tbl[g] = {k: stats([r.get(k) for r in sub]) for k in keys}
        tbl[g]["n_events"] = len(sub)
    return tbl


def fmt(v, suffix="%"):
    return f"{v:+.2f}{suffix}" if isinstance(v, (int, float)) else "—"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "analyze"
    recs, excluded = build_events()
    pop = [r for r in recs if r.get("day1_date")]
    for r in pop:
        r["group"] = group_of(r["on_ret"])
    print(f"population (gap<=-3, close>=10, has day1): {len(pop)}; "
          f"excluded: {excluded}; total events file: {len(recs) + sum(1 for k in excluded if k=='no_day1') }")

    # pull list: unique (symbol, day1)
    seen, pull = set(), []
    for r in sorted(pop, key=lambda x: x["day1_date"]):
        k = (r["symbol"], r["day1_date"])
        if k not in seen:
            seen.add(k)
            pull.append({"symbol": r["symbol"], "day1_date": r["day1_date"]})
    json.dump(pull, open(PULL_LIST, "w"), indent=1)
    print(f"pull list: {len(pull)} unique (symbol, day1)")

    # cross-tab AH vs ON
    xt = {"AH<0 & ON<0": 0, "AH<0 & ON>=0": 0, "AH>=0 & ON<0": 0,
          "AH>=0 & ON>=0": 0, "AH missing": 0}
    for r in pop:
        if r["ah_ret"] is None:
            xt["AH missing"] += 1
        else:
            xt[f"AH{'<0' if r['ah_ret'] < 0 else '>=0'} & ON{'<0' if r['on_ret'] < 0 else '>=0'}"] += 1
    ah_known = [r for r in pop if r["ah_ret"] is not None]
    ah_stats = {
        "n_ah_known": len(ah_known),
        "ah_has_volume_share_pct": round(100.0 * sum(1 for r in ah_known if r["ah_has_vol"]) / len(ah_known), 1) if ah_known else None,
        "on_mean_when_ah_down": stats([r["on_ret"] for r in ah_known if r["ah_ret"] < 0]),
        "on_mean_when_ah_up": stats([r["on_ret"] for r in ah_known if r["ah_ret"] >= 0]),
        "ah_on_sign_agree_pct": round(100.0 * sum(1 for r in ah_known if (r["ah_ret"] < 0) == (r["on_ret"] < 0)) / len(ah_known), 1) if ah_known else None,
    }

    daily_tbl = group_table(pop, ["on_ret", "ah_ret", "d1_oc", "d1_close_pos", "d1_cc"])

    result = {"population": {"n_with_day1": len(pop), "excluded": excluded},
              "date_window": [min(r["date"] for r in pop), max(r["date"] for r in pop)],
              "crosstab_ah_on": xt, "ah_stats": ah_stats,
              "daily_outcomes_by_group": daily_tbl}

    if mode == "analyze":
        covered = []
        for r in pop:
            oc = nextday_outcomes(r)
            if oc and oc["fh"] is not None:
                r["fh"] = oc["fh"]
                r["f15"] = oc["f15"]
                covered.append(r)
        cov_dates = sorted(r["day1_date"] for r in covered)
        result["pull_coverage"] = {
            "n_covered": len(covered),
            "share_pct": round(100.0 * len(covered) / len(pop), 1) if pop else None,
            "day1_window": [cov_dates[0], cov_dates[-1]] if cov_dates else None}
        fh_tbl = group_table(covered, ["fh", "f15", "d1_oc"])
        result["firsthour_outcomes_by_group"] = fh_tbl

        # exploratory arm: buy open in CONT, net of fees
        arm = {}
        for g in ["CONT_ALL", "CONT [0,-1%)", "CONT [-1,-3%)", "CONT <-3%"]:
            sub = covered if g == "CONT_ALL" else [r for r in covered if r["group"] == g]
            sub = [r for r in sub if r["group"].startswith("CONT")] if g == "CONT_ALL" else sub
            arm[g] = {
                "sell_1030_net": stats([r["fh"] - FEE_ROUNDTRIP for r in sub if r.get("fh") is not None]),
                "sell_close_net": stats([r["d1_oc"] - FEE_ROUNDTRIP for r in sub]),
            }
        result["exploratory_arm_cont_buy_open"] = arm

        # SPY overnight split within CONT (covered + full-pop daily)
        for label, pool, key in [("covered_fh", covered, "fh"), ("fullpop_oc", pop, "d1_oc")]:
            sub_c = [r for r in pool if r["group"].startswith("CONT") and r.get("spy_on_ret") is not None]
            result[f"spy_split_{label}"] = {
                "spy_on_down": stats([r[key] for r in sub_c if r["spy_on_ret"] < 0]),
                "spy_on_up": stats([r[key] for r in sub_c if r["spy_on_ret"] >= 0]),
                "n_cont_with_spy": len(sub_c)}

        write_md(result)
    json.dump(result, open(OUT_JSON, "w"), indent=1)
    print(json.dumps({k: result[k] for k in ("crosstab_ah_on", "ah_stats")}, indent=1))
    print("wrote", OUT_JSON, ("+ " + OUT_MD) if mode == "analyze" else "")


def md_table(tbl, keys, labels):
    lines = ["| Nhóm | n | " + " | ".join(labels) + " |",
             "|---|---|" + "---|" * len(keys)]
    for g in ["CONT [0,-1%)", "CONT [-1,-3%)", "CONT <-3%", "CONT_ALL", "UP", "ALL"]:
        if g not in tbl:
            continue
        row = tbl[g]
        cells = []
        for k in keys:
            s = row[k]
            cells.append(f"mean {fmt(s['mean'])} · med {fmt(s['median'])} · win {s['win_pct']}% (n={s['n']})")
        lines.append(f"| {g} | {row['n_events']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_md(result):
    cov = result.get("pull_coverage", {})
    L = []
    L.append("# EXP-24 — Gap-down → rơi tiếp qua đêm → mở cửa hôm sau: bật lại hay rơi tiếp?")
    L.append("")
    L.append(f"- Dân số: {result['population']['n_with_day1']} sự kiện gap ≤ −3%, đóng cửa ngày gap ≥ $10, "
             f"cửa sổ sự kiện {result['date_window'][0]} → {result['date_window'][1]} (era B). "
             f"Loại trừ: {result['population']['excluded']}.")
    L.append(f"- Độ phủ nến 1-phút ngày +1: {cov.get('n_covered')} sự kiện ({cov.get('share_pct')}%), "
             f"cửa sổ ngày+1 {cov.get('day1_window')}.")
    L.append("")
    L.append("## Liên kết 1→2: after-hours (ngày gap) vs toàn bộ qua đêm (ON = mở cửa ngày+1 / đóng cửa ngày gap − 1)")
    xt = result["crosstab_ah_on"]
    L.append("")
    L.append("| | ON < 0 (rơi tiếp) | ON ≥ 0 |")
    L.append("|---|---|---|")
    L.append(f"| AH < 0 | {xt['AH<0 & ON<0']} | {xt['AH<0 & ON>=0']} |")
    L.append(f"| AH ≥ 0 | {xt['AH>=0 & ON<0']} | {xt['AH>=0 & ON>=0']} |")
    a = result["ah_stats"]
    L.append("")
    L.append(f"- AH thiếu dữ liệu: {xt['AH missing']}. AH có volume thật: {a['ah_has_volume_share_pct']}% số sự kiện biết AH.")
    L.append(f"- Trùng dấu AH↔ON: {a['ah_on_sign_agree_pct']}%. ON trung bình khi AH giảm: "
             f"{fmt(a['on_mean_when_ah_down']['mean'])} (n={a['on_mean_when_ah_down']['n']}); khi AH tăng: "
             f"{fmt(a['on_mean_when_ah_up']['mean'])} (n={a['on_mean_when_ah_up']['n']}).")
    L.append("")
    L.append("## Liên kết 3 — kết quả ngày +1 theo nhóm ON (nến ngày, toàn dân số)")
    L.append("")
    L.append(md_table(result["daily_outcomes_by_group"], ["d1_oc", "d1_cc"],
                      ["Mở→đóng ngày+1", "Đóng→đóng (ngày gap→ngày+1)"]))
    L.append("")
    cp = {g: result["daily_outcomes_by_group"][g]["d1_close_pos"] for g in result["daily_outcomes_by_group"]}
    L.append("Vị trí đóng cửa ngày+1 (mean): " + "; ".join(
        f"{g}: {cp[g]['mean']:.2f} (n={cp[g]['n']})" for g in ["CONT [0,-1%)", "CONT [-1,-3%)", "CONT <-3%", "UP", "ALL"]))
    L.append("")
    if "firsthour_outcomes_by_group" in result:
        L.append("## Liên kết 3 — giờ đầu ngày +1 (nến 1 phút, mẫu đã kéo)")
        L.append("")
        L.append(md_table(result["firsthour_outcomes_by_group"], ["fh", "f15"],
                          ["Mở → 10:30", "Mở → 09:45"]))
        L.append("")
        L.append("## Tay thăm dò (exploratory): mua mở cửa ngày+1 ở nhóm CONT, trừ phí 0,30% vòng")
        L.append("")
        for g, v in result["exploratory_arm_cont_buy_open"].items():
            s1, s2 = v["sell_1030_net"], v["sell_close_net"]
            L.append(f"- {g}: bán 10:30 → mean {fmt(s1['mean'])} · med {fmt(s1['median'])} · win {s1['win_pct']}% (n={s1['n']}); "
                     f"bán đóng cửa → mean {fmt(s2['mean'])} · med {fmt(s2['median'])} · win {s2['win_pct']}% (n={s2['n']})")
        L.append("")
        for label in ("spy_split_covered_fh", "spy_split_fullpop_oc"):
            if label in result:
                sp = result[label]
                L.append(f"- Tách theo qua đêm của SPY ({label}): SPY qua đêm giảm → mean {fmt(sp['spy_on_down']['mean'])} "
                         f"(n={sp['spy_on_down']['n']}); SPY qua đêm tăng → mean {fmt(sp['spy_on_up']['mean'])} (n={sp['spy_on_up']['n']}).")
    open(OUT_MD, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
