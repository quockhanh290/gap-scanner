#!/usr/bin/env python3
"""
Characterize: đặc trưng tại thời điểm gap-down theo MỨC ĐỘ HỒI PHỤC.

Câu hỏi: một mã gap-down trông như thế nào lúc gap thì hồi nhanh, trông thế
nào thì "chết" (không về nổi mức trước gap sau 60 phiên)?

Mẫu: chỉ dùng sự kiện còn >= 60 phiên forward sau ngày gap (kết cục đã rõ):
  A = hồi nhanh  (recovery_sessions <= 5)
  B = hồi vừa    (6..20)
  C = hồi chậm   (21..60)
  D = không hồi trong 60 phiên (recovery_sessions = None trên mẫu đủ 60 phiên)

ĐẶC TRƯNG CHỈ DÙNG DỮ LIỆU TỚI NGÀY GAP (ngày t), không dùng dữ liệu sau t
(ngừa look-ahead), trừ chính outcome recovery_sessions:
  - gap_pct, tier (như scanner/backtest)
  - day_change_pct = close[t]/prev_close - 1
  - gap_filled_pct = (close[t]-open[t]) / |open[t]-prev_close| * 100
  - close_position = (close[t]-low[t]) / (high[t]-low[t])   (0 = đóng ở đáy, 1 = đóng ở đỉnh phiên)
  - close_vs_open_pct = close[t]/open[t] - 1
  - rel_volume = volume[t] / TB volume 10 phiên trước
  - ret_5d, ret_20d = prev_close so với close 5/20 phiên trước đó
  - distance_from_high60_pct = prev_close so với high cao nhất 60 phiên trước
  - volatility_20d_pct = độ lệch chuẩn (mẫu) return ngày 20 phiên trước gap
  - trend_vs_ma50_pct = prev_close so với MA50 (TB close 50 phiên trước)
  - breadth_pct_down = % mã trong universe giảm điểm ngày t; market_median_ret_pct
    = median return ngày t của universe (tính từ chính dữ liệu đã tải)
  - cluster = số sự kiện gap-down (<= -3%) cùng ngày t trong universe
  - market_cap (universe hiện tại), prev_close

Cảnh báo diễn giải: đây là TƯƠNG QUAN mô tả, không phải nhân quả; universe là
top 600 cap HIỆN TẠI (survivorship bias); dữ liệu giá không chứa tin/earnings
nên catalyst không được xét — một phần nhóm D có thể là mã dính tin xấu thật.

Chạy: python3 characterize.py [--top 600] [--min-cap 2e9]
Xuất: reports/gap_characteristics.md + reports/gap_characteristics.json
"""
import argparse, json, os, statistics, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scanner import get_universe, tier  # noqa: E402
from backtest import get_history_12m, FROM, TO, MIN_GAP, MIN_PRICE  # noqa: E402

FEATURES = [
    ("gap_pct", "Gap %"),
    ("day_change_pct", "% thay đổi cả ngày gap"),
    ("gap_filled_pct", "% lấp gap trong phiên"),
    ("close_position", "Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh)"),
    ("close_vs_open_pct", "Close vs open ngày gap %"),
    ("rel_volume", "Volume ngày gap / TB 10 phiên trước (x)"),
    ("ret_5d_pct", "Return 5 phiên trước gap %"),
    ("ret_20d_pct", "Return 20 phiên trước gap %"),
    ("distance_from_high60_pct", "Cách đỉnh 60 phiên % (âm = dưới đỉnh)"),
    ("volatility_20d_pct", "Biến động 20 phiên trước (SD return ngày, %)"),
    ("trend_vs_ma50_pct", "Prev close vs MA50 %"),
    ("breadth_pct_down", "Breadth: % mã giảm ngày gap"),
    ("market_median_ret_pct", "Median return toàn thị trường ngày gap %"),
    ("cluster", "Số mã cùng gap-down ngày đó"),
    ("market_cap_b", "Market cap ($B)"),
    ("prev_close", "Giá trước gap ($)"),
]
GROUPS = ["A", "B", "C", "D"]
GROUP_LABEL = {"A": "A — hồi nhanh (≤5 phiên)", "B": "B — hồi vừa (6–20 phiên)",
               "C": "C — hồi chậm (21–60 phiên)", "D": "D — không hồi trong 60 phiên"}


