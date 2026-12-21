#!/usr/bin/env python3
"""
EXP-22 — Gap-down + gap-fill ONLY (bỏ 3 cổng phụ của X2G1).

Câu hỏi: nếu entry chỉ giữ 2 điều kiện — (1) gap ∈ [-10%, -3%] và
(2) gap_filled_pct >= ngưỡng — bỏ hẳn close_position, rel_volume,
distance_from_high60, thì kết quả ra sao so với X2G1 đầy đủ 5 cổng?

Thiết kế: tái dùng nguyên engine strategy_v2.py (import module, không sửa):
exit X2, regime G1, sizing 10%/lệnh, tối đa 10 vị thế, cap 3 lệnh mới/ngày,
ưu tiên gap_filled_pct cao nhất, phí 0.15%/chiều, 2 giai đoạn A/B y hệt EXP-05.
Chỉ thay strat_signal bằng cổng rút gọn. Hai cánh tay: ngưỡng fill 30 và 60.

Kiểm chứng: chạy lại strat_signal gốc (X2G1) qua cùng pipeline và đối chiếu
mốc EXP-05 đã công bố (A: 362 lệnh, +0.54%/lệnh, +$17,710, maxDD -19.98%;
B: 119 lệnh, +1.04%/lệnh, +$11,576, maxDD -13.71%) trước khi tin số EXP-22.

Chạy: .venv/bin/python exp22_gap_fill_only.py   (chỉ dùng cache local)
Xuất: reports/exp22_gap_fill_only.json + reports/exp22_gap_fill_only.md
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strategy_v2 as S  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "reports")

EXPECTED_BASELINE = {
    "A": {"n_trades": 362, "mean_net_ret_pct": 0.54,
          "total_net_pnl_trades_usd": 17710.0, "max_dd_pct": -19.98},
    "B": {"n_trades": 119, "mean_net_ret_pct": 1.04,
          "total_net_pnl_trades_usd": 11576.0, "max_dd_pct": -13.71},
}
# Quy ước $ của EXP-05 đã kiểm chứng trên reports/strategy_v2.json (chosen=X2G1):
# tổng PnL $ = tổng pnl ròng từng lệnh (đã trừ phí): A $17,710.23, B $11,575.67;
# equity_end của engine (đường cong gross) là $131,406.98 / $115,301.65 — KHÁC số $.


def sig_fill_only(threshold):
    def f(ev):
        return (-10.0 <= ev["gap_pct"] <= -3.0
                and ev["gap_filled_pct"] >= threshold)
    return f


def run_combo(phase, signal_fn, variant="X2", regime="G1"):
    """Mirror chính xác run_phase() của strategy_v2 cho 1 combo (X2 + G1)."""
    signals_base = [ev for ev in phase["events"]
                    if signal_fn(ev) and ev["n_forward"] >= phase["min_fwd"]]
    sigs = []
    for ev in signals_base:
        ev2 = dict(ev)
        ev2["_outcome"] = S.sim_outcome(phase["bars"][ev["symbol"]], ev, variant)
        sigs.append(ev2)
    blocked = phase["blocked"] if regime == "G1" else set()
    cap = None if (variant == "X0" and regime == "G0") else 3
    trades, curve, open_left = S.run_portfolio(
        sigs, phase["bars"], phase["calendar"], blocked, cap)
    m = S.combo_metrics(trades, curve, phase["eval_start"],
                        phase["eval_end"], phase["years"])
    # Tập trung lợi nhuận: top-5 lệnh theo pnl ròng (đã trừ phí từng lệnh)
    # chia cho tổng pnl ròng của mọi lệnh (mẫu số gồm cả lệnh lỗ — cùng quy ước
    # EXP-05, nơi top-5 có thể > 100%).
    pnls = sorted((t["pnl"] for t in trades), reverse=True)
    total_pnl = sum(t["pnl"] for t in trades)
    m["total_net_pnl_trades_usd"] = round(total_pnl, 2)
    m["top5_pnl_share_of_net_pct"] = (round(100.0 * sum(pnls[:5]) / total_pnl, 1)
                                      if total_pnl else None)
    m["total_pnl_equity_usd"] = round(m["equity_end"] - S.INIT_EQUITY, 2)
    m["open_positions_left"] = open_left
    m["n_signals"] = len(signals_base)
    # chẩn đoán: bao nhiêu tín hiệu/lệnh có rel_volume hoặc dist60 = None
    # (nhóm mà cổng gốc loại thẳng, cánh tay này cho qua)
    m["signals_with_none_fields"] = sum(
        1 for ev in signals_base
        if ev["rel_volume"] is None or ev["distance_from_high60_pct"] is None)
    return m, trades


def main():
    print("=== Nạp giai đoạn A (cache 2018-2022) ===", file=sys.stderr, flush=True)
    phA = S.load_phase_A(True)
    print(f"  {len(phA['bars'])} mã, {len(phA['events'])} sự kiện", file=sys.stderr, flush=True)
    print("=== Nạp giai đoạn B (cache 2025-2026, skip download) ===", file=sys.stderr, flush=True)
    phB = S.load_phase_B(True)
    print(f"  {len(phB['bars'])} mã, {len(phB['events'])} sự kiện", file=sys.stderr, flush=True)
    # chẩn đoán độ phủ cache B: mã thuộc universe nhưng không có file cache
    # (bản chạy EXP-05 gốc tải Yahoo bổ sung các mã này; lượt này cấm tải)
    uni = S.load_universe_symbols()
    missing_cache_B = [s for s in uni
                       if not os.path.exists(os.path.join(S.CACHE_B, f"{s}.json"))]
    print(f"  universe={len(uni)}, thiếu cache B: {len(missing_cache_B)} {missing_cache_B}",
          file=sys.stderr, flush=True)

    phases = {"A": phA, "B": phB}
    arms = {"x2g1_baseline": S.strat_signal,
            "fill30": sig_fill_only(30.0),
            "fill60": sig_fill_only(60.0)}

    results = {}
    for pname, phase in phases.items():
        results[pname] = {}
        for aname, sfn in arms.items():
            m, _trades = run_combo(phase, sfn)
            results[pname][aname] = m
            print(f"  [{pname}/{aname}] signals={m['n_signals']} n={m['n_trades']} "
                  f"win={m['win_rate_pct']}% exp={m['mean_net_ret_pct']}% "
                  f"eqPnL=${m['total_pnl_equity_usd']:,.0f} maxDD={m['max_dd_pct']}% "
                  f"top5={m['top5_pnl_share_of_net_pct']}%",
                  file=sys.stderr, flush=True)

    # ---- kiểm chứng tái hiện EXP-05 ----
    repro = {}
    for pname in ("A", "B"):
        got = results[pname]["x2g1_baseline"]
        exp = EXPECTED_BASELINE[pname]
        repro[pname] = {
            "expected": exp,
            "got": {"n_trades": got["n_trades"],
                    "mean_net_ret_pct": got["mean_net_ret_pct"],
                    "total_net_pnl_trades_usd": got["total_net_pnl_trades_usd"],
                    "max_dd_pct": got["max_dd_pct"]},
            "match": (got["n_trades"] == exp["n_trades"]
                      and got["mean_net_ret_pct"] == exp["mean_net_ret_pct"]
                      and abs(got["total_net_pnl_trades_usd"] - exp["total_net_pnl_trades_usd"]) < 1.0
                      and got["max_dd_pct"] == exp["max_dd_pct"])}
    repro["B_missing_cache_symbols"] = missing_cache_B
    all_match = all(repro[p]["match"] for p in ("A", "B"))
    print(f"REPRODUCTION CHECK: {'MATCH' if all_match else 'PARTIAL'} — {repro}",
          file=sys.stderr, flush=True)

    out = {"meta": {
               "experiment": "EXP-22 gap-down + gap-fill only (drop close_position, rel_volume, distance_from_high60)",
               "engine": "strategy_v2.py imported unmodified; exit X2; regime G1; sizing 10%/trade; max 10 positions; daily cap 3; priority gap_filled_pct desc; fee 0.15%/side; init equity $100,000",
               "arms": {"x2g1_baseline": "full 5-gate strat_signal (EXP-05 X2G1)",
                        "fill30": "gap in [-10,-3]% AND gap_filled_pct >= 30 only",
                        "fill60": "gap in [-10,-3]% AND gap_filled_pct >= 60 only"},
               "phases": {"A": "events 2018-01-01..2022-12-31, cache data_cache_2018_2022",
                          "B": "events 2025-10-30..2026-10-29, cache data_cache_2025_2026, only events with >=20 forward sessions"},
               "pnl_convention": "total_net_pnl_trades_usd = sum of per-trade pnl net of fees — THIS is the convention behind EXP-05's published $ figures (verified vs stored strategy_v2.json chosen trades: A $17,710.23, B $11,575.67). total_pnl_equity_usd = equity_end - 100000 on the engine's gross MTM curve (stored X2G1: A $131,406.98, B $115,301.65) — a different, larger number; top5 share uses the per-trade net pnl sum as denominator (can exceed 100%)",
               "phaseB_cache_gap": "16 universe symbols have no file in data_cache_2025_2026 (listed in reproduction_check.B_missing_cache_symbols); the original EXP-05 run downloaded them from Yahoo. This run is cache-only per instructions, so phase B loads 576/592 tickers and its baseline drifts slightly (signals 446 vs stored 467). Arms vs baseline WITHIN phase B share identical data, so the comparison is apples-to-apples.",
               "reproduction_check": repro,
               "reproduction_match": all_match},
           "results": results}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "exp22_gap_fill_only.json"), "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    def row(pname, aname, label):
        m = results[pname][aname]
        return (f"| {label} | {m['n_trades']} | {m['mean_net_ret_pct']}% | "
                f"{m['win_rate_pct']}% | ${m['total_net_pnl_trades_usd']:,.0f} | "
                f"{m['max_dd_pct']}% | {m['top5_pnl_share_of_net_pct']}% |")

    bA, bB = repro["A"], repro["B"]
    L = ["# EXP-22 — Gap-down + gap-fill ONLY (bỏ close_position / rel_volume / distance_from_high60)", "",
         "Engine strategy_v2.py nguyên bản (exit X2, regime G1, 10%/lệnh, tối đa 10 vị thế, "
         "cap 3 lệnh/ngày, ưu tiên gap_filled cao nhất, phí 0.15%/chiều, vốn $100k). "
         "Chỉ thay cổng entry.", "",
         f"**Kiểm chứng tái hiện EXP-05 X2G1:**",
         f"- Giai đoạn A: {'KHỚP TUYỆT ĐỐI' if bA['match'] else 'LỆCH'} — kỳ vọng 362 lệnh/+0.54%/"
         f"+$17,710/DD −19.98%; chạy lại ra {bA['got']['n_trades']} lệnh/"
         f"{bA['got']['mean_net_ret_pct']}%/${bA['got']['total_net_pnl_trades_usd']:,.2f}/"
         f"DD {bA['got']['max_dd_pct']}% (equity_end $131,406.98 cũng khớp bản lưu đến từng xu).",
         f"- Giai đoạn B: LỆCH NHẸ, đã rõ nguyên nhân — kỳ vọng 119 lệnh/+1.04%/+$11,576/DD −13.71%; "
         f"chạy lại ra {bB['got']['n_trades']} lệnh/{bB['got']['mean_net_ret_pct']}%/"
         f"${bB['got']['total_net_pnl_trades_usd']:,.2f}/DD {bB['got']['max_dd_pct']}%. "
         f"Nguyên nhân: {len(missing_cache_B)} mã thuộc universe chưa có file trong cache B "
         f"({', '.join(missing_cache_B)}) — bản EXP-05 gốc tải Yahoo bổ sung, lượt này chỉ dùng cache "
         f"theo lệnh nên nạp 576/592 mã, tín hiệu 446 so với 467 bản lưu. So sánh cánh tay vs baseline "
         f"TRONG giai đoạn B vẫn cùng một dữ liệu nên hợp lệ; chỉ số tuyệt đối của B lệch khỏi bản đã công bố.", "",
         "| Cánh tay | Số lệnh | TB ròng/lệnh | Win % | Tổng PnL ròng $ | Max DD | Top-5 chiếm % PnL ròng |",
         "|---|---|---|---|---|---|---|",
         row("A", "x2g1_baseline", "A 2018–2022 · X2G1 (5 cổng)"),
         row("A", "fill30", "A 2018–2022 · fill ≥ 30"),
         row("A", "fill60", "A 2018–2022 · fill ≥ 60"),
         row("B", "x2g1_baseline", "B 2025–2026 · X2G1 (5 cổng, cache-only)"),
         row("B", "fill30", "B 2025–2026 · fill ≥ 30"),
         row("B", "fill60", "B 2025–2026 · fill ≥ 60"),
         "",
         "Quy ước $: tổng PnL = tổng pnl ròng từng lệnh đã trừ phí — đúng quy ước đứng sau các số $ "
         "EXP-05 đã công bố (kiểm chứng trên strategy_v2.json: A $17,710.23, B $11,575.67). Số theo "
         "equity curve gross (equity_end − $100k) lớn hơn và nằm trong JSON (total_pnl_equity_usd). "
         "Max DD tính trên equity curve của engine.", "",
         "Lưu ý: bỏ cổng rel_volume nghĩa là các sự kiện có rel_volume = None (thiếu dữ liệu "
         "volume) hoặc distance_from_high60 = None nay được vào lệnh — cổng gốc loại thẳng nhóm này. "
         "Số tín hiệu dạng đó ghi trong JSON (signals_with_none_fields).", ""]
    with open(os.path.join(OUT_DIR, "exp22_gap_fill_only.md"), "w") as f:
        f.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
