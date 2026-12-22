"""EXP-33 evict-oldest portfolio simulation for the frozen EXP-25 event set."""
import datetime as dt
import glob
import json
import os
import statistics as st
import sys
import time
from collections import Counter, defaultdict


PM = sys.argv[1]
HOME = sys.argv[2]
OUT = sys.argv[3]
FEE = 0.0015
SPLIT = "2026-04-30"
TRADE_USD = 7500.0
START_EQUITY = 50000.0
CAP = 6
drops = Counter()


def fetch_bars(symbol, start, end, home):
    """Read the inclusive daily range from the existing Yahoo cache."""
    cache_path = os.path.join(home, "data", "yahoo", f"{symbol}.json")
    try:
        with open(cache_path, encoding="utf-8") as fh:
            cached = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        return [], f"Cannot read Yahoo cache for {symbol}: {exc}"
    return [bar for bar in cached if start <= bar["date"] <= end], None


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

files = sorted(f for f in glob.glob(os.path.join(PM, "*.json"))
               if "_" in os.path.basename(f))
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
    with open(f, encoding="utf-8") as fh:
        raw = json.load(fh)
    bars = []
    for b in raw:
        timestamp = dt.datetime.fromisoformat(b["date"])
        if (dt.time(9, 30) <= timestamp.time() < dt.time(16, 0)
                and timestamp.date().isoformat() == d):
            bars.append({**b, "t": timestamp})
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
                   abs(b["low"] - a["close"]))
               for a, b in zip(prior, prior[1:])]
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
        "sym": ev["sym"], "date": ev["date"], "split": ev["split"],
        "gap": ev["gap"], "entry": ev["open"], "exit": ev["x5"],
        "exit_date": ev["x5_date"], "net_usd": net_usd(ev["open"], ev["x5"]),
        "closes": close_series(ev, ev["x5_date"]), "reason": "time", "db": ev["db"],
    })
    result = bracket_open(ev, ev["open"] * 0.90)
    if result is None:
        drops["bracket_no_outcome"] += 1
        continue
    exit_price, reason, exit_date = result
    exit_reasons[(ev["split"], reason)] += 1
    outcomes["B"].append({
        "sym": ev["sym"], "date": ev["date"], "split": ev["split"],
        "gap": ev["gap"], "entry": ev["open"], "exit": exit_price,
        "exit_date": exit_date, "net_usd": net_usd(ev["open"], exit_price),
        "closes": close_series(ev, exit_date), "reason": reason, "db": ev["db"],
    })


def rounded(value, digits=2):
    return round(value, digits)


def period_positions(taken, split):
    return [p for p in taken if split == "all" or p["split"] == split]


def equity_curve(chosen):
    if not chosen:
        return []
    first = min(p["date"] for p in chosen)
    last = max(p["actual_exit_date"] for p in chosen)
    curve = []
    for today in sessions[sidx[first]:sidx[last] + 1]:
        realised = sum(p["actual_net_usd"] for p in chosen
                       if p["actual_exit_date"] <= today)
        unrealised = 0.0
        for p in chosen:
            if p["date"] <= today < p["actual_exit_date"]:
                close = p["closes"].get(today)
                if close is not None:
                    unrealised += TRADE_USD * (close / p["entry"] - 1 - FEE)
        curve.append((today, START_EQUITY + realised + unrealised))
    return curve


def drawdown_stats(chosen):
    peak = START_EQUITY
    max_drawdown = 0.0
    max_drawdown_date = None
    for d, value in equity_curve(chosen):
        peak = max(peak, value)
        drawdown = peak - value
        if drawdown > max_drawdown:
            max_drawdown = drawdown
            max_drawdown_date = d
    return {"max_drawdown_usd": rounded(max_drawdown),
            "max_drawdown_pct": rounded(100 * max_drawdown / START_EQUITY, 3),
            "max_drawdown_date": max_drawdown_date}