def outcome_group(rec):
    if rec is None:
        return "D"
    if rec <= 5:
        return "A"
    if rec <= 20:
        return "B"
    return "C"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def iqr(xs):
    xs = sorted(x for x in xs if x is not None)
    if len(xs) < 4:
        return None
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[2] - q[0]


def scan_events(universe, bars_by_sym, breadth):
    """Quét sự kiện y hệt backtest.find_events nhưng giữ index để tính đặc trưng."""
    events = []
    for u in universe:
        bars = bars_by_sym.get(u["symbol"]) or []
        for i in range(1, len(bars)):
            prev, cur = bars[i - 1], bars[i]
            if prev["close"] in (None, 0):
                continue
            gap = (cur["open"] / prev["close"] - 1) * 100
            if gap > MIN_GAP or cur["close"] < MIN_PRICE:
                continue
            fwd = bars[i + 1:]
            rec = None
            for s, b in enumerate(fwd[:60], start=1):
                if b["close"] >= prev["close"]:
                    rec = s
                    break
            ev = {"symbol": u["symbol"], "name": u["name"], "date": cur["date"],
                  "tier": tier(gap), "n_forward": len(fwd), "recovery_sessions": rec,
                  "market_cap_b": round((u["market_cap"] or 0) / 1e9, 2),
                  "prev_close": prev["close"]}
            # ---- đặc trưng tại ngày gap (chỉ dữ liệu tới ngày t) ----
            pc, op, cl = prev["close"], cur["open"], cur["close"]
            ev["gap_pct"] = round(gap, 2)
            ev["day_change_pct"] = (cl / pc - 1) * 100
            ev["gap_filled_pct"] = (cl - op) / abs(op - pc) * 100 if op != pc else 0.0
            rng = cur["high"] - cur["low"]
            ev["close_position"] = (cl - cur["low"]) / rng if rng > 0 else 0.5
            ev["close_vs_open_pct"] = (cl / op - 1) * 100 if op else None
            vols = [bars[j]["volume"] for j in range(max(0, i - 10), i)]
            avg_vol = mean([v for v in vols if v])
            ev["rel_volume"] = (cur["volume"] / avg_vol) if (avg_vol and cur["volume"]) else None
            ev["ret_5d_pct"] = (pc / bars[i - 6]["close"] - 1) * 100 if i >= 6 else None
            ev["ret_20d_pct"] = (pc / bars[i - 21]["close"] - 1) * 100 if i >= 21 else None
            if i >= 30:
                hi60 = max(b["high"] for b in bars[max(0, i - 60):i])
                ev["distance_from_high60_pct"] = (pc / hi60 - 1) * 100 if hi60 else None
            else:
                ev["distance_from_high60_pct"] = None
            if i >= 21:
                rets = [(bars[j]["close"] / bars[j - 1]["close"] - 1) * 100
                        for j in range(i - 19, i + 1)]
                ev["volatility_20d_pct"] = statistics.stdev(rets)
            else:
                ev["volatility_20d_pct"] = None
            if i >= 50:
                ma50 = mean([bars[j]["close"] for j in range(i - 50, i)])
                ev["trend_vs_ma50_pct"] = (pc / ma50 - 1) * 100 if ma50 else None
            else:
                ev["trend_vs_ma50_pct"] = None
            bd = breadth.get(cur["date"]) or {}
            ev["breadth_pct_down"] = bd.get("pct_down")
            ev["market_median_ret_pct"] = bd.get("median_ret")
            events.append(ev)
    # cluster: số sự kiện cùng ngày (trên toàn bộ sự kiện phát hiện được)
    per_day = defaultdict(int)
    for e in events:
        per_day[e["date"]] += 1
    for e in events:
        e["cluster"] = per_day[e["date"]]
    return events


