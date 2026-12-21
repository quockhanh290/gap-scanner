#!/usr/bin/env python3
"""
Strategy V2 cho hệ gap-down — chỉ sửa EXIT + REGIME + SIZING, ENTRY đóng băng
(nguyên luật V1) để cô lập hiệu quả từng thay đổi.

ENTRY (đóng băng, cả 2 giai đoạn): sự kiện gap <= -3%, close ngày gap >= $10,
và ĐỦ: gap in [-10%,-3%]; gap_filled_pct >= 30; close_position >= 0.6;
rel_volume <= 1.5; distance_from_high60 <= -10%. Mua tại close ngày gap.
Phí 0.15%/chiều (trừ vào return thống kê mỗi lệnh; equity curve giữ quy ước
gross như V1 để đối chiếu được mốc V1).

EXIT:
  X0 = V1 gốc: thoát phiên đầu close >= prev_close; T+20 bán close; stop -12%
       (low <= entry*0.88 -> thoát tại min(open, entry*0.88); stop ưu tiên hơn
       recovery trong cùng phiên — y hệt V1).
  X1 = thả chạy: bỏ mức hồi; chỉ T+20 hoặc stop -12%.
  X2 = chốt nửa + thả nửa: phiên đầu close >= prev_close bán 50% tại close đó;
       50% còn lại T+20 hoặc stop -12% (stop trước đích -> thoát toàn bộ).
  X3 = thả chạy + stop rộng -20% (entry*0.80).

REGIME:
  G0 = không lọc.
  G1 = không mở lệnh MỚI vào ngày SPY close < MA200(SPY) VÀ SPY ret20 < -8%.

SIZING: vốn 100.000; mỗi lệnh 10% equity lúc vào; tối đa 10 vị thế; 1 vị thế/mã;
ưu tiên gap_filled_pct cao nhất; cap ngày: tối đa 3 lệnh mới/ngày — ÁP CHO MỌI
COMBO TRỪ X0G0 (X0G0 chạy không cap để tái hiện V1 làm mốc đối chiếu).

GIAI ĐOẠN:
  A 2018-2022: data cache Yahoo (data_cache_2018_2022, 2017-06->2023-08),
     sự kiện 2018-01-01..2022-12-31; SPY regime từ SPY_long (2016-06->).
  B 2025-2026: tải mới Yahoo vào data_cache_2025_2026 (2025-04-01->2026-10-30),
     sự kiện 2025-10-30..2026-10-29; lệnh chỉ lấy sự kiện còn >= 20 phiên
     forward; SPY từ 2024-06 cho MA200.

Chạy: python3 strategy_v2.py [--skip-download]
Xuất: reports/strategy_v2.md + reports/strategy_v2.json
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
CACHE_A = os.path.join(HERE, "data_cache_2018_2022")
CACHE_B = os.path.join(HERE, "data_cache_2025_2026")
OUT_DIR = os.path.join(HERE, "reports")
YH = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
NY = ZoneInfo("America/New_York")
FEE = 0.0015
INIT_EQUITY = 100000.0
MIN_PRICE, MIN_GAP = 10.0, -3.0
VARIANTS = ["X0", "X1", "X2", "X3"]
REGIMES = ["G0", "G1"]

# ---------------- Yahoo download ----------------

def fetch_yahoo(ysym, p1, p2):
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{ysym}"
           f"?period1={p1}&period2={p2}&interval=1d")
    for wait in (0, 5, 15, 30):
        if wait:
            time.sleep(wait)
        try:
            r = requests.get(url, headers=YH, timeout=30)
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
            return bars
        except Exception:
            continue
    return []


def fetch_cached(cache_dir, sym, p1, p2, min_bars=50):
    path = os.path.join(cache_dir, f"{sym}.json")
    if os.path.exists(os.path.join(cache_dir, f"{sym}.missing")):
        return sym, []
    if os.path.exists(path):
        try:
            bars = json.load(open(path))
            if len(bars) >= min_bars:
                return sym, bars
        except Exception:
            pass
    bars = fetch_yahoo(sym.replace(".", "-"), p1, p2)
    if len(bars) >= min_bars:
        with open(path, "w") as f:
            json.dump(bars, f)
        return sym, bars
    return sym, bars


def download_all(cache_dir, symbols, p1, p2):
    os.makedirs(cache_dir, exist_ok=True)
    data, todo = {}, list(symbols)
    for workers in (5, 3):
        if not todo:
            break
        print(f"[{os.path.basename(cache_dir)}] tải {len(todo)} mã, {workers} workers...",
              file=sys.stderr, flush=True)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(lambda s: fetch_cached(cache_dir, s, p1, p2), todo))
        failed = []
        for sym, bars in results:
            if bars:
                data[sym] = bars
            else:
                failed.append(sym)
        print(f"  có data: {len(data)}, fail đợt này: {len(failed)}", file=sys.stderr, flush=True)
        todo = failed
        if failed and workers == 5 and len(failed) <= 0.10 * len(symbols):
            break  # fail ít: không cần đợt 3 workers
    print(f"[{os.path.basename(cache_dir)}] xong: {len(data)}/{len(symbols)} mã",
          file=sys.stderr, flush=True)
    return data

# ---------------- events / features (y hệt backtest_2018_2022.find_events) ----------------

def mean_(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def find_events(sym, bars, ev_from, ev_to):
    evs = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if not prev["close"]:
            continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap > MIN_GAP or cur["close"] < MIN_PRICE:
            continue
        if not (ev_from <= cur["date"] <= ev_to):
            continue
        ev = {"symbol": sym, "date": cur["date"], "idx": i,
              "gap_pct": round(gap, 2), "tier": tier(gap),
              "prev_close": prev["close"], "gap_close": cur["close"],
              "n_forward": len(bars) - 1 - i}
        pc, op, cl = prev["close"], cur["open"], cur["close"]
        ev["day_change_pct"] = (cl / pc - 1) * 100
        ev["gap_filled_pct"] = (cl - op) / abs(op - pc) * 100 if op != pc else 0.0
        rng = cur["high"] - cur["low"]
        ev["close_position"] = (cl - cur["low"]) / rng if rng > 0 else 0.5
        vols = [bars[j]["volume"] for j in range(max(0, i - 10), i)]
        avg_vol = mean_([v for v in vols if v])
        ev["rel_volume"] = (cur["volume"] / avg_vol) if (avg_vol and cur["volume"]) else None
        if i >= 30:
            hi60 = max(b["high"] for b in bars[max(0, i - 60):i])
            ev["distance_from_high60_pct"] = (pc / hi60 - 1) * 100 if hi60 else None
        else:
            ev["distance_from_high60_pct"] = None
        evs.append(ev)
    return evs


def strat_signal(ev):
    return (-10.0 <= ev["gap_pct"] <= -3.0
            and ev["gap_filled_pct"] >= 30.0
            and ev["close_position"] >= 0.6
            and ev["rel_volume"] is not None and ev["rel_volume"] <= 1.5
            and ev["distance_from_high60_pct"] is not None
            and ev["distance_from_high60_pct"] <= -10.0)

# ---------------- exit outcomes ----------------

def sim_outcome(bars, ev, variant):
    """Trả outcome: entry, lots=[(date, price, weight, reason)], gross/net %, hold."""
    i = ev["idx"]
    entry = bars[i]["close"]
    target = ev["prev_close"]
    stop = entry * (0.80 if variant == "X3" else 0.88)
    raw = []  # (s, date, price, weight, reason)
    if variant == "X0":
        exit_price, exit_date, reason, hold = None, None, "timeout", 20
        for s in range(1, 21):
            if i + s >= len(bars):
                hold = s - 1
                exit_price, exit_date = bars[-1]["close"], bars[-1]["date"]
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
        raw = [(hold, exit_date, exit_price, 1.0, reason)]
    elif variant in ("X1", "X3"):
        for s in range(1, 21):
            if i + s >= len(bars):
                raw = [(s - 1, bars[-1]["date"], bars[-1]["close"], 1.0, "timeout")]
                break
            b = bars[i + s]
            if b["low"] <= stop:
                raw = [(s, b["date"], min(b["open"], stop), 1.0, "stop")]
                break
            if s == 20:
                raw = [(20, b["date"], b["close"], 1.0, "timeout")]
                break
    elif variant == "X2":
        a_open, done = True, False
        for s in range(1, 21):
            if i + s >= len(bars):
                raw.append((s - 1, bars[-1]["date"], bars[-1]["close"],
                            1.0 if a_open else 0.5, "timeout"))
                done = True
                break
            b = bars[i + s]
            if b["low"] <= stop:
                raw.append((s, b["date"], min(b["open"], stop),
                            1.0 if a_open else 0.5, "stop"))
                done = True
                break
            if a_open and b["close"] >= target:
                raw.append((s, b["date"], b["close"], 0.5, "recovered_half"))
                a_open = False
            if s == 20:
                raw.append((20, b["date"], b["close"], 1.0 if a_open else 0.5, "timeout"))
                done = True
                break
        assert done
    gross = sum(w * (p / entry - 1) * 100 for (_, _, p, w, _) in raw)
    net = gross - 2 * FEE * 100
    reasons = [r for (_, _, _, _, r) in raw]
    if "stop" in reasons:
        main_reason = "stop"
    elif "recovered" in reasons:
        main_reason = "recovered"
    elif "recovered_half" in reasons:
        main_reason = "recovered_half+timeout"
    else:
        main_reason = "timeout"
    return {"entry_price": entry,
            "lots": [{"date": d, "price": p, "weight": w, "reason": r}
                     for (_, d, p, w, r) in raw],
            "exit_date": raw[-1][1], "hold_sessions": raw[-1][0],
            "exit_reason": main_reason,
            "gross_ret_pct": round(gross, 2), "net_ret_pct": round(net, 2)}

# ---------------- regime ----------------

def blocked_dates(spy_bars):
    """Ngày bị G1 chặn: SPY close < MA200 và ret20 < -8% (tính tới chính ngày đó)."""
    out = set()
    closes = [b["close"] for b in spy_bars]
    for j in range(200, len(spy_bars)):
        ma200 = statistics.mean(closes[j - 199:j + 1])
        ret20 = closes[j] / closes[j - 20] - 1
        if closes[j] < ma200 and ret20 < -0.08:
            out.add(spy_bars[j]["date"])
    return out

# ---------------- portfolio ----------------

def run_portfolio(signals, bars_by_sym, calendar, blocked, daily_cap):
    """signals: list sự kiện đạt chuẩn (mỗi sự kiện có _outcome theo biến thể).
    Quy ước vốn/MTM y hệt V1: equity curve gross (phí chỉ ở return thống kê)."""
    by_date = defaultdict(list)
    for ev in signals:
        by_date[ev["date"]].append(ev)
    idx_by_sym = {s: {b["date"]: j for j, b in enumerate(bars)}
                  for s, bars in bars_by_sym.items()}
    cash = INIT_EQUITY
    positions, last_close, curve, trades_done = [], {}, [], []

    def pos_value(p):
        rem = sum(l["weight"] for l in p["lots"] if not l["done"])
        return p["shares"] * rem * last_close.get(p["symbol"], p["entry_price"])

    def equity_now():
        return cash + sum(pos_value(p) for p in positions)

    for day in calendar:
        for p in positions:
            for lot in p["lots"]:
                if not lot["done"] and lot["date"] == day:
                    cash += p["shares"] * lot["weight"] * lot["price"]
                    lot["done"] = True
        still = []
        for p in positions:
            if all(l["done"] for l in p["lots"]):
                trades_done.append(p["record"])
            else:
                still.append(p)
        positions = still
        if day not in blocked:
            cands = [ev for ev in by_date.get(day, [])
                     if all(p["symbol"] != ev["symbol"] for p in positions)]
            cands.sort(key=lambda e: -e["gap_filled_pct"])
            opened = 0
            for ev in cands:
                if len(positions) >= 10:
                    break
                if daily_cap is not None and opened >= daily_cap:
                    break
                eq = equity_now()
                invest = min(0.10 * eq, cash)
                if invest < 0.01 * eq or invest <= 0:
                    continue
                oc = ev["_outcome"]
                shares = invest / oc["entry_price"]
                cash -= invest
                wavg_exit = sum(l["weight"] * l["price"] for l in oc["lots"])
                record = {"symbol": ev["symbol"], "entry_date": ev["date"],
                          "exit_date": oc["exit_date"], "entry": round(oc["entry_price"], 4),
                          "exit_weighted": round(wavg_exit, 4),
                          "exit_reason": oc["exit_reason"], "hold_sessions": oc["hold_sessions"],
                          "gap_pct": ev["gap_pct"],
                          "gap_filled_pct": round(ev["gap_filled_pct"], 1),
                          "gross_ret_pct": oc["gross_ret_pct"], "net_ret_pct": oc["net_ret_pct"],
                          "lots": oc["lots"],
                          "invested": round(invest, 2),
                          "pnl": round(shares * wavg_exit - invest - 2 * FEE * invest, 2)}
                positions.append({"symbol": ev["symbol"], "shares": shares,
                                  "entry_price": oc["entry_price"],
                                  "lots": [dict(l, done=False) for l in oc["lots"]],
                                  "record": record})
                opened += 1
        for sym, mp in idx_by_sym.items():
            j = mp.get(day)
            if j is not None:
                last_close[sym] = bars_by_sym[sym][j]["close"]
        curve.append((day, equity_now()))
    open_left = len(positions)
    return trades_done, curve, open_left

# ---------------- metrics ----------------

def pct(num, den):
    return round(100.0 * num / den, 1) if den else None


def eq_at(curve, datestr):
    v = INIT_EQUITY
    for d, e in curve:
        if d <= datestr:
            v = e
        else:
            break
    return v


def combo_metrics(trades, curve, eval_start, eval_end, years_list):
    eq_end = eq_at(curve, eval_end)
    peak, maxdd = INIT_EQUITY, 0.0
    for d, e in curve:
        if d > eval_end:
            break
        peak = max(peak, e)
        maxdd = min(maxdd, e / peak - 1)
    days = (datetime.fromisoformat(eval_end) - datetime.fromisoformat(eval_start)).days
    yrs = max(days / 365.25, 1e-9)
    nets = [t["net_ret_pct"] for t in trades]
    by_year = {}
    for y in years_list:
        ty = [t for t in trades if t["entry_date"].startswith(str(y))]
        prev_end = f"{y - 1}-12-31"
        eq_y0 = INIT_EQUITY if str(y) == years_list[0] and eval_start.startswith(str(y)) else eq_at(curve, prev_end)
        if str(y) == years_list[0]:
            eq_y0 = INIT_EQUITY
        eq_y1 = eq_at(curve, f"{y}-12-31") if f"{y}-12-31" <= eval_end else eq_end
        by_year[str(y)] = {
            "n_trades": len(ty),
            "mean_net_ret_pct": round(statistics.mean([t["net_ret_pct"] for t in ty]), 2) if ty else None,
            "median_net_ret_pct": round(statistics.median([t["net_ret_pct"] for t in ty]), 2) if ty else None,
            "equity_start": round(eq_y0, 2), "equity_end": round(eq_y1, 2),
            "equity_ret_pct": round((eq_y1 / eq_y0 - 1) * 100, 2) if eq_y0 else None}
    return {"n_trades": len(trades),
            "win_rate_pct": pct(sum(1 for t in trades if t["net_ret_pct"] > 0), len(trades)),
            "mean_net_ret_pct": round(statistics.mean(nets), 2) if nets else None,
            "median_net_ret_pct": round(statistics.median(nets), 2) if nets else None,
            "mean_gross_ret_pct": round(statistics.mean([t["gross_ret_pct"] for t in trades]), 2) if trades else None,
            "exit_reasons": {r: sum(1 for t in trades if t["exit_reason"] == r)
                             for r in ("recovered", "recovered_half+timeout", "timeout", "stop")},
            "equity_end": round(eq_end, 2),
            "total_ret_pct": round((eq_end / INIT_EQUITY - 1) * 100, 2),
            "cagr_pct": round(((eq_end / INIT_EQUITY) ** (1 / yrs) - 1) * 100, 2),
            "max_dd_pct": round(maxdd * 100, 2),
            "by_year": by_year}


def spy_benchmark(spy_bars, start, end):
    seg = [b for b in spy_bars if start <= b["date"] <= end]
    if len(seg) < 2:
        return {}
    total = seg[-1]["close"] / seg[0]["close"] - 1
    days = (datetime.fromisoformat(seg[-1]["date"]) - datetime.fromisoformat(seg[0]["date"])).days
    yrs = max(days / 365.25, 1e-9)
    peak, dd = seg[0]["close"], 0.0
    for b in seg:
        peak = max(peak, b["close"])
        dd = min(dd, b["close"] / peak - 1)
    return {"start_date": seg[0]["date"], "end_date": seg[-1]["date"],
            "total_ret_pct": round(total * 100, 2),
            "cagr_pct": round(((1 + total) ** (1 / yrs) - 1) * 100, 2),
            "max_dd_pct": round(dd * 100, 2)}

# ---------------- phase builders ----------------

def load_phase_A(skip_dl):
    data = {}
    for fn in os.listdir(CACHE_A):
        if fn.endswith(".json") and fn not in ("SPY.json", "SPY_long.json"):
            sym = fn[:-5]
            try:
                bars = json.load(open(os.path.join(CACHE_A, fn)))
                if len(bars) >= 50:
                    data[sym] = bars
            except Exception:
                pass
    spy_cal = json.load(open(os.path.join(CACHE_A, "SPY.json")))
    spy_long = json.load(open(os.path.join(CACHE_A, "SPY_long.json")))
    events = []
    for sym, bars in data.items():
        events.extend(find_events(sym, bars, "2018-01-01", "2022-12-31"))
    calendar = [b["date"] for b in spy_cal if "2018-01-02" <= b["date"] <= "2023-02-28"]
    return {"bars": data, "events": events, "calendar": calendar,
            "blocked": blocked_dates(spy_long),
            "eval_start": "2018-01-02", "eval_end": "2022-12-30",
            "years": [2018, 2019, 2020, 2021, 2022],
            "spy_bench_bars": spy_cal, "bench_range": ("2018-01-02", "2022-12-30"),
            "min_fwd": 0}


def load_universe_symbols():
    for attempt in range(3):
        u = get_universe(600, 2e9)
        if len(u) >= 100:
            print(f"Universe (screener): {len(u)} mã", file=sys.stderr, flush=True)
            return [x["symbol"] for x in u]
        print(f"get_universe trả {len(u)} — chờ 60s (lần {attempt+1})", file=sys.stderr, flush=True)
        if attempt < 2:
            time.sleep(60)
    syms = sorted(fn[:-5] for fn in os.listdir(CACHE_A)
                  if fn.endswith(".json") and fn not in ("SPY.json", "SPY_long.json"))
    print(f"Universe FALLBACK từ cache 2018-2022: {len(syms)} mã", file=sys.stderr, flush=True)
    return syms


def load_phase_B(skip_dl):
    p1 = int(datetime(2025, 4, 1, tzinfo=timezone.utc).timestamp())
    p2 = int(datetime(2026, 10, 31, tzinfo=timezone.utc).timestamp())
    symbols = load_universe_symbols()
    if skip_dl:
        data = {}
        for s in symbols:
            path = os.path.join(CACHE_B, f"{s}.json")
            if os.path.exists(path):
                try:
                    data[s] = json.load(open(path))
                except Exception:
                    pass
    else:
        data = download_all(CACHE_B, symbols, p1, p2)
    spy = json.load(open(os.path.join(CACHE_B, "SPY.json")))
    events = []
    for sym, bars in data.items():
        events.extend(find_events(sym, bars, "2025-10-30", "2026-10-29"))
    calendar = [b["date"] for b in spy if "2025-10-30" <= b["date"] <= "2026-10-29"]
    return {"bars": data, "events": events, "calendar": calendar,
            "blocked": blocked_dates(spy),
            "eval_start": calendar[0] if calendar else "2025-10-30",
            "eval_end": calendar[-1] if calendar else "2026-10-29",
            "years": [2025, 2026],
            "spy_bench_bars": spy, "bench_range": ("2025-10-30", "2026-10-29"),
            "min_fwd": 20}

# ---------------- main ----------------

def run_phase(phase):
    signals_base = [ev for ev in phase["events"]
                    if strat_signal(ev) and ev["n_forward"] >= phase["min_fwd"]]
    print(f"  tín hiệu đạt chuẩn entry: {len(signals_base)}", file=sys.stderr, flush=True)
    combos, trades_store = {}, {}
    for variant in VARIANTS:
        # outcome theo biến thể — gắn tạm vào bản sao sự kiện
        sigs = []
        for ev in signals_base:
            ev2 = dict(ev)
            ev2["_outcome"] = sim_outcome(phase["bars"][ev["symbol"]], ev, variant)
            sigs.append(ev2)
        for regime in REGIMES:
            blocked = phase["blocked"] if regime == "G1" else set()
            cap = None if (variant == "X0" and regime == "G0") else 3
            trades, curve, open_left = run_portfolio(
                sigs, phase["bars"], phase["calendar"], blocked, cap)
            key = variant + regime
            m = combo_metrics(trades, curve, phase["eval_start"], phase["eval_end"], phase["years"])
            m["open_positions_left"] = open_left
            combos[key] = m
            trades_store[key] = trades
            print(f"  {key}: n={m['n_trades']} win={m['win_rate_pct']}% exp={m['mean_net_ret_pct']}% "
                  f"CAGR={m['cagr_pct']}% maxDD={m['max_dd_pct']}%", file=sys.stderr, flush=True)
    bench = spy_benchmark(phase["spy_bench_bars"], *phase["bench_range"])
    return combos, trades_store, bench, len(signals_base)


def main():
    skip_dl = "--skip-download" in sys.argv
    print("=== Giai đoạn A: 2018-2022 ===", file=sys.stderr, flush=True)
    phA = load_phase_A(skip_dl)
    print(f"  mã có data: {len(phA['bars'])}; sự kiện gap: {len(phA['events'])}; "
          f"ngày bị G1 chặn: {len(phA['blocked'])}", file=sys.stderr, flush=True)
    combosA, tradesA, benchA, nSigA = run_phase(phA)

    print("=== Giai đoạn B: 2025-2026 ===", file=sys.stderr, flush=True)
    phB = load_phase_B(skip_dl)
    print(f"  mã có data: {len(phB['bars'])}; sự kiện gap: {len(phB['events'])}; "
          f"ngày bị G1 chặn: {len(phB['blocked'])}", file=sys.stderr, flush=True)
    combosB, tradesB, benchB, nSigB = run_phase(phB)

    # ---- tiêu chí "sống" (vận hành hoá, khai trước trong brief) ----
    baseA = combosA["X0G0"]
    spy_cagr_A = benchA.get("cagr_pct")
    criteria, alive = {}, []
    for key in [v + r for v in VARIANTS for r in REGIMES]:
        if key == "X0G0":
            continue
        cA, cB = combosA[key], combosB[key]
        checks = {
            "expectancy_gt0_both_phases": (cA["mean_net_ret_pct"] or -9) > 0 and (cB["mean_net_ret_pct"] or -9) > 0,
            "maxdd_A_clearly_below_X0G0": cA["max_dd_pct"] >= baseA["max_dd_pct"] + 3.0,
            "cagr_A_not_far_behind_spy": (spy_cagr_A is not None
                                          and cA["cagr_pct"] >= spy_cagr_A - 4.0),
        }
        criteria[key] = checks
        if all(checks.values()):
            alive.append(key)
    chosen = None
    if alive:
        chosen = max(alive, key=lambda k: (min(combosA[k]["mean_net_ret_pct"] or -9,
                                               combosB[k]["mean_net_ret_pct"] or -9),
                                           combosA[k]["cagr_pct"]))
    print(f"Combo đạt tiêu chí sống: {alive}; chọn: {chosen}", file=sys.stderr, flush=True)

    result = {"meta": {
                  "entry_frozen": "gap [-10,-3]%, filled>=30%, close_pos>=0.6, relvol<=1.5, dist_high60<=-10%",
                  "fee_per_side": FEE, "init_equity": INIT_EQUITY,
                  "phaseA": {"n_tickers": len(phA["bars"]), "n_events": len(phA["events"]),
                             "n_signals": nSigA, "n_blocked_days": len(phA["blocked"])},
                  "phaseB": {"n_tickers": len(phB["bars"]), "n_events": len(phB["events"]),
                             "n_signals": nSigB, "n_blocked_days": len(phB["blocked"]),
                             "eval_start": phB["eval_start"], "eval_end": phB["eval_end"]},
                  "criteria_definition": {
                      "expectancy_gt0_both_phases": "mean net ret/trade > 0 ở cả 2 giai đoạn",
                      "maxdd_A_clearly_below_X0G0": "độ sâu maxDD 2018-2022 nhỏ hơn X0G0 ít nhất 3 điểm % (max_dd_pct >= max_dd_X0G0 + 3)",
                      "cagr_A_not_far_behind_spy": "CAGR 2018-2022 >= CAGR SPY - 4 điểm %"},
                  "chosen_rule": "trong các combo đạt cả 3 tiêu chí, chọn combo có min(expectancy 2 giai đoạn) cao nhất"},
              "phaseA_2018_2022": {"combos": combosA, "spy_benchmark": benchA},
              "phaseB_2025_2026": {"combos": combosB, "spy_benchmark": benchB},
              "criteria": criteria, "alive": alive, "chosen": chosen,
              "chosen_trades_phaseA": tradesA.get(chosen) if chosen else None,
              "chosen_trades_phaseB": tradesB.get(chosen) if chosen else None,
              "x0g0_trades_phaseA": tradesA["X0G0"]}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "strategy_v2.json"), "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    md = render_md(result, combosA, combosB, benchA, benchB, phA, phB)
    with open(os.path.join(OUT_DIR, "strategy_v2.md"), "w") as f:
        f.write(md)
    print(md)


def fmt(x, suffix="%"):
    return "—" if x is None else f"{x}{suffix}"


def grid_table(combos, title):
    L = [f"### {title}", "",
         "| Combo | Số lệnh | Win rate | Expectancy ròng/lệnh | Median/lệnh | Equity cuối | CAGR | Max DD |",
         "|---|---|---|---|---|---|---|---|"]
    for v in VARIANTS:
        for r in REGIMES:
            m = combos[v + r]
            L.append(f"| {v}+{r} | {m['n_trades']} | {fmt(m['win_rate_pct'])} | "
                     f"{fmt(m['mean_net_ret_pct'])} | {fmt(m['median_net_ret_pct'])} | "
                     f"${m['equity_end']:,.0f} | {fmt(m['cagr_pct'])} | {fmt(m['max_dd_pct'])} |")
    L.append("")
    return L


def year_table(m, years, title):
    L = [f"#### {title}", "",
         "| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |",
         "|---|---|---|---|---|---|---|"]
    for y in years:
        s = m["by_year"][str(y)]
        L.append(f"| {y} | {s['n_trades']} | {fmt(s['mean_net_ret_pct'])} | "
                 f"{fmt(s['median_net_ret_pct'])} | ${s['equity_start']:,.0f} | "
                 f"${s['equity_end']:,.0f} | {fmt(s['equity_ret_pct'])} |")
    L.append("")
    return L


def render_md(result, combosA, combosB, benchA, benchB, phA, phB):
    meta = result["meta"]
    L = ["# Strategy V2 — sửa EXIT + REGIME + SIZING (ENTRY đóng băng)", "",
         "## Thiết kế (khai trước, grid nhỏ — tránh overfit)", "",
         "- **ENTRY đóng băng** (y hệt V1): gap ∈ [−10%,−3%], lấp gap trong phiên ≥30%, "
         "close_position ≥0.6, rel_volume ≤1.5, cách đỉnh 60 phiên ≤ −10%; mua tại close ngày gap; "
         "phí 0.15%/chiều.",
         "- **EXIT:** X0 = V1 gốc (hồi về prev close / T+20 / stop −12%) · X1 = thả chạy tới T+20 "
         "hoặc stop −12% · X2 = chốt 50% khi hồi về prev close, 50% còn lại thả tới T+20/stop −12% · "
         "X3 = thả chạy + stop −20%.",
         "- **REGIME:** G0 = không lọc · G1 = chặn mở lệnh mới khi SPY < MA200 và ret20 của SPY < −8%.",
         "- **SIZING:** 10% equity/lệnh, tối đa 10 vị thế, 1 vị thế/mã, ưu tiên gap_filled cao nhất, "
         "cap 3 lệnh mới/ngày — riêng X0G0 không cap ngày để tái hiện V1.",
         "- Equity curve giữ quy ước V1: gross (phí chỉ trừ vào return thống kê từng lệnh) — "
         "để mốc V1 đối chiếu được tuyệt đối; expectancy/lệnh là số ĐÃ trừ phí.",
         f"- Giai đoạn A 2018–2022: {meta['phaseA']['n_tickers']} mã có data, "
         f"{meta['phaseA']['n_events']} sự kiện gap, {meta['phaseA']['n_signals']} tín hiệu đạt chuẩn, "
         f"{meta['phaseA']['n_blocked_days']} ngày SPY bị G1 chặn trong cửa sổ data.",
         f"- Giai đoạn B 2025–2026: {meta['phaseB']['n_tickers']} mã có data, "
         f"{meta['phaseB']['n_events']} sự kiện gap (2025-10-30→2026-10-29), "
         f"{meta['phaseB']['n_signals']} tín hiệu còn đủ 20 phiên forward, "
         f"{meta['phaseB']['n_blocked_days']} ngày bị G1 chặn.",
         "- ⚠️ Survivorship bias: universe là top 600 cap hiện tại (2026) cho CẢ 2 giai đoạn — "
         "số lạc quan hơn thực tế, đặc biệt ở 2018–2022.", "",
         "## Kiểm chứng tái hiện V1 (X0+G0, giai đoạn A)", ""]
    m0 = combosA["X0G0"]
    L += [f"- V1 gốc (báo cáo 2018–2022): 789 lệnh, win 66.3%, expectancy ròng −0.14%/lệnh, "
          f"equity $107,937 (+7.94%), CAGR 1.54%, max DD −32.69%.",
          f"- V2 chạy lại X0G0: {m0['n_trades']} lệnh, win {fmt(m0['win_rate_pct'])}, expectancy "
          f"{fmt(m0['mean_net_ret_pct'])}/lệnh, equity ${m0['equity_end']:,.0f} "
          f"({fmt(m0['total_ret_pct'])}), CAGR {fmt(m0['cagr_pct'])}, max DD {fmt(m0['max_dd_pct'])}.",
          "", "## Kết quả grid", ""]
    L += grid_table(combosA, "Giai đoạn A — 2018–2022")
    L += [f"Benchmark SPY mua-giữ 2018–2022: total {fmt(benchA.get('total_ret_pct'))}, "
          f"CAGR {fmt(benchA.get('cagr_pct'))}, max DD {fmt(benchA.get('max_dd_pct'))}.", ""]
    L += grid_table(combosB, "Giai đoạn B — 2025–2026")
    L += [f"Benchmark SPY mua-giữ 2025–2026 ({benchB.get('start_date')}→{benchB.get('end_date')}): "
          f"total {fmt(benchB.get('total_ret_pct'))}, CAGR {fmt(benchB.get('cagr_pct'))}, "
          f"max DD {fmt(benchB.get('max_dd_pct'))}.", "",
          "## Theo năm — mốc V1 (X0G0) và các combo", ""]
    L += year_table(combosA["X0G0"], [2018, 2019, 2020, 2021, 2022], "A · X0G0 theo năm")
    for v in VARIANTS:
        for r in REGIMES:
            if v + r == "X0G0":
                continue
            L += year_table(combosA[v + r], [2018, 2019, 2020, 2021, 2022], f"A · {v}{r} theo năm")
    L += ["## Đối chiếu tiêu chí 'sống' (khai trước)", "",
          "Một biến thể được coi là SỐNG nếu: (1) expectancy ròng/lệnh > 0 ở CẢ 2 giai đoạn; "
          "(2) độ sâu max DD 2018–2022 nhỏ hơn X0G0 rõ rệt (vận hành hoá: |DD| bé hơn ≥3 điểm %); "
          "(3) CAGR 2018–2022 không thua SPY quá xa (vận hành hoá: ≥ CAGR SPY − 4 điểm %).", "",
          "| Combo | Exp>0 cả 2 giai đoạn | MaxDD A < X0G0 ≥3đ | CAGR A ≥ SPY−4đ | Đạt |",
          "|---|---|---|---|---|"]
    for key, chk in result["criteria"].items():
        ok = all(chk.values())
        L.append(f"| {key} | {'✓' if chk['expectancy_gt0_both_phases'] else '✗'} | "
                 f"{'✓' if chk['maxdd_A_clearly_below_X0G0'] else '✗'} | "
                 f"{'✓' if chk['cagr_A_not_far_behind_spy'] else '✗'} | "
                 f"{'**SỐNG**' if ok else 'không'} |")
    L += ["",
          f"- Combo đạt cả 3 tiêu chí: {', '.join(result['alive']) if result['alive'] else 'KHÔNG CÓ'}"
          f"; biến thể được chọn (maximin expectancy 2 giai đoạn): "
          f"**{result['chosen'] or 'không có'}**.", ""]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