def trade_stats(taken, skipped, split):
    chosen = period_positions(taken, split)
    rejected = period_positions(skipped, split)
    evicted = [p for p in chosen if p["evicted"]]
    total = sum(p["actual_net_usd"] for p in chosen)
    result = {
        "taken": len(chosen),
        "skipped_full": len(rejected),
        "evictions": len(evicted),
        "total_net_usd": rounded(total),
        "pct_on_50k": rounded(100 * total / START_EQUITY, 3),
        "mean_net_usd_per_trade": rounded(st.mean(p["actual_net_usd"] for p in chosen))
        if chosen else None,
        "evicted_mean_actual_net_usd": rounded(st.mean(p["actual_net_usd"] for p in evicted))
        if evicted else None,
        "evicted_mean_original_net_usd": rounded(st.mean(p["net_usd"] for p in evicted))
        if evicted else None,
    }
    result.update(drawdown_stats(chosen))
    return result


def evictable_position(occupied, today):
    previous = sessions[sidx[today] - 1]
    eligible = []
    for position in occupied:
        today_bar = position["db"].get(today)
        previous_bar = position["db"].get(previous)
        if position["date"] == today or today_bar is None or previous_bar is None:
            continue
        mark_return = previous_bar["close"] / position["entry"] - 1 - FEE
        eligible.append((position["date"], mark_return, position["sym"], position,
                         today_bar["open"]))
    if not eligible:
        return None
    _, _, _, position, exit_open = min(eligible, key=lambda item: item[:3])
    return position, exit_open


def simulate(rows, cap, evict):
    by_entry = defaultdict(list)
    for row in rows:
        by_entry[row["date"]].append(row)
    first = min(r["date"] for r in rows)
    last = max(r["exit_date"] for r in rows)
    occupied = []
    taken = []
    skipped = []
    max_open = 0
    for today in sessions[sidx[first]:sidx[last] + 1]:
        occupied = [p for p in occupied if p["actual_exit_date"] >= today]
        for row in sorted(by_entry.get(today, []), key=lambda r: (r["gap"], r["sym"])):
            if cap is not None and len(occupied) >= cap:
                victim = evictable_position(occupied, today) if evict else None
                if victim is None:
                    skipped.append(row)
                    continue
                position, exit_open = victim
                position["evicted"] = True
                position["actual_exit"] = exit_open
                position["actual_exit_date"] = today
                position["actual_net_usd"] = net_usd(position["entry"], exit_open)
                position["actual_reason"] = "evicted"
                occupied.remove(position)
            position = dict(row)
            position.update({"evicted": False, "actual_exit": row["exit"],
                             "actual_exit_date": row["exit_date"],
                             "actual_net_usd": row["net_usd"],
                             "actual_reason": row["reason"]})
            occupied.append(position)
            taken.append(position)
        max_open = max(max_open, len(occupied))
    report = {split: trade_stats(taken, skipped, split)
              for split in ("train", "test", "all")}
    report["all"]["max_open_positions"] = max_open
    return report, taken, skipped


results = {
    "config": {"fee_each_way": FEE, "split": SPLIT, "trade_usd": TRADE_USD,
               "starting_equity_usd": START_EQUITY, "cap": CAP},
    "drops": dict(sorted(drops.items())),
    "clean_events": len(clean_events),
    "outcome_events": {key: len(value) for key, value in outcomes.items()},
    "exit_reasons_B": {f"{a}:{b}": n for (a, b), n in sorted(exit_reasons.items())},
    "variants": {},
}