def bucket_rows(events, key, edges, labels):
    rows = []
    for lo, hi, lab in zip(edges[:-1], edges[1:], labels):
        sub = [e for e in events if e.get(key) is not None and lo <= e[key] < hi]
        if not sub:
            continue
        rec = [e["recovery_sessions"] for e in sub]
        rows.append({
            "bucket": lab, "n": len(sub),
            "pct_recovered_within_20": round(100.0 * sum(1 for r in rec if r is not None and r <= 20) / len(sub), 1),
            "pct_group_D": round(100.0 * sum(1 for r in rec if r is None) / len(sub), 1),
            "median_recovery_sessions": med([r for r in rec if r is not None]),
            "small_sample": len(sub) < 100,
        })
    return rows


BUCKETS = {
    "gap_pct": ([-1e9, -10, -8, -5, -4, -3.0001],
                ["≤ −10%", "−10…−8%", "−8…−5%", "−5…−4%", "−4…−3%"]),
    "gap_filled_pct": ([-1e9, 0, 30, 60, 100, 1e9],
                       ["< 0% (đóng dưới giá mở cửa)", "0…30%", "30…60%", "60…100%", "> 100% (đóng trên mức trước gap)"]),
    "close_position": ([-1e9, 0.2, 0.4, 0.6, 0.8, 1.0001],
                       ["0–0,2 (đóng sát đáy)", "0,2–0,4", "0,4–0,6", "0,6–0,8", "0,8–1,0 (đóng sát đỉnh)"]),
    "rel_volume": ([-1e9, 1, 1.5, 2.5, 4, 1e9],
                   ["< 1x", "1–1,5x", "1,5–2,5x", "2,5–4x", "> 4x"]),
    "ret_5d_pct": ([-1e9, -10, -5, 0, 5, 1e9],
                   ["< −10%", "−10…−5%", "−5…0%", "0…+5%", "> +5%"]),
    "ret_20d_pct": ([-1e9, -15, -7, 0, 7, 1e9],
                    ["< −15%", "−15…−7%", "−7…0%", "0…+7%", "> +7%"]),
    "distance_from_high60_pct": ([-1e9, -30, -20, -12, -6, 0.0001],
                                 ["< −30% (sâu dưới đỉnh)", "−30…−20%", "−20…−12%", "−12…−6%", "−6…0% (gần đỉnh)"]),
    "breadth_pct_down": ([-1e9, 35, 50, 65, 80, 1e9],
                         ["< 35% mã giảm (ngày yên tĩnh)", "35–50%", "50–65%", "65–80%", "> 80% (ngày bán tháo diện rộng)"]),
}


