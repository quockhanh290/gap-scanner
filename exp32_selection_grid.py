"""EXP-32 frozen 60-configuration selection grid with random controls."""

import datetime as dt
import glob
import json
import math
import os
import random
import statistics as st
import sys
from collections import Counter, defaultdict


PM = sys.argv[1]
HOME = sys.argv[2]
OUT = sys.argv[3]
FEATURE_PATH = r"C:\Users\quock\AppData\Local\Temp\claude\s\918748792239\scratchpad\exp27_events.json"
FEATURES = (
    "gap", "pm_gap", "open_vs_pm", "pm_trend", "log_pm_dollar_vol",
    "dist_high60", "dist_low60", "ret5", "relvol_prev", "atr_pct",
    "spy_gap", "breadth",
)
FEE = 0.0015
SPLIT = "2026-04-30"
TRADE_USD = 7500.0
START_EQUITY = 50000.0
CAP = 6
drops = Counter()


def daily(sym):
    """Read the existing Yahoo cache, without network access or non-stdlib imports."""
    path = os.path.join(HOME, "data", "yahoo", f"{sym}.json")
    try:
        with open(path, encoding="utf-8") as fh:
            bars = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    return {b["date"]: b for b in bars if "2025-08-01" <= b["date"] <= "2026-12-18"}


spy = daily("SPY")
if not spy:
    raise RuntimeError("SPY daily bars are unavailable in the Yahoo cache")
sessions = sorted(spy)
sidx = {date: i for i, date in enumerate(sessions)}


# This is deliberately the EXP-31 event builder, reproduced locally.
files = sorted(f for f in glob.glob(os.path.join(PM, "*.json")) if "_" in os.path.basename(f))
events = []
cache = {}
for path in files:
    sym, date = os.path.basename(path)[:-5].rsplit("_", 1)
    if date not in sidx:
        drops["not_a_session"] += 1
        continue
    if sym not in cache:
        cache[sym] = daily(sym)
    db = cache[sym]
    if not db:
        drops["no_daily"] += 1
        continue
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    bars = []
    for bar in raw:
        when = dt.datetime.fromisoformat(bar["date"])
        if dt.time(9, 30) <= when.time() < dt.time(16) and when.date().isoformat() == date:
            bars.append({**bar, "t": when})
    if not bars or bars[0]["t"].time() != dt.time(9, 30):
        drops["no_0930_bar"] += 1
        continue
    i = sidx[date]
    prev_date = sessions[i - 1]
    if prev_date not in db or date not in db:
        drops["daily_missing_prev_or_day"] += 1
        continue
    entry = bars[0]["open"]
    if abs(db[date]["open"] / entry - 1) > 0.01:
        drops["open_mismatch_gt1pct"] += 1
        continue
    prev_close = db[prev_date]["close"]
    event_gap = entry / prev_close - 1
    if prev_close < 10 or event_gap > -0.03:
        drops["not_gap_down_3pct_or_px_lt10"] += 1
        continue

    def exit_close(k):
        j = i + k
        if j >= len(sessions) or sessions[j] not in db:
            return None, None
        return db[sessions[j]]["close"], sessions[j]

    x5, x5_date = exit_close(5)
    events.append({
        "sym": sym, "date": date, "open": entry, "prev_close": prev_close,
        "event_gap": event_gap, "split": "train" if date <= SPLIT else "test",
        "bars": bars, "i": i, "db": db, "x5": x5, "x5_date": x5_date,
    })


def net_usd(entry, exit_price):
    return (exit_price / entry - 1 - 2 * FEE) * TRADE_USD


def bracket_open(event, stop):
    entry, target = event["open"], event["prev_close"]
    for bar in event["bars"]:
        if bar["low"] <= stop:
            return stop, "sl_d0", event["date"]
        if bar["high"] >= target:
            return target, "tp_d0", event["date"]
    for n in range(1, 6):
        j = event["i"] + n
        if j >= len(sessions) or sessions[j] not in event["db"]:
            return None
        date = sessions[j]
        bar = event["db"][date]
        if bar["open"] <= stop:
            return bar["open"], "sl_gap", date
        if bar["open"] >= target:
            return bar["open"], "tp_gap", date
        if bar["low"] <= stop:
            return stop, "sl", date
        if bar["high"] >= target:
            return target, "tp", date
        if n == 5:
            return bar["close"], "time", date
    return None


def close_series(event, exit_date):
    closes = {}
    last = None
    for date in sessions[event["i"]:sidx[exit_date] + 1]:
        if date in event["db"]:
            last = event["db"][date]["close"]
        if last is not None:
            closes[date] = last
    return closes


