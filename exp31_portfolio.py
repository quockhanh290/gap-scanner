"""EXP-31 portfolio slot simulation for the frozen EXP-25 event set."""
import datetime as dt
import glob
import json
import os
import statistics as st
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, r"D:\gap-scanner")
from gapscan.yahoo import fetch_bars  # noqa: E402

PM = sys.argv[1]
HOME = sys.argv[2]
OUT = sys.argv[3]
FEE = 0.0015
SPLIT = "2026-04-30"
TRADE_USD = 7500.0
START_EQUITY = 50000.0
drops = Counter()


def daily(sym):
    for attempt in range(3):
        bars, err = fetch_bars(sym, "2025-08-01", "2026-12-18", HOME)
        if not err:
            return {b["date"]: b for b in bars}
        time.sleep(2)  # allow-wait
    return None


spy = daily("SPY")
if not spy:
    raise RuntimeError("SPY daily bars are unavailable")
sessions = sorted(spy)
sidx = {d: i for i, d in enumerate(sessions)}

files = sorted(f for f in glob.glob(os.path.join(PM, "*.json")) if "_" in os.path.basename(f))
events = []
cache = {}
for f in files:
    sym, d = os.path.basename(f)[:-5].rsplit("_", 1)
    if d not in sidx:
        drops["not_a_session"] += 1
        continue
    if sym not in cache:
        cache[sym] = daily(sym)
        time.sleep(0.3)  # allow-wait
    db = cache[sym]
    if not db:
        drops["no_daily"] += 1
        continue
    raw = json.load(open(f, encoding="utf-8"))
    bars = []
    for b in raw:
        t = dt.datetime.fromisoformat(b["date"])
        if dt.time(9, 30) <= t.time() < dt.time(16, 0) and t.date().isoformat() == d:
            bars.append({**b, "t": t})
    if not bars or bars[0]["t"].time() != dt.time(9, 30):
        drops["no_0930_bar"] += 1
        continue
    i = sidx[d]
    prev_d = sessions[i - 1]
    if prev_d not in db or d not in db:
        drops["daily_missing_prev_or_day"] += 1
        continue
    op = bars[0]["open"]
    if abs(db[d]["open"] / op - 1) > 0.01:
        drops["open_mismatch_gt1pct"] += 1
        continue
    pc = db[prev_d]["close"]
    gap = op / pc - 1
    if pc < 10 or gap > -0.03:
        drops["not_gap_down_3pct_or_px_lt10"] += 1
        continue
    prior = [db[s] for s in sessions[max(0, i - 15):i] if s in db]
    atr = None
    if len(prior) == 15:
        trs = [max(b["high"] - b["low"], abs(b["high"] - a["close"]),
                   abs(b["low"] - a["close"])) for a, b in zip(prior, prior[1:])]
        atr = sum(trs) / 14

    def exit_close(k):
        j = i + k
        if j >= len(sessions) or sessions[j] not in db:
            return None, None
        return db[sessions[j]]["close"], sessions[j]

    ev = {"sym": sym, "date": d, "open": op, "prev_close": pc, "gap": gap,
          "atr": atr, "split": "train" if d <= SPLIT else "test", "bars": bars,
          "i": i, "db": db}
    ev["x5"], ev["x5_date"] = exit_close(5)
    ev["x3"], _ = exit_close(3)
    ev["x10"], _ = exit_close(10)
    events.append(ev)


def net_usd(entry, exit_):
    return (exit_ / entry - 1 - 2 * FEE) * TRADE_USD


def bracket_open(ev, sl):
    entry, tp = ev["open"], ev["prev_close"]
    for b in ev["bars"]:
        if b["low"] <= sl:
            return sl, "sl_d0", ev["date"]
        if b["high"] >= tp:
            return tp, "tp_d0", ev["date"]
    for n in range(1, 6):
        j = ev["i"] + n
        if j >= len(sessions) or sessions[j] not in ev["db"]:
            return None
        d = sessions[j]
        b = ev["db"][d]
        if b["open"] <= sl:
            return b["open"], "sl_gap", d
        if b["open"] >= tp:
            return b["open"], "tp_gap", d
        if b["low"] <= sl:
            return sl, "sl", d
        if b["high"] >= tp:
            return tp, "tp", d
        if n == 5:
            return b["close"], "time", d
    return None


