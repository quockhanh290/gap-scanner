#!/usr/bin/env python3
"""
Backtest gap-down 2018-2022 — OUT-OF-SAMPLE cho các kết luận rút từ 2025-2026.

Nguồn: Yahoo chart API trực tiếp (split-adjusted, CHƯA trừ cổ tức):
  GET query2.finance.yahoo.com/v8/finance/chart/{SYM}?period1&period2&interval=1d
Tải 2017-06-01 -> 2023-08-01 (đệm 60 phiên trước cho đặc trưng, 60 phiên sau
cho outcome của sự kiện cuối 2022), cache xuống data_cache_2018_2022/{SYM}.json.

Universe: top 600 market cap HIỆN TẠI (scanner.get_universe) => survivorship
bias NẶNG hơn 2025-2026: mã lớn năm 2018 đã rớt đài/delist không có trong mẫu,
mã IPO sau 2018 chỉ có data từ ngày lên sàn.

PHẦN 1: recovery stats (định nghĩa y hệt backtest.py) cho sự kiện
  2018-01-01..2022-12-31, theo tầng + theo năm.
PHẦN 2: characteristics theo nhóm A/B/C/D (y hệt characterize.py) + đối chiếu
  hướng phân biệt (median A - median D) với giai đoạn 2025-2026.
PHẦN 3: STRATEGY V1 — luật ĐÓNG BĂNG từ 2025-2026, không sửa theo data mới:
  Vào (close ngày gap): gap [-10%,-3%], gap_filled_pct >= 30, close_position
  >= 0.6, rel_volume <= 1.5, distance_from_high60 <= -10%.
  Ra: (a) phiên đầu close >= prev_close -> bán close đó; (b) T+20 -> bán close;
  (c) low <= entry*0.88 -> ra tại min(open phiên đó, entry*0.88).
  Nếu cùng phiên chạm cả stop và điều kiện hồi: ưu tiên STOP (thận trọng,
  vì low xảy ra trong phiên trước khi biết close).
  Phí 0.15%/chiều trừ thẳng vào return mỗi lệnh.
  Vốn 100.000, mỗi lệnh 10% equity lúc vào, tối đa 10 vị thế, 1 vị thế/mã,
  thừa tín hiệu ưu tiên gap_filled_pct cao nhất. MTM theo ngày.
  Benchmark: SPY mua-giữ 2018-01-02 -> 2022-12-30.

Chạy: python3 backtest_2018_2022.py [--skip-download]
Xuất: reports/backtest_2018_2022.md + reports/backtest_2018_2022.json
"""
import json, os, statistics, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scanner import get_universe, tier  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "data_cache_2018_2022")
OUT_DIR = os.path.join(HERE, "reports")
YH = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
NY = ZoneInfo("America/New_York")
P1 = int(datetime(2017, 6, 1, tzinfo=timezone.utc).timestamp())
P2 = int(datetime(2023, 8, 1, tzinfo=timezone.utc).timestamp())
EV_FROM, EV_TO = "2018-01-01", "2022-12-31"
HORIZONS = [1, 3, 5, 10, 20]
RECOVERY_MARKS = [5, 10, 20, 60]
MIN_PRICE, MIN_GAP = 10.0, -3.0

# ---------- universe ----------

def load_universe():
    for attempt in range(3):
        u = get_universe(600, 2e9)
        if len(u) >= 100:
            print(f"Universe (Nasdaq screener): {len(u)} mã", file=sys.stderr, flush=True)
            return u, "nasdaq_screener_current_top600"
        print(f"get_universe trả {len(u)} mã (lần {attempt+1}) — chờ 60s thử lại", file=sys.stderr, flush=True)
        time.sleep(60)
    # fallback: dựng từ các báo cáo đã có
    syms, names = {}, {}
    try:
        d = json.load(open(os.path.join(OUT_DIR, "gap_scan_2026-10-29.json")))
        for h in d.get("hits", []):
            syms[h["symbol"]] = h.get("market_cap") or 0
            names[h["symbol"]] = h.get("name") or ""
    except Exception:
        pass
    try:
        d = json.load(open(os.path.join(OUT_DIR, "backtest_gap_forward.json")))
        for e in d.get("events", []):
            syms.setdefault(e["symbol"], 0)
            names.setdefault(e["symbol"], e.get("name") or "")
    except Exception:
        pass
    u = [{"symbol": s, "name": names.get(s, ""), "market_cap": syms[s], "sector": ""} for s in sorted(syms)]
    print(f"Universe FALLBACK từ báo cáo cũ: {len(u)} mã", file=sys.stderr, flush=True)
    return u, "fallback_from_prior_reports"

# ---------- download ----------