clean_events = []
base_outcomes = {"A": [], "B": []}
for event in events:
    if event["x5"] is None:
        drops["no_x5"] += 1
        continue
    clean_events.append(event)
    common = {
        "sym": event["sym"], "date": event["date"], "split": event["split"],
        "event_gap": event["event_gap"], "entry": event["open"],
    }
    base_outcomes["A"].append({
        **common, "exit": event["x5"], "exit_date": event["x5_date"],
        "net_usd": net_usd(event["open"], event["x5"]),
        "closes": close_series(event, event["x5_date"]), "reason": "time",
    })
    result = bracket_open(event, event["open"] * 0.90)
    if result is None:
        drops["bracket_no_outcome"] += 1
        continue
    exit_price, reason, exit_date = result
    base_outcomes["B"].append({
        **common, "exit": exit_price, "exit_date": exit_date,
        "net_usd": net_usd(event["open"], exit_price),
        "closes": close_series(event, exit_date), "reason": reason,
    })


with open(FEATURE_PATH, encoding="utf-8") as fh:
    feature_source = json.load(fh)
feature_index = {(row["sym"], row["date"]): row for row in feature_source}
source_null_rows = sum(any(row.get(feature) is None for feature in FEATURES) for row in feature_source)


def attach_features(rows):
    joined = []
    missing = 0
    nulls = 0
    for row in rows:
        feature_row = feature_index.get((row["sym"], row["date"]))
        if feature_row is None:
            missing += 1
            continue
        if any(feature_row.get(feature) is None for feature in FEATURES):
            nulls += 1
            continue
        joined.append({**row, **{feature: feature_row[feature] for feature in FEATURES}})
    return joined, missing, nulls


outcomes = {}
join_counts = {}
for variant in ("A", "B"):
    outcomes[variant], missing, nulls = attach_features(base_outcomes[variant])
    join_counts[variant] = {"missing_feature_row": missing, "null_feature_row": nulls,
                            "kept": len(outcomes[variant])}


def percentile(values, p):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * p
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def terciles(rows, feature):
    values = [row[feature] for row in rows if row["split"] == "train"]
    return percentile(values, 1 / 3), percentile(values, 2 / 3)


def passes(row, filter_spec):
    if filter_spec is None:
        return True
    feature, bin_name, q1, q2 = filter_spec
    value = row[feature]
    if bin_name == "low":
        return value <= q1
    if bin_name == "mid":
        return q1 < value <= q2
    return value > q2


def equity_drawdown(taken):
    first = min(row["date"] for row in taken)
    last = max(row["exit_date"] for row in taken)
    equity = []
    for today in sessions[sidx[first]:sidx[last] + 1]:
        realised = sum(row["net_usd"] for row in taken if row["exit_date"] <= today)
        unrealised = 0.0
        for row in taken:
            if row["date"] <= today < row["exit_date"]:
                close = row["closes"].get(today)
                if close is not None:
                    unrealised += TRADE_USD * (close / row["entry"] - 1 - FEE)
        equity.append((today, START_EQUITY + realised + unrealised))
    peak = START_EQUITY
    maximum = 0.0
    for _, value in equity:
        peak = max(peak, value)
        maximum = max(maximum, peak - value)
    return maximum


def simulate(rows, filter_spec=None, priority=("gap", "asc"), random_seed=None,
             mark_equity=False, baseline_gap=False):
    """Run six slots. Fast null runs omit daily equity marking."""
    by_date = defaultdict(list)
    for row in rows:
        by_date[row["date"]].append(row)
    occupied = []
    taken = []
    skipped_full = []
    skipped_filter = []
    rng = random.Random(random_seed) if random_seed is not None else None
    for today in sorted(by_date):
        # A position remains occupied on its exit date and frees next session.
        occupied = [row for row in occupied if row["exit_date"] >= today]
        day_rows = list(by_date[today])
        if rng is not None:
            day_rows.sort(key=lambda row: row["sym"])
            rng.shuffle(day_rows)
        else:
            feature, direction = priority
            if baseline_gap:
                day_rows.sort(key=lambda row: (row["event_gap"], row["sym"]))
            elif direction == "asc":
                day_rows.sort(key=lambda row: (row[feature], row["sym"]))
            else:
                day_rows.sort(key=lambda row: (-row[feature], row["sym"]))
        for row in day_rows:
            if not passes(row, filter_spec):
                skipped_filter.append(row)
            elif len(occupied) >= CAP:
                skipped_full.append(row)
            else:
                occupied.append(row)
                taken.append(row)
    totals = {split: sum(row["net_usd"] for row in taken if row["split"] == split)
              for split in ("train", "test")}
    counts = {split: sum(row["split"] == split for row in taken) for split in ("train", "test")}
    report = {
        "train_usd": round(totals["train"], 2), "test_usd": round(totals["test"], 2),
        "taken": len(taken), "taken_train": counts["train"], "taken_test": counts["test"],
        "skipped": len(skipped_full) + len(skipped_filter),
        "skipped_full": len(skipped_full), "skipped_filter": len(skipped_filter),
        "accounting_ok": len(taken) + len(skipped_full) + len(skipped_filter) == len(rows),
    }
    if mark_equity:
        report["max_drawdown_usd"] = round(equity_drawdown(taken), 2)
        report["max_drawdown_pct"] = round(100 * report["max_drawdown_usd"] / START_EQUITY, 3)
    return report, taken