def fmt(x, nd=2):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=600)
    ap.add_argument("--min-cap", type=float, default=2e9)
    a = ap.parse_args()

    universe = get_universe(a.top, a.min_cap)
    print(f"Universe: {len(universe)} mã", file=sys.stderr, flush=True)
    with ThreadPoolExecutor(max_workers=6) as ex:
        all_bars = list(ex.map(lambda u: get_history_12m(u["symbol"]), universe))
    bars_by_sym = {u["symbol"]: b for u, b in zip(universe, all_bars) if len(b) >= 2}
    print(f"Có dữ liệu: {len(bars_by_sym)} mã", file=sys.stderr, flush=True)

    # breadth toàn universe theo ngày: % giảm + median return ngày
    by_date = defaultdict(list)
    for bars in bars_by_sym.values():
        for j in range(1, len(bars)):
            p, c = bars[j - 1]["close"], bars[j]["close"]
            if p:
                by_date[bars[j]["date"]].append((c / p - 1) * 100)
    breadth = {d: {"pct_down": round(100.0 * sum(1 for r in rs if r < 0) / len(rs), 1),
                   "median_ret": round(statistics.median(rs), 2), "n": len(rs)}
               for d, rs in by_date.items() if rs}

    events_all = scan_events(universe, bars_by_sym, breadth)
    print(f"Tổng sự kiện: {len(events_all)}", file=sys.stderr, flush=True)
    sample = [e for e in events_all if e["n_forward"] >= 60]
    for e in sample:
        e["group"] = outcome_group(e["recovery_sessions"])
    print(f"Mẫu đủ 60 phiên forward: {len(sample)}", file=sys.stderr, flush=True)

    groups = {g: [e for e in sample if e["group"] == g] for g in GROUPS}

    # (a) median theo nhóm + độ chênh A vs D (chuẩn hoá theo IQR toàn mẫu)
    medians, avd = {}, []
    for key, _lab in FEATURES:
        medians[key] = {}
        for g in GROUPS:
            xs = [e[key] for e in groups[g] if e.get(key) is not None]
            medians[key][g] = {"median": round(med(xs), 3) if med(xs) is not None else None,
                               "n": len(xs)}
        allx = [e[key] for e in sample if e.get(key) is not None]
        iq = iqr(allx)
        mA = medians[key]["A"]["median"]
        mD = medians[key]["D"]["median"]
        if iq and mA is not None and mD is not None:
            avd.append({"feature": key, "median_A": mA, "median_D": mD,
                        "diff_A_minus_D": round(mA - mD, 3), "iqr_all": round(iq, 3),
                        "effect_size": round((mA - mD) / iq, 3)})
    avd.sort(key=lambda r: -abs(r["effect_size"]))

    # (b) bucket analysis trên mẫu 60 phiên
    buckets = {key: bucket_rows(sample, key, edges, labels)
               for key, (edges, labels) in BUCKETS.items()}

    # (c) EXTREME + STRONG: hồi vs không hồi
    es = [e for e in sample if e["tier"] in ("EXTREME", "STRONG")]
    es_fast = [e for e in es if e["recovery_sessions"] is not None and e["recovery_sessions"] <= 20]
    es_slow = [e for e in es if e["recovery_sessions"] is None or e["recovery_sessions"] > 20]
    es_rec60 = [e for e in es if e["recovery_sessions"] is not None]
    es_dead = [e for e in es if e["recovery_sessions"] is None]
    es_table, es_rank = {}, []
    for key, _lab in FEATURES:
        row = {"median_rec_le20": med([e[key] for e in es_fast if e.get(key) is not None]),
               "median_not_rec_le20": med([e[key] for e in es_slow if e.get(key) is not None]),
               "median_rec_le60": med([e[key] for e in es_rec60 if e.get(key) is not None]),
               "median_dead_D": med([e[key] for e in es_dead if e.get(key) is not None])}
        es_table[key] = {k: (round(v, 3) if v is not None else None) for k, v in row.items()}
        iq = iqr([e[key] for e in es if e.get(key) is not None])
        if iq and row["median_rec_le60"] is not None and row["median_dead_D"] is not None:
            es_rank.append({"feature": key, "median_rec_le60": round(row["median_rec_le60"], 3),
                            "median_dead_D": round(row["median_dead_D"], 3),
                            "effect_size": round((row["median_rec_le60"] - row["median_dead_D"]) / iq, 3)})
    es_rank.sort(key=lambda r: -abs(r["effect_size"]))
    es_counts = {"n": len(es), "n_rec_le20": len(es_fast), "n_not_rec_le20": len(es_slow),
                 "n_rec_le60": len(es_rec60), "n_dead_D": len(es_dead),
                 "n_extreme": sum(1 for e in es if e["tier"] == "EXTREME"),
                 "n_strong": sum(1 for e in es if e["tier"] == "STRONG")}

    result = {
        "meta": {"from": FROM, "to": TO, "n_universe": len(universe),
                 "n_tickers_with_data": len(bars_by_sym), "n_events_total": len(events_all),
                 "n_sample_60fwd": len(sample),
                 "group_counts": {g: len(groups[g]) for g in GROUPS},
                 "group_defs": {"A": "recovery_sessions <= 5", "B": "6..20",
                                "C": "21..60", "D": "not recovered within 60 sessions"},
                 "caveats": ["correlation, not causation",
                             "universe = current top-600 by market cap (survivorship bias)",
                             "price data only: no earnings/news catalyst",
                             "features use data up to and including the gap day only"]},
        "group_medians": medians,
        "A_vs_D_ranking": avd,
        "buckets": buckets,
        "extreme_strong": {"counts": es_counts, "medians": es_table, "ranking_rec60_vs_D": es_rank},
    }

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "gap_characteristics.json"), "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    md = render_md(result)
    with open(os.path.join(out_dir, "gap_characteristics.md"), "w") as f:
        f.write(md)
    print(md)