def fetch_yahoo(sym):
    """Tải 1 mã, cache xuống đĩa. Trả (sym, bars) — bars tăng dần theo ngày."""
    path = os.path.join(CACHE_DIR, f"{sym}.json")
    if os.path.exists(os.path.join(CACHE_DIR, f"{sym}.missing")):
        return sym, []  # đã probe: Yahoo không có data mã này trong cửa sổ (IPO sau 2023...)
    if os.path.exists(path):
        try:
            bars = json.load(open(path))
            if len(bars) >= 50:
                return sym, bars
        except Exception:
            pass
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1={P1}&period2={P2}&interval=1d")
    for attempt, wait in enumerate((0, 5, 15, 30)):
        if wait:
            time.sleep(wait)
        try:
            r = requests.get(url, headers=YH, timeout=30)
            if r.status_code == 429:
                continue
            if r.status_code != 200:
                continue
            res = (r.json().get("chart") or {}).get("result")
            if not res:
                continue
            ts = res[0].get("timestamp") or []
            q = ((res[0].get("indicators") or {}).get("quote") or [{}])[0]
            bars = []
            for i, t in enumerate(ts):
                o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
                if None in (o, h, l, c):
                    continue
                bars.append({"date": datetime.fromtimestamp(t, NY).date().isoformat(),
                             "open": o, "high": h, "low": l, "close": c,
                             "volume": q["volume"][i] or 0})
            bars.sort(key=lambda b: b["date"])
            if len(bars) >= 50:
                with open(path, "w") as f:
                    json.dump(bars, f)
                return sym, bars
            return sym, bars  # mã mới lên sàn: ít bar nhưng là data thật
        except Exception:
            continue
    return sym, []

def download_all(symbols):
    os.makedirs(CACHE_DIR, exist_ok=True)
    data = {}
    todo = list(symbols)
    for workers in (5, 3):
        if not todo:
            break
        print(f"Tải {len(todo)} mã với {workers} workers...", file=sys.stderr, flush=True)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(fetch_yahoo, todo))
        failed = []
        for sym, bars in results:
            if bars:
                data[sym] = bars
            else:
                failed.append(sym)
        print(f"  xong: {len(data)} có data, fail đợt này: {len(failed)}", file=sys.stderr, flush=True)
        todo = failed
        if failed and workers == 5 and len(failed) > 0.10 * len(symbols):
            print("  fail >10% -> giảm còn 3 workers cho đợt retry", file=sys.stderr, flush=True)
    print(f"Tải xong: {len(data)}/{len(symbols)} mã có dữ liệu ({100.0*len(data)/max(1,len(symbols)):.1f}%)",
          file=sys.stderr, flush=True)
    return data

# ---------- thống kê dùng chung ----------

def pct(num, den):
    return round(100.0 * num / den, 1) if den else None