def configs_for(rows):
    configs = []
    for feature in FEATURES:
        for direction in ("asc", "desc"):
            configs.append({"name": f"priority:{feature}:{direction}",
                            "filter": None, "priority": (feature, direction)})
    for feature in FEATURES:
        q1, q2 = terciles(rows, feature)
        for bin_name in ("low", "mid", "high"):
            configs.append({"name": f"filter:{feature}:{bin_name}",
                            "filter": (feature, bin_name, q1, q2),
                            "priority": ("gap", "asc"), "q1": q1, "q2": q2})
    return configs


def run_grid(rows):
    table = []
    for config in configs_for(rows):
        report, _ = simulate(rows, config["filter"], config["priority"])
        table.append({"name": config["name"], **report,
                      **({"q1": config["q1"], "q2": config["q2"]} if "q1" in config else {})})
    return table


def permuted_rows(rows, seed):
    vectors = [tuple(row[feature] for feature in FEATURES) for row in rows]
    random.Random(seed).shuffle(vectors)
    shuffled = []
    for row, vector in zip(rows, vectors):
        shuffled.append({**row, **dict(zip(FEATURES, vector))})
    return shuffled


results = {
    "config": {"fee_each_way": FEE, "split": SPLIT, "trade_usd": TRADE_USD,
               "starting_equity_usd": START_EQUITY, "slots": CAP,
               "feature_path": FEATURE_PATH, "R_seeds": [0, 199], "S_seeds": [1000, 1199]},
    "event_build_drops": dict(sorted(drops.items())),
    "events": {"exp31_clean": len(clean_events), "feature_source": len(feature_source),
               "feature_source_null_rows": source_null_rows, "join": join_counts},
    "variants": {},
}

for variant in ("A", "B"):
    rows = outcomes[variant]
    baseline, baseline_taken = simulate(rows, baseline_gap=True, mark_equity=True)
    baseline_row = {"name": "baseline", **baseline}
    table = run_grid(rows)
    chosen_row = max(table, key=lambda row: row["train_usd"])
    chosen_config = next(config for config in configs_for(rows) if config["name"] == chosen_row["name"])
    chosen_full, _ = simulate(rows, chosen_config["filter"], chosen_config["priority"], mark_equity=True)

    r_values = []
    for seed in range(200):
        report, _ = simulate(rows, random_seed=seed)
        r_values.append(report["test_usd"])

    s_values = []
    for seed in range(1000, 1200):
        shuffled = permuted_rows(rows, seed)
        null_table = run_grid(shuffled)
        null_chosen = max(null_table, key=lambda row: row["train_usd"])
        s_values.append(null_chosen["test_usd"])

    r_band = {f"p{int(p * 100):02d}": round(percentile(r_values, p), 2)
              for p in (0.05, 0.50, 0.95)}
    s_band = {f"p{int(p * 100):02d}": round(percentile(s_values, p), 2)
              for p in (0.05, 0.50, 0.95)}
    rank_r = 100 * sum(value <= chosen_row["test_usd"] for value in r_values) / len(r_values)
    rank_s = 100 * sum(value <= chosen_row["test_usd"] for value in s_values) / len(s_values)
    conditions = {
        "test_above_R_p95": chosen_row["test_usd"] > r_band["p95"],
        "test_above_S_p95": chosen_row["test_usd"] > s_band["p95"],
        "test_above_baseline": chosen_row["test_usd"] > baseline["test_usd"],
        "drawdown_within_1_5x_baseline": (chosen_full["max_drawdown_usd"] <=
                                           1.5 * baseline["max_drawdown_usd"]),
    }
    verdict = "CANDIDATE" if all(conditions.values()) else "DO NOT CHANGE SCANNER CONFIGURATION"

    # An explicitly EXP-31-style restricted reference uses its internal gap field.
    reference, _ = simulate(rows, baseline_gap=True)
    comparison = {
        split: {"baseline_usd": baseline[f"{split}_usd"],
                "exp31_restricted_usd": reference[f"{split}_usd"],
                "difference_usd": round(baseline[f"{split}_usd"] - reference[f"{split}_usd"], 2),
                "within_few_dollars": abs(baseline[f"{split}_usd"] - reference[f"{split}_usd"]) <= 5}
        for split in ("train", "test")
    }
    accounting_failures = [row["name"] for row in [baseline_row] + table if not row["accounting_ok"]]
    results["variants"][variant] = {
        "table": [baseline_row] + table,
        "chosen": {**chosen_row, "max_drawdown_usd": chosen_full["max_drawdown_usd"],
                   "max_drawdown_pct": chosen_full["max_drawdown_pct"]},
        "baseline": baseline_row, "R_test_usd": r_values, "S_test_usd": s_values,
        "R_band": r_band, "S_band": s_band,
        "chosen_percentile_rank_R": round(rank_r, 1),
        "chosen_percentile_rank_S": round(rank_s, 1),
        "verdict_conditions": conditions, "verdict": verdict,
        "self_check": {"baseline_vs_exp31_restricted": comparison,
                       "config_accounting_failures": accounting_failures,
                       "all_config_accounting_ok": not accounting_failures},
    }