def close_series(ev, exit_date):
    end = sidx[exit_date]
    closes = {}
    last = None
    for d in sessions[ev["i"]:end + 1]:
        if d in ev["db"]:
            last = ev["db"][d]["close"]
        if last is not None:
            closes[d] = last
    return closes


clean_events = []
outcomes = {"A": [], "B": []}
exit_reasons = Counter()
for ev in events:
    if ev["x5"] is None:
        drops["no_x5"] += 1
        continue
    clean_events.append(ev)
    outcomes["A"].append({
        "sym": ev["sym"], "date": ev["date"], "split": ev["split"], "gap": ev["gap"],
        "entry": ev["open"], "exit": ev["x5"], "exit_date": ev["x5_date"],
        "net_usd": net_usd(ev["open"], ev["x5"]),
        "closes": close_series(ev, ev["x5_date"]), "reason": "time",
    })
    result = bracket_open(ev, ev["open"] * 0.90)
    if result is None:
        drops["bracket_no_outcome"] += 1
        continue
    exit_price, reason, exit_date = result
    exit_reasons[(ev["split"], reason)] += 1
    outcomes["B"].append({
        "sym": ev["sym"], "date": ev["date"], "split": ev["split"], "gap": ev["gap"],
        "entry": ev["open"], "exit": exit_price, "exit_date": exit_date,
        "net_usd": net_usd(ev["open"], exit_price),
        "closes": close_series(ev, exit_date), "reason": reason,
    })


def rounded(value, digits=2):
    return round(value, digits)


def spy_benchmark(start, end):
    gain = (spy[end]["close"] / spy[start]["close"] - 1) * START_EQUITY
    return {"start_date": start, "end_date": end,
            "net_usd": rounded(gain), "pct_on_50k": rounded(100 * gain / START_EQUITY, 3)}


def benchmark_periods(rows):
    result = {}
    for split in ("train", "test"):
        dates = [r["date"] for r in rows if r["split"] == split]
        result[split] = spy_benchmark(min(dates), max(dates)) if dates else None
    first = min(r["date"] for r in rows)
    last = max(r["exit_date"] for r in rows)
    result["all"] = spy_benchmark(first, last)
    return result


def trade_stats(taken, skipped, split):
    chosen = [p for p in taken if split == "all" or p["split"] == split]
    skipped_n = sum(1 for p in skipped if split == "all" or p["split"] == split)
    total = sum(p["net_usd"] for p in chosen)
    return {"taken": len(chosen), "skipped_full": skipped_n,
            "total_net_usd": rounded(total),
            "pct_on_50k": rounded(100 * total / START_EQUITY, 3),
            "mean_net_usd_per_trade": rounded(st.mean(p["net_usd"] for p in chosen)) if chosen else None}