simulation_rows = {}
for variant in ("A", "B"):
    variant_results = {}
    for label, cap, evict in (("evict_on", CAP, True),
                              ("exp31_cap6", CAP, False),
                              ("exp31_unlimited", None, False)):
        report, taken, skipped = simulate(outcomes[variant], cap, evict)
        variant_results[label] = report
        simulation_rows[(variant, label)] = (taken, skipped)
    candidate = variant_results["evict_on"]
    baseline = variant_results["exp31_cap6"]
    train_better = candidate["train"]["total_net_usd"] > baseline["train"]["total_net_usd"]
    test_better = candidate["test"]["total_net_usd"] > baseline["test"]["total_net_usd"]
    dd_allowed = candidate["all"]["max_drawdown_usd"] <= 1.5 * baseline["all"]["max_drawdown_usd"]
    variant_results["verdict"] = {
        "train_net_higher_than_exp31_cap6": train_better,
        "test_net_higher_than_exp31_cap6": test_better,
        "drawdown_at_most_1_5x_exp31_cap6": dd_allowed,
        "decision": "CANDIDATE" if train_better and test_better and dd_allowed else "NO_CHANGE",
    }
    results["variants"][variant] = variant_results


expected = {
    "A": {"train": 3803.53, "test": 2738.51},
    "B": {"train": 4571.73, "test": -4808.75},
}
reproduces = {}
accounting = {}
max_open_checks = {}
for variant in ("A", "B"):
    baseline = results["variants"][variant]["exp31_cap6"]
    reproduces[variant] = {
        split: baseline[split]["total_net_usd"] == amount
        for split, amount in expected[variant].items()
    }
    for label in ("evict_on", "exp31_cap6", "exp31_unlimited"):
        taken, skipped = simulation_rows[(variant, label)]
        accounting[f"{variant}_{label}"] = len(taken) + len(skipped) == len(outcomes[variant])
    max_open_checks[variant] = results["variants"][variant]["evict_on"]["all"][
        "max_open_positions"] <= CAP

results["self_check"] = {
    "evict_off_reproduces_exp31_cap6": reproduces,
    "evict_on_max_open_at_most_6": max_open_checks,
    "taken_plus_skipped_equals_events": accounting,
}
results["self_check"]["all_checks_pass"] = (
    all(all(checks.values()) for checks in reproduces.values())
    and all(max_open_checks.values()) and all(accounting.values())
)

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2, sort_keys=True)

print("variant split taken skipped_full evictions net_usd max_dd_usd dd_pct_50k "
      "evicted_actual_mean evicted_original_mean cap6_taken cap6_skipped cap6_net_usd "
      "cap6_max_dd unlimited_taken unlimited_skipped unlimited_net_usd unlimited_max_dd")
for variant in ("A", "B"):
    arms = results["variants"][variant]
    for split in ("train", "test", "all"):
        row = arms["evict_on"][split]
        cap6 = arms["exp31_cap6"][split]
        unlimited = arms["exp31_unlimited"][split]
        values = [
            variant, split, row["taken"], row["skipped_full"], row["evictions"],
            f'{row["total_net_usd"]:.2f}', f'{row["max_drawdown_usd"]:.2f}',
            f'{row["max_drawdown_pct"]:.3f}',
            "-" if row["evicted_mean_actual_net_usd"] is None
            else f'{row["evicted_mean_actual_net_usd"]:.2f}',
            "-" if row["evicted_mean_original_net_usd"] is None
            else f'{row["evicted_mean_original_net_usd"]:.2f}',
            cap6["taken"], cap6["skipped_full"], f'{cap6["total_net_usd"]:.2f}',
            f'{cap6["max_drawdown_usd"]:.2f}', unlimited["taken"],
            unlimited["skipped_full"], f'{unlimited["total_net_usd"]:.2f}',
            f'{unlimited["max_drawdown_usd"]:.2f}',
        ]
        print(" ".join(map(str, values)))
    verdict = arms["verdict"]
    print(f'{variant} VERDICT {verdict["decision"]} '
          f'train_better={verdict["train_net_higher_than_exp31_cap6"]} '
          f'test_better={verdict["test_net_higher_than_exp31_cap6"]} '
          f'dd_within_1.5x={verdict["drawdown_at_most_1_5x_exp31_cap6"]}')
print("SELF_CHECK")
print(json.dumps(results["self_check"], sort_keys=True))