def mean_(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None

def med_(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None

def find_events(sym, name, bars):
    """Y hệt backtest.find_events; thêm features của characterize + chỉ số i."""
    evs = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if not prev["close"]:
            continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap > MIN_GAP or cur["close"] < MIN_PRICE:
            continue
        if not (EV_FROM <= cur["date"] <= EV_TO):
            continue
        fwd = bars[i + 1:]
        ev = {"symbol": sym, "name": name, "date": cur["date"], "idx": i,
              "gap_pct": round(gap, 2), "tier": tier(gap),
              "prev_close": prev["close"], "gap_close": cur["close"], "n_forward": len(fwd)}
        for k in HORIZONS:
            if len(fwd) >= k:
                ev[f"ret_t{k}"] = (fwd[k - 1]["close"] / cur["close"] - 1) * 100
        if len(fwd) >= 10:
            ev["max_drop_10"] = (min(b["low"] for b in fwd[:10]) / cur["close"] - 1) * 100
        rec = None
        for s, b in enumerate(fwd[:60], start=1):
            if b["close"] >= prev["close"]:
                rec = s
                break
        ev["recovery_sessions"] = rec
        # ---- đặc trưng tại ngày gap (characterize.py) ----
        pc, op, cl = prev["close"], cur["open"], cur["close"]
        ev["day_change_pct"] = (cl / pc - 1) * 100
        ev["gap_filled_pct"] = (cl - op) / abs(op - pc) * 100 if op != pc else 0.0
        rng = cur["high"] - cur["low"]
        ev["close_position"] = (cl - cur["low"]) / rng if rng > 0 else 0.5
        ev["close_vs_open_pct"] = (cl / op - 1) * 100 if op else None
        vols = [bars[j]["volume"] for j in range(max(0, i - 10), i)]
        avg_vol = mean_([v for v in vols if v])
        ev["rel_volume"] = (cur["volume"] / avg_vol) if (avg_vol and cur["volume"]) else None
        ev["ret_5d_pct"] = (pc / bars[i - 6]["close"] - 1) * 100 if i >= 6 else None
        ev["ret_20d_pct"] = (pc / bars[i - 21]["close"] - 1) * 100 if i >= 21 else None
        if i >= 30:
            hi60 = max(b["high"] for b in bars[max(0, i - 60):i])
            ev["distance_from_high60_pct"] = (pc / hi60 - 1) * 100 if hi60 else None
        else:
            ev["distance_from_high60_pct"] = None
        if i >= 21:
            rets = [(bars[j]["close"] / bars[j - 1]["close"] - 1) * 100 for j in range(i - 19, i + 1)]
            ev["volatility_20d_pct"] = statistics.stdev(rets)
        else:
            ev["volatility_20d_pct"] = None
        if i >= 50:
            ma50 = mean_([bars[j]["close"] for j in range(i - 50, i)])
            ev["trend_vs_ma50_pct"] = (pc / ma50 - 1) * 100 if ma50 else None
        else:
            ev["trend_vs_ma50_pct"] = None
        evs.append(ev)
    return evs

def agg(events):
    """Y hệt backtest.agg."""
    out = {"n_events_total": len(events), "horizons": {}, "recovery": {}}
    for k in HORIZONS:
        rs = [e[f"ret_t{k}"] for e in events if f"ret_t{k}" in e]
        if rs:
            out["horizons"][str(k)] = {
                "n": len(rs),
                "pct_down_vs_gap_close": pct(sum(1 for r in rs if r < 0), len(rs)),
                "mean_ret_pct": round(statistics.mean(rs), 2),
                "median_ret_pct": round(statistics.median(rs), 2)}
    for m in RECOVERY_MARKS:
        sample = [e for e in events if e["n_forward"] >= m]
        if sample:
            recov = [e for e in sample if e["recovery_sessions"] is not None and e["recovery_sessions"] <= m]
            out["recovery"][f"pct_recovered_within_{m}"] = pct(len(recov), len(sample))
            out["recovery"][f"n_sample_{m}"] = len(sample)
    full60 = [e for e in events if e["n_forward"] >= 60]
    recovered60 = [e for e in full60 if e["recovery_sessions"] is not None]
    if full60:
        out["recovery"]["n_full_60"] = len(full60)
        out["recovery"]["pct_not_recovered_in_60"] = pct(len(full60) - len(recovered60), len(full60))
    if recovered60:
        days = [e["recovery_sessions"] for e in recovered60]
        out["recovery"]["median_sessions_to_recover"] = statistics.median(days)
        out["recovery"]["mean_sessions_to_recover"] = round(statistics.mean(days), 1)
    drops = [e["max_drop_10"] for e in events if "max_drop_10" in e]
    if drops:
        out["max_drop_10"] = {"n": len(drops), "mean_pct": round(statistics.mean(drops), 2),
                              "median_pct": round(statistics.median(drops), 2)}
    gaps = [e["gap_pct"] for e in events]
    if gaps:
        out["mean_gap_pct"] = round(statistics.mean(gaps), 2)
        out["median_gap_pct"] = round(statistics.median(gaps), 2)
    return out

# ---------- PHẦN 3: strategy ----------

FEE_PER_SIDE = 0.0015
INIT_EQUITY = 100000.0

def strat_signal(ev):
    return (-10.0 <= ev["gap_pct"] <= -3.0
            and ev["gap_filled_pct"] >= 30.0
            and ev["close_position"] >= 0.6
            and ev["rel_volume"] is not None and ev["rel_volume"] <= 1.5
            and ev["distance_from_high60_pct"] is not None and ev["distance_from_high60_pct"] <= -10.0)

def simulate_trade(bars, ev):
    """Trả dict lệnh đã hoàn tất (chưa trừ phí vào giá; return tính riêng)."""
    i = ev["idx"]
    entry = bars[i]["close"]
    stop = entry * 0.88
    target = ev["prev_close"]
    exit_price, exit_date, reason, hold = None, None, "timeout", 20
    for s in range(1, 21):
        if i + s >= len(bars):
            hold = s - 1
            exit_price, exit_date = bars[-1]["close"], bars[-1]["date"]
            reason = "timeout"
            break
        b = bars[i + s]
        if b["low"] <= stop:
            exit_price, exit_date, reason, hold = min(b["open"], stop), b["date"], "stop", s
            break
        if b["close"] >= target:
            exit_price, exit_date, reason, hold = b["close"], b["date"], "recovered", s
            break
    else:
        exit_price, exit_date = bars[i + 20]["close"], bars[i + 20]["date"]
    gross = (exit_price / entry - 1) * 100
    net = gross - 2 * FEE_PER_SIDE * 100
    return {"symbol": ev["symbol"], "entry_date": ev["date"], "exit_date": exit_date,
            "entry": round(entry, 4), "exit": round(exit_price, 4),
            "exit_reason": reason, "hold_sessions": hold,
            "gap_pct": ev["gap_pct"], "gap_filled_pct": round(ev["gap_filled_pct"], 1),
            "gross_ret_pct": round(gross, 2), "net_ret_pct": round(net, 2)}

def run_strategy(events, bars_by_sym, calendar):
    signals = defaultdict(list)
    for ev in events:
        if strat_signal(ev):
            signals[ev["date"]].append(ev)
    # precompute trade outcomes
    outcomes = {}
    for evs in signals.values():
        for ev in evs:
            outcomes[id(ev)] = simulate_trade(bars_by_sym[ev["symbol"]], ev)
    cash = INIT_EQUITY
    positions = []  # {symbol, shares, entry_date, exit_date, exit_price, trade}
    last_close = {}  # sym -> last known close (MTM)
    equity_curve = []  # (date, equity)
    trades_done = []
    cal_set = [d for d in calendar if "2018-01-02" <= d <= "2023-02-28"]
    for day in cal_set:
        # exits tại close hôm nay (exit_date == day)
        still = []
        for p in positions:
            if p["exit_date"] == day:
                cash += p["shares"] * p["exit_price"]
                t = dict(p["trade"]); t["invested"] = round(p["invested"], 2)
                t["pnl"] = round(p["shares"] * p["exit_price"] - p["invested"]
                                 - 2 * FEE_PER_SIDE * p["invested"], 2)
                trades_done.append(t)
            else:
                still.append(p)
        positions = still
        # equity hiện tại (MTM bằng close hôm nay / giá gần nhất)
        eq = cash + sum(p["shares"] * last_close.get(p["symbol"], p["trade"]["entry"]) for p in positions)
        # entries: tín hiệu hôm nay
        cands = [ev for ev in signals.get(day, [])
                 if all(p["symbol"] != ev["symbol"] for p in positions)]
        cands.sort(key=lambda e: -e["gap_filled_pct"])
        for ev in cands:
            if len(positions) >= 10:
                break
            eq_now = cash + sum(p["shares"] * last_close.get(p["symbol"], p["trade"]["entry"]) for p in positions)
            invest = min(0.10 * eq_now, cash)
            if invest < 0.01 * eq_now or invest <= 0:
                continue
            oc = outcomes[id(ev)]
            shares = invest / oc["entry"]
            cash -= invest
            positions.append({"symbol": ev["symbol"], "shares": shares, "invested": invest,
                              "exit_date": oc["exit_date"], "exit_price": oc["exit"],
                              "trade": oc})
        # MTM cuối ngày: cập nhật last_close bằng close hôm nay rồi ghi equity
        for sym, idxmap in IDX_BY_SYM.items():
            j = idxmap.get(day)
            if j is not None:
                last_close[sym] = BARS_BY_SYM[sym][j]["close"]
        eq_eod = cash + sum(p["shares"] * last_close.get(p["symbol"], p["trade"]["entry"]) for p in positions)
        equity_curve.append((day, eq_eod))
    return trades_done, equity_curve

# biến toàn cục cho MTM (gán trong main)
BARS_BY_SYM, IDX_BY_SYM = {}, {}

# ---------- main ----------

def main():
    skip_dl = "--skip-download" in sys.argv
    universe, uni_src = load_universe()
    symbols = [u["symbol"] for u in universe]
    if not skip_dl:
        data = download_all(symbols + ["SPY"])
    else:
        data = {}
        for s in symbols + ["SPY"]:
            p = os.path.join(CACHE_DIR, f"{s}.json")
            if os.path.exists(p):
                try: data[s] = json.load(open(p))
                except Exception: pass
    spy = data.pop("SPY", [])
    bars_by_sym = {u["symbol"]: data[u["symbol"]] for u in universe if data.get(u["symbol"])}
    global BARS_BY_SYM, IDX_BY_SYM
    BARS_BY_SYM = bars_by_sym
    IDX_BY_SYM = {s: {b["date"]: j for j, b in enumerate(bars)} for s, bars in bars_by_sym.items()}
    names = {u["symbol"]: u["name"] for u in universe}
    caps = {u["symbol"]: u["market_cap"] for u in universe}
    print(f"Mã có data dùng được: {len(bars_by_sym)}; SPY bars: {len(spy)}", file=sys.stderr, flush=True)

    # ===== events + breadth =====
    by_date = defaultdict(list)
    for bars in bars_by_sym.values():
        for j in range(1, len(bars)):
            p, c = bars[j - 1]["close"], bars[j]["close"]
            if p:
                by_date[bars[j]["date"]].append((c / p - 1) * 100)
    breadth = {d: {"pct_down": round(100.0 * sum(1 for r in rs if r < 0) / len(rs), 1),
                   "median_ret": round(statistics.median(rs), 2)}
               for d, rs in by_date.items() if rs}
    events = []
    for sym, bars in bars_by_sym.items():
        events.extend(find_events(sym, names.get(sym, ""), bars))
    for e in events:
        bd = breadth.get(e["date"]) or {}
        e["breadth_pct_down"] = bd.get("pct_down")
        e["market_median_ret_pct"] = bd.get("median_ret")
        e["market_cap_b"] = round((caps.get(e["symbol"]) or 0) / 1e9, 2)
    per_day = defaultdict(int)
    for e in events: per_day[e["date"]] += 1
    for e in events: e["cluster"] = per_day[e["date"]]
    print(f"Tổng sự kiện 2018-2022: {len(events)}", file=sys.stderr, flush=True)

    # ===== PHẦN 1 =====
    p1 = {"ALL": agg(events)}
    for t in ["EXTREME", "STRONG", "WATCH"]:
        p1[t] = agg([e for e in events if e["tier"] == t])
    p1_years = {y: agg([e for e in events if e["date"].startswith(y)])
                for y in ["2018", "2019", "2020", "2021", "2022"]}

    # ===== PHẦN 2 =====
    def outcome_group(rec):
        if rec is None: return "D"
        if rec <= 5: return "A"
        if rec <= 20: return "B"
        return "C"
    sample = [e for e in events if e["n_forward"] >= 60]
    for e in sample:
        e["group"] = outcome_group(e["recovery_sessions"])
    FEATURES = ["gap_pct", "day_change_pct", "gap_filled_pct", "close_position",
                "close_vs_open_pct", "rel_volume", "ret_5d_pct", "ret_20d_pct",
                "distance_from_high60_pct", "volatility_20d_pct", "trend_vs_ma50_pct",
                "breadth_pct_down", "market_median_ret_pct", "cluster",
                "market_cap_b", "prev_close"]
    groups = {g: [e for e in sample if e["group"] == g] for g in "ABCD"}
    medians2 = {}
    for key in FEATURES:
        medians2[key] = {g: (round(med_([e[key] for e in groups[g] if e.get(key) is not None]), 3)
                             if med_([e[key] for e in groups[g] if e.get(key) is not None]) is not None else None)
                         for g in "ABCD"}
    # tham chiếu 2025-2026 từ gap_characteristics.json
    ref = {}
    ref_path = os.path.join(OUT_DIR, "gap_characteristics.json")
    if os.path.exists(ref_path):
        rj = json.load(open(ref_path))
        for key, row in (rj.get("group_medians") or {}).items():
            ref[key] = {g: (row.get(g) or {}).get("median") for g in "ABCD"}
    compare = []
    for key in FEATURES:
        if key in ref and None not in (ref[key]["A"], ref[key]["D"],
                                       medians2[key]["A"], medians2[key]["D"]):
            d_old = ref[key]["A"] - ref[key]["D"]
            d_new = medians2[key]["A"] - medians2[key]["D"]
            same = (d_old == 0) or (d_new == 0) or ((d_old > 0) == (d_new > 0))
            compare.append({"feature": key, "A_minus_D_2025_26": round(d_old, 3),
                            "A_minus_D_2018_22": round(d_new, 3),
                            "verdict": "GIỮ HƯỚNG" if same else "ĐẢO/GÃY"})
    p2 = {"group_counts": {g: len(groups[g]) for g in "ABCD"},
          "medians": medians2, "ref_2025_26_medians": ref, "direction_compare": compare}

    # ===== PHẦN 3 =====
    calendar = [b["date"] for b in spy] if spy else sorted({b["date"] for bars in bars_by_sym.values() for b in bars})
    trades, curve = run_strategy(events, bars_by_sym, calendar)
    def eq_at(datestr):
        v = INIT_EQUITY
        for d, e in curve:
            if d <= datestr: v = e
            else: break
        return v
    eq_end22 = eq_at("2022-12-30")
    eq_final = curve[-1][1] if curve else INIT_EQUITY
    # max drawdown trên đoạn tới 2022-12-30
    peak, maxdd = INIT_EQUITY, 0.0
    for d, e in curve:
        if d > "2022-12-30": break
        peak = max(peak, e); maxdd = min(maxdd, e / peak - 1)
    years = (datetime(2022, 12, 30) - datetime(2018, 1, 2)).days / 365.25
    strat_total = eq_end22 / INIT_EQUITY - 1
    strat_cagr = (eq_end22 / INIT_EQUITY) ** (1 / years) - 1
    spy_in = next((b["close"] for b in spy if b["date"] >= "2018-01-02"), None)
    spy_out = None
    for b in spy:
        if b["date"] <= "2022-12-30": spy_out = b["close"]
    spy_total = (spy_out / spy_in - 1) if spy_in and spy_out else None
    spy_cagr = ((spy_out / spy_in) ** (1 / years) - 1) if spy_in and spy_out else None
    # SPY max DD cùng kỳ (tham chiếu)
    spy_peak, spy_dd = 0.0, 0.0
    for b in spy:
        if "2018-01-02" <= b["date"] <= "2022-12-30":
            spy_peak = max(spy_peak, b["close"]); spy_dd = min(spy_dd, b["close"] / spy_peak - 1)
    nets = [t["net_ret_pct"] for t in trades]
    strat_by_year = {}
    for y in ["2018", "2019", "2020", "2021", "2022"]:
        ty = [t for t in trades if t["entry_date"].startswith(y)]
        eq_y0 = eq_at(f"{int(y)-1}-12-31") if y != "2018" else INIT_EQUITY
        eq_y1 = eq_at(f"{y}-12-31")
        strat_by_year[y] = {"n_trades": len(ty),
                            "mean_net_ret_pct": round(statistics.mean([t['net_ret_pct'] for t in ty]), 2) if ty else None,
                            "median_net_ret_pct": round(statistics.median([t['net_ret_pct'] for t in ty]), 2) if ty else None,
                            "equity_start": round(eq_y0, 2), "equity_end": round(eq_y1, 2),
                            "equity_ret_pct": round((eq_y1 / eq_y0 - 1) * 100, 2) if eq_y0 else None}
    p3 = {"n_trades": len(trades),
          "win_rate_pct": pct(sum(1 for t in trades if t["net_ret_pct"] > 0), len(trades)),
          "mean_net_ret_pct": round(statistics.mean(nets), 2) if nets else None,
          "median_net_ret_pct": round(statistics.median(nets), 2) if nets else None,
          "mean_gross_ret_pct": round(statistics.mean([t['gross_ret_pct'] for t in trades]), 2) if trades else None,
          "exit_reasons": {r: sum(1 for t in trades if t["exit_reason"] == r)
                           for r in ("recovered", "timeout", "stop")},
          "equity_end_2022_mtm": round(eq_end22, 2),
          "equity_after_all_exits": round(eq_final, 2),
          "total_ret_pct_to_2022": round(strat_total * 100, 2),
          "cagr_pct": round(strat_cagr * 100, 2),
          "max_drawdown_pct": round(maxdd * 100, 2),
          "spy": {"buy_hold_total_ret_pct": round(spy_total * 100, 2) if spy_total is not None else None,
                  "cagr_pct": round(spy_cagr * 100, 2) if spy_cagr is not None else None,
                  "max_drawdown_pct": round(spy_dd * 100, 2),
                  "close_2018_01_02": spy_in, "close_2022_12_30": spy_out},
          "by_year": strat_by_year, "trades": trades}

    meta = {"period_events": "2018-01-01..2022-12-31",
            "data_download": "2017-06-01..2023-08-01 (Yahoo chart, split-adjusted)",
            "universe_source": uni_src, "n_universe": len(universe),
            "n_tickers_with_data": len(bars_by_sym), "n_events": len(events),
            "n_sample_60fwd": len(sample)}
    result = {"meta": meta, "part1_by_tier": p1, "part1_by_year": p1_years,
              "part2_characteristics": p2, "part3_strategy": p3,
              "equity_curve_tail": curve[-5:]}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "backtest_2018_2022.json"), "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    md = render_md(meta, p1, p1_years, p2, p3)
    with open(os.path.join(OUT_DIR, "backtest_2018_2022.md"), "w") as f:
        f.write(md)
    print(md)

# ---------- render ----------

def fmt(x, suffix="%"):
    return "—" if x is None else f"{x}{suffix}"

def tier_table(g, title):
    L = [f"### {title} — {g['n_events_total']} sự kiện (gap TB {fmt(g.get('mean_gap_pct'))}, median {fmt(g.get('median_gap_pct'))})", "",
         "| Mốc | n | % xuống tiếp (close < close ngày gap) | Return TB | Return median |", "|---|---|---|---|---|"]
    for k in HORIZONS:
        h = g["horizons"].get(str(k))
        if h:
            L.append(f"| T+{k} | {h['n']} | {fmt(h['pct_down_vs_gap_close'])} | {fmt(h['mean_ret_pct'])} | {fmt(h['median_ret_pct'])} |")
    r = g["recovery"]
    L += ["",
          f"- Hồi trong 5 phiên: {fmt(r.get('pct_recovered_within_5'))} · 10 phiên: {fmt(r.get('pct_recovered_within_10'))} · "
          f"20 phiên: {fmt(r.get('pct_recovered_within_20'))} · 60 phiên: {fmt(r.get('pct_recovered_within_60'))}",
          f"- Không hồi trong 60 phiên: {fmt(r.get('pct_not_recovered_in_60'))} (mẫu đủ 60 phiên: {r.get('n_full_60', '—')})"]
    if "median_sessions_to_recover" in r:
        L.append(f"- Thời gian hồi (nhóm đã hồi ≤60): median {r['median_sessions_to_recover']} phiên, TB {r['mean_sessions_to_recover']} phiên")
    d = g.get("max_drop_10")
    if d:
        L.append(f"- Rơi thêm sâu nhất 10 phiên sau gap: TB {fmt(d['mean_pct'])}, median {fmt(d['median_pct'])} (n={d['n']})")
    L.append("")
    return L

FEAT_LABELS = {"gap_pct": "Gap %", "day_change_pct": "% thay đổi cả ngày gap",
               "gap_filled_pct": "% lấp gap trong phiên", "close_position": "Vị trí đóng cửa (0=đáy,1=đỉnh)",
               "close_vs_open_pct": "Close vs open ngày gap %", "rel_volume": "Volume/TB10 (x)",
               "ret_5d_pct": "Return 5 phiên trước %", "ret_20d_pct": "Return 20 phiên trước %",
               "distance_from_high60_pct": "Cách đỉnh 60 phiên %", "volatility_20d_pct": "Biến động 20 phiên trước %",
               "trend_vs_ma50_pct": "Prev close vs MA50 %", "breadth_pct_down": "Breadth: % mã giảm ngày gap",
               "market_median_ret_pct": "Median return TT ngày gap %", "cluster": "Số mã cùng gap ngày đó",
               "market_cap_b": "Market cap ($B)", "prev_close": "Giá trước gap ($)"}

def render_md(meta, p1, p1_years, p2, p3):
    L = ["# Backtest gap-down 2018–2022 (out-of-sample so với 2025–2026)", "",
         f"- Sự kiện: {meta['period_events']}; universe {meta['n_universe']} mã ({meta['universe_source']}), "
         f"{meta['n_tickers_with_data']} mã có data Yahoo; tổng **{meta['n_events']} sự kiện** gap-down.",
         "- Nguồn: Yahoo chart API, giá split-adjusted (chưa trừ cổ tức), tải 2017-06-01→2023-08-01.",
         "- ⚠️ CAVEAT: survivorship bias ở giai đoạn này NẶNG hơn hẳn 2025–2026 — universe là top 600 "
         "cap HIỆN TẠI (2026): các mã từng lớn năm 2018 nhưng đã rớt đài/delist (vd nhiều mã năng lượng, "
         "bán lẻ, ngân hàng khu vực phá sản 2023) KHÔNG có trong mẫu; ngược lại mã IPO sau 2018 chỉ có "
         "data từ ngày lên sàn. Số liệu vì thế lạc quan hơn thực tế một người trade năm 2018 nhìn thấy.",
         "- Sự kiện không độc lập: nhiều mã gap cùng phiên bán tháo; một mã gap nhiều lần.", "",
         "## PHẦN 1 — Recovery stats theo tầng", ""]
    for t in ["ALL", "EXTREME", "STRONG", "WATCH"]:
        L += tier_table(p1[t], t)
    L += ["## PHẦN 1b — Recovery stats theo năm (mọi tầng)", "",
          "| Năm | n | % xuống tiếp T+5 | % xuống tiếp T+10 | % hồi ≤20 phiên | % hồi ≤60 phiên | Median phiên hồi | % không hồi ≤60 | Rơi thêm sâu nhất 10 phiên (median) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for y in ["2018", "2019", "2020", "2021", "2022"]:
        g = p1_years[y]; r = g["recovery"]; d = g.get("max_drop_10") or {}
        L.append(f"| {y} | {g['n_events_total']} | {fmt(g['horizons'].get('5', {}).get('pct_down_vs_gap_close'))} | "
                 f"{fmt(g['horizons'].get('10', {}).get('pct_down_vs_gap_close'))} | {fmt(r.get('pct_recovered_within_20'))} | "
                 f"{fmt(r.get('pct_recovered_within_60'))} | {r.get('median_sessions_to_recover', '—')} | "
                 f"{fmt(r.get('pct_not_recovered_in_60'))} | {fmt(d.get('median_pct'))} |")
    gc = p2["group_counts"]
    L += ["", "## PHẦN 2 — Characteristics theo nhóm kết cục (mẫu đủ 60 phiên forward)", "",
          f"- Cỡ mẫu: A = {gc['A']} · B = {gc['B']} · C = {gc['C']} · D = {gc['D']} (tổng {p2 and sum(gc.values())}).",
          "- A hồi ≤5 phiên · B 6–20 · C 21–60 · D không hồi trong 60 phiên. Median từng đặc trưng:", "",
          "| Đặc trưng | A | B | C | D | A (2025–26) | D (2025–26) | Hướng A−D: 2018–22 vs 2025–26 |",
          "|---|---|---|---|---|---|---|---|"]
    cmp_map = {c["feature"]: c for c in p2["direction_compare"]}
    for key in FEAT_LABELS:
        m = p2["medians"][key]; ref = p2["ref_2025_26_medians"].get(key) or {}
        c = cmp_map.get(key)
        L.append(f"| {FEAT_LABELS[key]} | {fmt(m['A'], '')} | {fmt(m['B'], '')} | {fmt(m['C'], '')} | {fmt(m['D'], '')} | "
                 f"{fmt(ref.get('A'), '')} | {fmt(ref.get('D'), '')} | {c['verdict'] if c else '—'} "
                 f"({c['A_minus_D_2018_22']} vs {c['A_minus_D_2025_26']}) |" if c else
                 f"| {FEAT_LABELS[key]} | {fmt(m['A'], '')} | {fmt(m['B'], '')} | {fmt(m['C'], '')} | {fmt(m['D'], '')} | "
                 f"{fmt(ref.get('A'), '')} | {fmt(ref.get('D'), '')} | — |")
    L += ["", "## PHẦN 3 — Strategy V1 (luật đóng băng, out-of-sample)", "",
          "- Vào: close ngày gap khi gap ∈ [−10%,−3%], lấp gap ≥30%, close_position ≥0.6, rel_volume ≤1.5, cách đỉnh 60 phiên ≤ −10%.",
          "- Ra: hồi về prev_close (bán close) · hết 20 phiên (bán close T+20) · stop low ≤ entry×0.88 (ra tại min(open, stop)); cùng phiên chạm cả hai thì ưu tiên stop.",
          "- Phí 0.15%/chiều. Vốn 100.000, mỗi lệnh 10% equity, tối đa 10 vị thế, 1 vị thế/mã, ưu tiên gap_filled_pct cao nhất.", "",
          f"- **Tổng số lệnh: {p3['n_trades']}** — ra vì hồi phục: {p3['exit_reasons']['recovered']} · "
          f"hết hạn 20 phiên: {p3['exit_reasons']['timeout']} · dính stop: {p3['exit_reasons']['stop']}",
          f"- Win rate (ròng > 0): {fmt(p3['win_rate_pct'])}",
          f"- Return ròng mỗi lệnh: TB {fmt(p3['mean_net_ret_pct'])}, median {fmt(p3['median_net_ret_pct'])} "
          f"(gộp trước phí: TB {fmt(p3['mean_gross_ret_pct'])})",
          f"- Equity 2022-12-30 (MTM): ${p3['equity_end_2022_mtm']:,.0f} → **total return {fmt(p3['total_ret_pct_to_2022'])}, "
          f"CAGR {fmt(p3['cagr_pct'])}/năm, max drawdown {fmt(p3['max_drawdown_pct'])}**",
          f"- Sau khi mọi lệnh đóng hết (sang 1/2023): ${p3['equity_after_all_exits']:,.0f}",
          f"- Benchmark SPY mua-giữ cùng kỳ: total {fmt(p3['spy']['buy_hold_total_ret_pct'])}, "
          f"CAGR {fmt(p3['spy']['cagr_pct'])}/năm, max DD {fmt(p3['spy']['max_drawdown_pct'])}", "",
          "| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu năm | Equity cuối năm | Return equity năm |",
          "|---|---|---|---|---|---|---|"]
    for y in ["2018", "2019", "2020", "2021", "2022"]:
        s = p3["by_year"][y]
        L.append(f"| {y} | {s['n_trades']} | {fmt(s['mean_net_ret_pct'])} | {fmt(s['median_net_ret_pct'])} | "
                 f"${s['equity_start']:,.0f} | ${s['equity_end']:,.0f} | {fmt(s['equity_ret_pct'])} |")
    L += ["", "Lưu ý đọc số strategy: (1) survivorship bias như trên — equity thật năm 2018–2022 sẽ thấp hơn; "
          "(2) entry tại close ngày gap giả định quyết định kịp cuối phiên với gap_filled/rel_volume của cả phiên "
          "(chỉ biết chắc ở sát giờ đóng cửa); (3) stop giả định khớp tại min(open, stop) — gap-down xuyên stop "
          "thì khớp tại open, đã phản ánh; (4) không tính thuế, không tính trượt giá ngoài phí 0.15%/chiều."]
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    main()