results["self_check"] = {
    "event_count": {"exp31_clean": len(clean_events),
                    "A_kept": len(outcomes["A"]), "B_kept": len(outcomes["B"]),
                    "A_dropped_for_features": join_counts["A"]["missing_feature_row"] + join_counts["A"]["null_feature_row"],
                    "B_dropped_for_features": join_counts["B"]["missing_feature_row"] + join_counts["B"]["null_feature_row"]},
    "all_pass": all(
        results["variants"][variant]["self_check"]["all_config_accounting_ok"] and
        all(item["within_few_dollars"] for item in
            results["variants"][variant]["self_check"]["baseline_vs_exp31_restricted"].values())
        for variant in ("A", "B")
    ),
}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(results, fh, indent=2, sort_keys=True)

print("EXP-32 SELECTION GRID")
print(f"FEATURES source={len(feature_source)} source_null={source_null_rows} "
      f"exp31_events={len(clean_events)} A_kept={len(outcomes['A'])} B_kept={len(outcomes['B'])} "
      f"A_dropped={results['self_check']['event_count']['A_dropped_for_features']} "
      f"B_dropped={results['self_check']['event_count']['B_dropped_for_features']}")
print("R uses random.Random(seed), fixed seeds 0-199; S uses random.Random(seed), fixed seeds 1000-1199.")
for variant in ("A", "B"):
    data = results["variants"][variant]
    print(f"VARIANT {variant}")
    print("TABLE name train_usd test_usd taken")
    for row in data["table"]:
        print(f"{row['name']} {row['train_usd']:.2f} {row['test_usd']:.2f} {row['taken']}")
    chosen = data["chosen"]
    baseline = data["baseline"]
    print(f"CHOSEN {chosen['name']} train_usd={chosen['train_usd']:.2f} "
          f"test_usd={chosen['test_usd']:.2f} taken={chosen['taken']}")
    print(f"DRAWDOWN chosen_usd={chosen['max_drawdown_usd']:.2f} "
          f"chosen_pct={chosen['max_drawdown_pct']:.3f} baseline_usd={baseline['max_drawdown_usd']:.2f} "
          f"baseline_pct={baseline['max_drawdown_pct']:.3f}")
    print(f"R_BAND p05={data['R_band']['p05']:.2f} p50={data['R_band']['p50']:.2f} "
          f"p95={data['R_band']['p95']:.2f}")
    print(f"S_BAND p05={data['S_band']['p05']:.2f} p50={data['S_band']['p50']:.2f} "
          f"p95={data['S_band']['p95']:.2f}")
    print(f"PERCENTILE_RANK R={data['chosen_percentile_rank_R']:.1f} S={data['chosen_percentile_rank_S']:.1f}")
    print(f"VERDICT {data['verdict']} conditions={json.dumps(data['verdict_conditions'], sort_keys=True)}")
    print("SELF_CHECK_BASELINE " + json.dumps(
        data["self_check"]["baseline_vs_exp31_restricted"], sort_keys=True))
    print("SELF_CHECK_ACCOUNTING " + json.dumps({
        "all_config_accounting_ok": data["self_check"]["all_config_accounting_ok"],
        "failures": data["self_check"]["config_accounting_failures"]}, sort_keys=True))
print("SELF_CHECK " + json.dumps(results["self_check"], sort_keys=True))
