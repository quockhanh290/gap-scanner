#!/usr/bin/env python3
"""
Backtest đường đi sau gap-down (US stocks) — dùng cho Gap Scanner.

Câu hỏi: sau một phiên gap-down (open <= -3% so với close hôm trước), giá
thường đi tiếp thế nào? Bao lâu thì hồi về mức trước gap (prev close)?

Dữ liệu: Nasdaq historical API, 12 tháng (2025-10-30 -> 2026-10-30, ~251 phiên).
BẮT BUỘC có &limit=9999 — thiếu nó API chỉ trả 15 dòng gần nhất.
Universe: top 600 theo market cap HIỆN TẠI (Nasdaq screener, qua scanner.get_universe)
=> có survivorship bias: mã đã rời top/rớt sàn trong năm không còn trong mẫu.

Định nghĩa sự kiện (ngày t là ngày gap):
  gap_pct = open[t]/close[t-1] - 1 <= -3%, và close[t] >= $10.
  Tầng: EXTREME <= -8% | STRONG -5..-8% | WATCH -3..-5%.
  prev_close = close[t-1] (mức trước gap cần hồi về), gap_close = close[t].

Thống kê (mỗi mốc dùng mẫu con có đủ phiên forward — xử lý censoring minh bạch):
  - T+k (k = 1,3,5,10,20): % sự kiện close[T+k] < gap_close (xuống tiếp),
    return TB/median của close[T+k] so với gap_close. Mẫu: sự kiện còn >= k phiên forward.
  - Hồi phục: phiên đầu tiên s (1..60) mà close[t+s] >= prev_close.
    % hồi trong 5/10/20/60 phiên (mẫu: còn >= mốc đó phiên forward).
    Median/mean số phiên hồi: chỉ trên nhóm ĐÃ hồi trong 60 phiên.
    % không hồi trong 60 phiên: trên mẫu còn đủ 60 phiên forward.
  - Rơi thêm sâu nhất: min(low[T+1..T+10]) so với gap_close (mẫu: còn >= 10 phiên forward).

Chạy: python3 backtest.py [--top 600] [--min-cap 2e9]
Xuất: reports/backtest_gap_forward.md + reports/backtest_gap_forward.json
"""
import argparse, json, os, statistics, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scanner import BASE, get_json, get_universe, money, tier  # tái dùng của scanner

FROM, TO = "2025-10-30", "2026-10-30"
HORIZONS = [1, 3, 5, 10, 20]
RECOVERY_MARKS = [5, 10, 20, 60]
MIN_PRICE = 10.0
MIN_GAP = -3.0


def get_history_12m(sym):
    """Trả bars theo thứ tự thời gian tăng dần (API trả mới -> cũ nên đảo lại)."""
    j = get_json(f"{BASE}/api/quote/{sym}/historical?assetclass=stocks"
                 f"&fromdate={FROM}&todate={TO}&random=1&limit=9999")
    rows = (((j or {}).get("data") or {}).get("tradesTable") or {}).get("rows") or []
    bars = []
    for r in rows:
        b = {"date": r.get("date"), "open": money(r.get("open")), "high": money(r.get("high")),
             "low": money(r.get("low")), "close": money(r.get("close")),
             "volume": money(r.get("volume"))}
        if None not in (b["open"], b["high"], b["low"], b["close"]):
            bars.append(b)
    bars.reverse()
    return bars


def find_events(sym, name, bars):
    evs = []
    for i in range(1, len(bars)):
        prev, cur = bars[i - 1], bars[i]
        if prev["close"] in (None, 0):
            continue
        gap = (cur["open"] / prev["close"] - 1) * 100
        if gap > MIN_GAP or cur["close"] < MIN_PRICE:
            continue
        fwd = bars[i + 1:]  # các phiên sau ngày gap
        ev = {"symbol": sym, "name": name, "date": cur["date"], "gap_pct": round(gap, 2),
              "tier": tier(gap), "prev_close": prev["close"], "gap_close": cur["close"],
              "n_forward": len(fwd)}
        # returns tại các mốc horizon
        for k in HORIZONS:
            if len(fwd) >= k:
                ev[f"ret_t{k}"] = (fwd[k - 1]["close"] / cur["close"] - 1) * 100
        # rơi thêm sâu nhất trong 10 phiên sau
        if len(fwd) >= 10:
            ev["max_drop_10"] = (min(b["low"] for b in fwd[:10]) / cur["close"] - 1) * 100
        # hồi về prev_close: phiên đầu tiên close >= prev_close trong 60 phiên
        rec = None
        for s, b in enumerate(fwd[:60], start=1):
            if b["close"] >= prev["close"]:
                rec = s
                break
        ev["recovery_sessions"] = rec  # None = chưa hồi trong số phiên quan sát được (<=60)
        evs.append(ev)
    return evs


def pct(num, den):
    return round(100.0 * num / den, 1) if den else None


def agg(events):
    """Tổng hợp một nhóm sự kiện thành dict số liệu."""
    out = {"n_events_total": len(events), "horizons": {}, "recovery": {}}
    for k in HORIZONS:
        rs = [e[f"ret_t{k}"] for e in events if f"ret_t{k}" in e]
        if rs:
            out["horizons"][str(k)] = {
                "n": len(rs),
                "pct_down_vs_gap_close": pct(sum(1 for r in rs if r < 0), len(rs)),
                "mean_ret_pct": round(statistics.mean(rs), 2),
                "median_ret_pct": round(statistics.median(rs), 2),
            }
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