def simulate(rows, cap, benchmarks):
    by_entry = defaultdict(list)
    for row in rows:
        by_entry[row["date"]].append(row)
    first = min(r["date"] for r in rows)
    last = max(r["exit_date"] for r in rows)
    sim_sessions = sessions[sidx[first]:sidx[last] + 1]
    occupied = []
    taken = []
    skipped = []
    equity = []
    max_open = 0
    for today in sim_sessions:
        occupied = [p for p in occupied if p["exit_date"] >= today]
        for row in sorted(by_entry.get(today, []), key=lambda r: (r["gap"], r["sym"])):
            if cap is not None and len(occupied) >= cap:
                skipped.append(row)
            else:
                occupied.append(row)
                taken.append(row)
        max_open = max(max_open, len(occupied))
        realised = sum(p["net_usd"] for p in taken if p["exit_date"] <= today)
        unrealised = 0.0
        for p in taken:
            if p["date"] <= today < p["exit_date"]:
                close = p["closes"].get(today)
                if close is not None:
                    unrealised += TRADE_USD * (close / p["entry"] - 1 - FEE)
        equity.append((today, START_EQUITY + realised + unrealised))

    result = {split: trade_stats(taken, skipped, split) for split in ("train", "test", "all")}
    for split in result:
        result[split]["spy_buy_hold"] = benchmarks[split]

    peak = START_EQUITY
    max_drawdown = 0.0
    previous = START_EQUITY
    worst_day = float("inf")
    month_ends = {}
    for d, value in equity:
        peak = max(peak, value)
        max_drawdown = max(max_drawdown, peak - value)
        worst_day = min(worst_day, value - previous)
        previous = value
        month_ends[d[:7]] = value
    month_previous = START_EQUITY
    positive_months = 0
    for value in month_ends.values():
        positive_months += value > month_previous
        month_previous = value
    result["all"].update({
        "max_drawdown_usd": rounded(max_drawdown),
        "max_drawdown_pct": rounded(100 * max_drawdown / START_EQUITY, 3),
        "worst_day_usd": rounded(worst_day),
        "months_positive": positive_months,
        "months_total": len(month_ends),
        "max_open_positions": max_open,
    })
    return result, taken, skipped


results = {"config": {"fee_each_way": FEE, "split": SPLIT, "trade_usd": TRADE_USD,
                       "starting_equity_usd": START_EQUITY},
           "drops": dict(sorted(drops.items())), "clean_events": len(clean_events),
           "outcome_events": {k: len(v) for k, v in outcomes.items()},
           "exit_reasons_B": {f"{a}:{b}": n for (a, b), n in sorted(exit_reasons.items())},
           "arms": {}}
arm_rows = {}
for variant in ("A", "B"):
    benchmarks = benchmark_periods(outcomes[variant])
    for cap in (4, 6, None):
        name = f"{variant}_cap{'unlimited' if cap is None else cap}"
        report, taken, skipped = simulate(outcomes[variant], cap, benchmarks)
        results["arms"][name] = report
        arm_rows[name] = (taken, skipped)


unlimited_skipped = all(results["arms"][f"{variant}_capunlimited"]["all"]["skipped_full"] == 0
                        for variant in ("A", "B"))
unlimited_sums = {}
for variant in ("A", "B"):
    name = f"{variant}_capunlimited"
    raw_sum = sum(p["net_usd"] for p in arm_rows[name][0])
    reported = results["arms"][name]["all"]["total_net_usd"]
    unlimited_sums[name] = abs(rounded(raw_sum) - reported) < 0.005
accounting = {}
for name, (taken, skipped) in arm_rows.items():
    variant = name[0]
    accounting[name] = len(taken) + len(skipped) == len(outcomes[variant])
results["self_check"] = {
    "clean_events_about_1005": len(clean_events),
    "unlimited_cap_skipped_full_zero": unlimited_skipped,
    "unlimited_trade_sum_equals_total": unlimited_sums,
    "taken_plus_skipped_equals_outcomes": accounting,
    "all_checks_pass": unlimited_skipped and all(unlimited_sums.values()) and all(accounting.values()),
}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2, sort_keys=True)

print("arm split taken skipped net_usd pct_50k mean_trade max_dd dd_pct worst_day pos_months total_months max_open spy_usd")
for name, report in results["arms"].items():
    for split in ("train", "test", "all"):
        row = report[split]
        values = [name, split, row["taken"], row["skipped_full"], f'{row["total_net_usd"]:.2f}',
                  f'{row["pct_on_50k"]:.3f}', f'{row["mean_net_usd_per_trade"]:.2f}',
                  f'{row.get("max_drawdown_usd", 0):.2f}', f'{row.get("max_drawdown_pct", 0):.3f}',
                  f'{row.get("worst_day_usd", 0):.2f}', row.get("months_positive", "-"),
                  row.get("months_total", "-"), row.get("max_open_positions", "-"),
                  f'{row["spy_buy_hold"]["net_usd"]:.2f}']
        print(" ".join(map(str, values)))
print("SELF_CHECK")
print(json.dumps(results["self_check"], sort_keys=True))