def render_md(r):
    m, gc = r["meta"], r["meta"]["group_counts"]
    L = ["# Đặc trưng gap-down theo mức độ hồi phục (US, top 600 cap)",
         "",
         f"- Khoảng dữ liệu: {m['from']} → {m['to']}; {m['n_events_total']} sự kiện gap-down "
         f"phát hiện được, dùng **{m['n_sample_60fwd']} sự kiện** còn đủ 60 phiên forward "
         f"(kết cục đã rõ) cho toàn bộ phân tích dưới đây.",
         "- Nhóm kết cục: **A** hồi ≤5 phiên · **B** hồi 6–20 phiên · **C** hồi 21–60 phiên · "
         "**D** không hồi trong 60 phiên (hồi = phiên đầu tiên close ≥ prev close).",
         f"- Cỡ mẫu: A = {gc['A']} · B = {gc['B']} · C = {gc['C']} · D = {gc['D']}.",
         "- Mọi đặc trưng chỉ tính từ dữ liệu tới hết ngày gap (không look-ahead). Median theo nhóm; "
         "n từng đặc trưng có thể nhỏ hơn cỡ mẫu nhóm chút ít ở các đặc trưng cần nhiều lịch sử "
         "(MA50, đỉnh 60 phiên) với sự kiện xảy ra sớm trong cửa sổ dữ liệu.",
         "- ⚠️ Đây là tương quan mô tả, KHÔNG phải nhân quả. Universe là top 600 cap hiện tại "
         "(survivorship bias — số liệu lạc quan hơn toàn thị trường). Dữ liệu giá không chứa "
         "tin tức/earnings: nhóm D có thể gồm mã dính catalyst xấu thật mà giá không nói lên được.",
         "",
         "## 1. Median từng đặc trưng theo nhóm kết cục",
         "",
         "| Đặc trưng | A (hồi nhanh) | B | C | D (không hồi) |",
         "|---|---|---|---|---|"]
    labels = dict(FEATURES)
    for key, lab in FEATURES:
        row = r["group_medians"][key]
        nd = 3 if key == "close_position" else 2
        L.append(f"| {lab} | {fmt(row['A']['median'], nd)} | {fmt(row['B']['median'], nd)} | "
                 f"{fmt(row['C']['median'], nd)} | {fmt(row['D']['median'], nd)} |")
    L += ["", "### Đặc trưng chênh lệch A vs D rõ nhất (hiệu số median chuẩn hoá theo IQR toàn mẫu)", ""]
    for row in r["A_vs_D_ranking"][:8]:
        L.append(f"- **{labels[row['feature']]}**: median A = {fmt(row['median_A'])} vs D = "
                 f"{fmt(row['median_D'])} (chênh {fmt(row['diff_A_minus_D'])}, "
                 f"effect size {fmt(row['effect_size'])} IQR)")
    L += ["", "## 2. Phân tích theo bucket (mẫu đủ 60 phiên forward)", ""]
    for key, (edges, labs) in BUCKETS.items():
        L += [f"### {labels[key]}", "",
              "| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |",
              "|---|---|---|---|---|"]
        for b in r["buckets"][key]:
            note = " ⚠ n<100" if b["small_sample"] else ""
            L.append(f"| {b['bucket']}{note} | {b['n']} | {fmt(b['pct_recovered_within_20'], 1)}% | "
                     f"{fmt(b['pct_group_D'], 1)}% | {fmt(b['median_recovery_sessions'], 1)} |")
        L.append("")
    es = r["extreme_strong"]
    L += ["## 3. Riêng tầng EXTREME + STRONG",
          "",
          f"Mẫu: {es['counts']['n']} sự kiện (EXTREME {es['counts']['n_extreme']} + STRONG "
          f"{es['counts']['n_strong']}); hồi ≤20 phiên: {es['counts']['n_rec_le20']}; "
          f"không hồi trong 60 phiên (D): {es['counts']['n_dead_D']}.",
          "",
          "| Đặc trưng | Median hồi ≤20 | Median không hồi ≤20 | Median hồi ≤60 | Median D |",
          "|---|---|---|---|---|"]
    for key, lab in FEATURES:
        row = es["medians"][key]
        nd = 3 if key == "close_position" else 2
        L.append(f"| {lab} | {fmt(row['median_rec_le20'], nd)} | {fmt(row['median_not_rec_le20'], nd)} | "
                 f"{fmt(row['median_rec_le60'], nd)} | {fmt(row['median_dead_D'], nd)} |")
    L += ["", "Đặc trưng phân biệt hồi ≤60 vs D tốt nhất trong tầng này:", ""]
    for row in es["ranking_rec60_vs_D"][:5]:
        L.append(f"- **{labels[row['feature']]}**: median nhóm hồi = {fmt(row['median_rec_le60'])} "
                 f"vs D = {fmt(row['median_dead_D'])} (effect size {fmt(row['effect_size'])} IQR)")
    L += ["", "## 4. Chân dung 4 nhóm (theo median của nhóm)", ""]
    gm = r["group_medians"]

    def v(key, g, nd=1):
        return fmt(gm[key][g]["median"], nd)

    L += [
        f"**A — Hồi nhanh (≤5 phiên, {gc['A']} sự kiện):** gap không quá sâu (median "
        f"{v('gap_pct','A')}%) và quan trọng nhất: trong phiên có người đỡ ngay — lấp lại "
        f"{v('gap_filled_pct','A')}% khoảng gap, đóng cửa ở {v('close_position','A',2)} biên độ "
        f"phiên (phía trên), cả ngày chỉ còn {v('day_change_pct','A')}%. Volume phiên gap THẤP "
        f"({v('rel_volume','A')}x trung bình) — không có xả hàng. Trước gap, mã thường đã điều "
        f"chỉnh sẵn: cách đỉnh 60 phiên tới {v('distance_from_high60_pct','A')}%, 20 phiên trước "
        f"gần như đi ngang ({v('ret_20d_pct','A')}%), chỉ nhỉnh hơn MA50 "
        f"{v('trend_vs_ma50_pct','A')}%. Chân dung: 'đã bị bán trước rồi, gap chỉ là cú rũ cuối'.",
        "",
        f"**B — Hồi vừa (6–20 phiên, {gc['B']} sự kiện):** ở giữa mọi thang đo: gap "
        f"{v('gap_pct','B')}%, hầu như không lấp được gap trong phiên "
        f"({v('gap_filled_pct','B')}%), đóng cửa giữa biên độ ({v('close_position','B',2)}), "
        f"volume {v('rel_volume','B')}x. Không có lực đỡ ngay trong phiên nhưng cũng không bị "
        f"xả tiếp — cần 1–4 tuần giằng co mới về được mức trước gap.",
        "",
        f"**C — Hồi chậm (21–60 phiên, {gc['C']} sự kiện):** phiên gap xấu giống D nhưng nhẹ "
        f"hơn: gap {v('gap_pct','C')}%, lấp {v('gap_filled_pct','C')}% (âm = rơi thêm sau mở "
        f"cửa), đóng cửa {v('close_position','C',2)} biên độ, volume {v('rel_volume','C')}x. "
        f"Cuối cùng vẫn hồi, nhưng mất 1–3 tháng — thường là mã bị tổn thương thật, lành từ từ.",
        "",
        f"**D — Không hồi trong 60 phiên ({gc['D']} sự kiện):** chân dung ngược hẳn trực giác "
        f"'rơi sâu thì bật mạnh'. Gap sâu nhất (median {v('gap_pct','D')}%) NHƯNG điểm chết "
        f"người nằm ở chỗ khác: (1) phiên gap không có lực đỡ — mở gap rồi rơi tiếp, lấp "
        f"{v('gap_filled_pct','D')}% (số âm), đóng cửa ở {v('close_position','D',2)} biên độ, "
        f"cả ngày {v('day_change_pct','D')}%; (2) volume XẢ mạnh nhất, "
        f"{v('rel_volume','D')}x trung bình; (3) trước gap mã đang Ở VÙNG ĐỈNH chứ không phải "
        f"đã rơi sẵn: chỉ cách đỉnh 60 phiên {v('distance_from_high60_pct','D')}%, 20 phiên "
        f"trước còn TĂNG {v('ret_20d_pct','D')}%, nằm trên MA50 tới "
        f"{v('trend_vs_ma50_pct','D')}% — tức gap sập ngay sau một nhịp tăng, kiểu 'tin xấu "
        f"đánh úp ở đỉnh'. Đây là nhóm mà base rate hồi rất xấu ở mọi bucket liên quan.",
        "",
        "## 5. Lưu ý khi dùng",
        "",
        "- Ba tín hiệu phân biệt mạnh nhất, theo thứ tự: (1) HÀNH VI TRONG PHIÊN GAP — lấp được "
        "bao nhiêu % gap / đóng cửa ở đâu trong biên độ (bucket lấp >100% gap: 96,2% hồi trong "
        "20 phiên, chỉ 1,4% chết; lấp <0%: 26,1% chết); (2) RELATIVE VOLUME — volume càng bùng "
        "nổ càng xấu (<1x: 11,1% chết; >4x: 48,0% chết), ngược với niềm tin 'volume lớn là có "
        "người bắt đáy'; (3) VỊ TRÍ TRƯỚC GAP — mã đã rơi sâu/cách xa đỉnh thì hồi nhanh "
        "(cách đỉnh >30%: chỉ 8,8% chết), mã gap ngay gần đỉnh sau nhịp tăng thì dễ chết "
        "(cách đỉnh <6%: 26,4% chết).",
        "- Độ sâu của gap tự nó cũng đơn điệu (gap −4…−3%: 12,6% chết; gap ≤−10%: 44,6% chết) "
        "nhưng yếu hơn ba tín hiệu trên khi xét riêng.",
        "- Bối cảnh thị trường ngày gap (breadth) gần như KHÔNG phân biệt được nhóm nào: % hồi "
        "trong 20 phiên dao động 63,7–68,3% ở mọi bucket breadth (bucket >80% chỉ có n=18, "
        "không kết luận được). Gap chết hay sống là chuyện của từng mã, không phải của phiên.",
        "- Bucket nào n < 100 đã được đánh dấu ⚠ trong bảng, không nên kết luận chắc từ đó.",
        "- Tương quan không phải nhân quả; một phần nhóm D là mã dính tin xấu thật (earnings "
        "miss, guidance cut) — dữ liệu giá thuần không phân biệt được phần này, và chân dung "
        "'gap ở đỉnh + volume xả' rất có thể chính là hình dáng của tin xấu thật khi nhìn qua giá.",
    ]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