def fmt(x, suffix="%"):
    return "—" if x is None else f"{x}{suffix}"


def render_md(meta, groups):
    L = ["# Backtest: đường đi sau gap-down (US, top 600 cap)",
         "",
         f"- Khoảng dữ liệu: {meta['from']} → {meta['to']} ({meta['n_tickers_with_data']} mã có dữ liệu, "
         f"universe {meta['n_universe']} mã).",
         f"- Sự kiện gap-down (open/prev close − 1 ≤ −3%, close ngày gap ≥ $10): "
         f"**{meta['n_events']} sự kiện**.",
         "- Định nghĩa hồi phục: phiên đầu tiên close ≥ prev close (mức đóng cửa trước ngày gap).",
         "- Mỗi mốc thống kê chỉ dùng sự kiện còn đủ phiên forward cho mốc đó (tránh censoring); "
         "cột n ghi rõ cỡ mẫu từng mốc.",
         "- ⚠️ Survivorship bias: universe là top 600 theo market cap HIỆN TẠI — mã đã rớt khỏi top/"
         "delist trong 12 tháng không có trong mẫu, nên số liệu lạc quan hơn thực tế toàn thị trường.",
         "- Các sự kiện không độc lập hoàn toàn: một mã có thể gap nhiều lần, và nhiều mã gap cùng "
         "một phiên bán tháo (sự kiện cụm theo ngày).",
         ""]
    for gname in ["ALL", "EXTREME", "STRONG", "WATCH"]:
        g = groups[gname]
        L += [f"## {gname} — {g['n_events_total']} sự kiện (gap TB {fmt(g.get('mean_gap_pct'))}, "
              f"median {fmt(g.get('median_gap_pct'))})", ""]
        L += ["### Đi tiếp sau ngày gap (so với close ngày gap)",
              "| Mốc | n | % close thấp hơn close ngày gap | Return TB | Return median |",
              "|---|---|---|---|---|"]
        for k in HORIZONS:
            h = g["horizons"].get(str(k))
            if h:
                L.append(f"| T+{k} | {h['n']} | {fmt(h['pct_down_vs_gap_close'])} | "
                         f"{fmt(h['mean_ret_pct'])} | {fmt(h['median_ret_pct'])} |")
        r = g["recovery"]
        L += ["", "### Hồi về mức trước gap (prev close)",
              f"- Hồi trong 5 phiên: {fmt(r.get('pct_recovered_within_5'))} · "
              f"10 phiên: {fmt(r.get('pct_recovered_within_10'))} · "
              f"20 phiên: {fmt(r.get('pct_recovered_within_20'))} · "
              f"60 phiên: {fmt(r.get('pct_recovered_within_60'))}",
              f"- Không hồi nổi trong 60 phiên: {fmt(r.get('pct_not_recovered_in_60'))} "
              f"(mẫu {r.get('n_full_60', '—')} sự kiện đủ 60 phiên forward)"]
        if "median_sessions_to_recover" in r:
            L.append(f"- Thời gian hồi (nhóm đã hồi ≤60 phiên): median "
                     f"{r['median_sessions_to_recover']} phiên, TB {r['mean_sessions_to_recover']} phiên")
        d = g.get("max_drop_10")
        if d:
            L += ["", f"### Rơi thêm sâu nhất trong 10 phiên sau gap (min low vs close ngày gap, n={d['n']})",
                  f"- TB {fmt(d['mean_pct'])} · median {fmt(d['median_pct'])}"]
        L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-cap", type=float, default=2e9)
    a = ap.parse_args()

    universe = get_universe(a.top, a.min_cap)
    print(f"Universe: {len(universe)} mã", file=sys.stderr, flush=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        all_bars = list(ex.map(lambda u: get_history_12m(u["symbol"]), universe))
    ok = [(u, b) for u, b in zip(universe, all_bars) if len(b) >= 2]
    print(f"Có dữ liệu: {len(ok)} mã", file=sys.stderr, flush=True)

    events = []
    for u, bars in ok:
        events.extend(find_events(u["symbol"], u["name"], bars))
    print(f"Tổng sự kiện gap-down: {len(events)}", file=sys.stderr, flush=True)

    groups = {"ALL": agg(events)}
    for t in ["EXTREME", "STRONG", "WATCH"]:
        groups[t] = agg([e for e in events if e["tier"] == t])

    meta = {"from": FROM, "to": TO, "n_universe": len(universe),
            "n_tickers_with_data": len(ok), "n_events": len(events),
            "definitions": {
                "event": "open[t]/close[t-1]-1 <= -3% and close[t] >= $10",
                "tiers": "EXTREME <= -8%; STRONG -5..-8%; WATCH -3..-5%",
                "down_continuation": "close[T+k] < close on gap day",
                "recovery": "first session within 60 with close >= prev_close",
                "max_drop_10": "min low over T+1..T+10 vs gap-day close",
                "censoring": "each horizon/recovery mark uses only events with enough forward sessions",
                "survivorship_bias": "universe = current top-600 by market cap",
            }}
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "backtest_gap_forward.json"), "w") as f:
        json.dump({"meta": meta, "groups": groups, "events": events}, f, indent=2, ensure_ascii=False)
    md = render_md(meta, groups)
    with open(os.path.join(out_dir, "backtest_gap_forward.md"), "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
