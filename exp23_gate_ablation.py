#!/usr/bin/env python3
"""
EXP-23 — Ablation 3 cổng phụ của X2G1: CP / RV / D60 đóng góp gì?

Tiếp nối EXP-22 (chỉ gap + fill, bỏ cả 3 cổng): chạy lại TỪNG tổ hợp của
3 cổng đã bị bỏ, để xem cổng nào gánh việc kiểm soát drawdown / kỳ vọng:
  CP  : close_position >= 0.6
  RV  : rel_volume is not None and rel_volume <= 1.5
  D60 : distance_from_high60_pct is not None and distance_from_high60_pct <= -10.0

Thiết kế: tái dùng nguyên engine strategy_v2.py (import module, không sửa)
và nguyên wiring của exp22_gap_fill_only.py (run_combo: exit X2, regime G1,
sizing 10%/lệnh, tối đa 10 vị thế, cap 3 lệnh mới/ngày, ưu tiên gap_filled_pct
cao nhất, phí 0.15%/chiều, 2 giai đoạn A/B). 8 tổ hợp cổng × 2 ngưỡng fill
(30, 60) × 2 giai đoạn = 32 lượt chạy portfolio. Tổ hợp "không cổng nào" =
cánh tay EXP-22; tổ hợp "cả 3 cổng" + fill 30 = strat_signal gốc (X2G1) —
phải tái hiện đúng baseline EXP-22 (kiểm chứng sanity trong script).

Tối ưu tốc độ duy nhất: sim_outcome được tính 1 lần/sự kiện/giai đoạn rồi
dùng lại cho mọi tổ hợp (hàm thuần tuý theo (bars, event, variant) nên
kết quả số học không đổi so với cách EXP-22 tính lại từng lượt).

Chạy: .venv/bin/python exp23_gate_ablation.py   (chỉ dùng cache local)
Xuất: reports/exp23_gate_ablation.json + reports/exp23_gate_ablation.md
"""
import itertools, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strategy_v2 as S  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "reports")

# Baseline X2G1 mà lượt EXP-22 đã tái hiện (cache-only) — sanity check cho
# tổ hợp fill30 + cả 3 cổng ở script này.
EXPECTED_EXP22_BASELINE = {
    "A": {"n_trades": 362, "mean_net_ret_pct": 0.54,
          "total_net_pnl_trades_usd": 17710.23, "max_dd_pct": -19.98},
    "B": {"n_trades": 119, "mean_net_ret_pct": 0.84,
          "total_net_pnl_trades_usd": 9017.0, "max_dd_pct": -13.61},
}

GATES = {
    "CP": lambda ev: ev["close_position"] >= 0.6,
    "RV": lambda ev: (ev["rel_volume"] is not None
                      and ev["rel_volume"] <= 1.5),
    "D60": lambda ev: (ev["distance_from_high60_pct"] is not None
                       and ev["distance_from_high60_pct"] <= -10.0),
}
GATE_ORDER = ["CP", "RV", "D60"]


def combo_name(gates):
    return "+".join(gates) if gates else "none"


def make_signal(threshold, gates):
    gate_fns = [GATES[g] for g in gates]

    def f(ev):
        if not (-10.0 <= ev["gap_pct"] <= -3.0
                and ev["gap_filled_pct"] >= threshold):
            return False
        return all(gf(ev) for gf in gate_fns)
    return f


def prepare_phase(phase):
    """Lọc về hợp tập lớn nhất (gap band + fill>=30 + đủ phiên forward) và
    tính trước outcome X2 cho từng sự kiện — mọi tổ hợp đều là tập con."""
    base = [ev for ev in phase["events"]
            if -10.0 <= ev["gap_pct"] <= -3.0
            and ev["gap_filled_pct"] >= 30.0
            and ev["n_forward"] >= phase["min_fwd"]]
    for ev in base:
        ev2 = dict(ev)
        ev2["_outcome"] = S.sim_outcome(phase["bars"][ev["symbol"]], ev, "X2")
        yield ev2


def run_combo(phase, prepared, signal_fn):
    """Mirror run_combo() của exp22_gap_fill_only.py (X2 + G1, cap 3),
    chỉ khác: outcome lấy từ bản đã tính trước trong prepare_phase."""
    sigs = [dict(ev) for ev in prepared if signal_fn(ev)]
    blocked = phase["blocked"]
    trades, curve, open_left = S.run_portfolio(
        sigs, phase["bars"], phase["calendar"], blocked, 3)
    m = S.combo_metrics(trades, curve, phase["eval_start"],
                        phase["eval_end"], phase["years"])
    pnls = sorted((t["pnl"] for t in trades), reverse=True)
    total_pnl = sum(t["pnl"] for t in trades)
    m["total_net_pnl_trades_usd"] = round(total_pnl, 2)
    m["top5_pnl_share_of_net_pct"] = (round(100.0 * sum(pnls[:5]) / total_pnl, 1)
                                      if total_pnl else None)
    m["total_pnl_equity_usd"] = round(m["equity_end"] - S.INIT_EQUITY, 2)
    m["open_positions_left"] = open_left
    m["n_signals"] = len(sigs)
    return m


def main():
    print("=== Nạp giai đoạn A (cache 2018-2022) ===", file=sys.stderr, flush=True)
    phA = S.load_phase_A(True)
    print(f"  {len(phA['bars'])} mã, {len(phA['events'])} sự kiện", file=sys.stderr, flush=True)
    print("=== Nạp giai đoạn B (cache 2025-2026, skip download) ===", file=sys.stderr, flush=True)
    phB = S.load_phase_B(True)
    print(f"  {len(phB['bars'])} mã, {len(phB['events'])} sự kiện", file=sys.stderr, flush=True)
    uni = S.load_universe_symbols()
    missing_cache_B = [s for s in uni
                       if not os.path.exists(os.path.join(S.CACHE_B, f"{s}.json"))]
    print(f"  universe={len(uni)}, thiếu cache B: {len(missing_cache_B)} {missing_cache_B}",
          file=sys.stderr, flush=True)

    phases = {"A": phA, "B": phB}
    combos = []
    for r in range(0, 4):
        for gates in itertools.combinations(GATE_ORDER, r):
            combos.append(gates)
    # thứ tự trình bày: none -> đơn cổng -> cặp -> cả ba
    combos.sort(key=lambda g: (len(g), combo_name(g)))

    results = {}
    for pname, phase in phases.items():
        print(f"--- Giai đoạn {pname}: tính trước outcome ---",
              file=sys.stderr, flush=True)
        prepared = list(prepare_phase(phase))
        print(f"  hợp tập sự kiện: {len(prepared)}", file=sys.stderr, flush=True)
        results[pname] = {}
        for thr in (30.0, 60.0):
            tkey = f"fill{int(thr)}"
            results[pname][tkey] = {}
            for gates in combos:
                cname = combo_name(gates)
                m = run_combo(phase, prepared, make_signal(thr, gates))
                results[pname][tkey][cname] = m
                print(f"  [{pname}/{tkey}/{cname}] signals={m['n_signals']} "
                      f"n={m['n_trades']} win={m['win_rate_pct']}% "
                      f"exp={m['mean_net_ret_pct']}% "
                      f"PnL=${m['total_net_pnl_trades_usd']:,.0f} "
                      f"maxDD={m['max_dd_pct']}% top5={m['top5_pnl_share_of_net_pct']}%",
                      file=sys.stderr, flush=True)

    # ---- sanity: kiểm tra tương đương tín hiệu với strat_signal gốc ----
    all_events = phA["events"] + phB["events"]
    sig_all3_fill30 = make_signal(30.0, tuple(GATE_ORDER))
    equiv = all(sig_all3_fill30(ev) == S.strat_signal(ev) for ev in all_events)
    # ---- sanity: số portfolio của fill30 + cả 3 cổng vs baseline EXP-22 ----
    sanity = {"signal_equivalent_to_strat_signal": equiv}
    for pname in ("A", "B"):
        got = results[pname]["fill30"]["CP+RV+D60"]
        exp = EXPECTED_EXP22_BASELINE[pname]
        sanity[pname] = {
            "expected_exp22_baseline": exp,
            "got": {"n_trades": got["n_trades"],
                    "mean_net_ret_pct": got["mean_net_ret_pct"],
                    "total_net_pnl_trades_usd": got["total_net_pnl_trades_usd"],
                    "max_dd_pct": got["max_dd_pct"]},
            "match": (got["n_trades"] == exp["n_trades"]
                      and got["mean_net_ret_pct"] == exp["mean_net_ret_pct"]
                      and abs(got["total_net_pnl_trades_usd"]
                              - exp["total_net_pnl_trades_usd"]) < 2.0
                      and got["max_dd_pct"] == exp["max_dd_pct"])}
    sanity_ok = equiv and all(sanity[p]["match"] for p in ("A", "B"))
    print(f"SANITY CHECK: {'MATCH' if sanity_ok else 'MISMATCH'} — {sanity}",
          file=sys.stderr, flush=True)

    out = {"meta": {
               "experiment": "EXP-23 gate ablation of X2G1: CP / RV / D60 added back one at a time and in combination on top of gap+fill (EXP-22)",
               "engine": "strategy_v2.py imported unmodified; wiring mirrored from exp22_gap_fill_only.py (exit X2; regime G1; sizing 10%/trade; max 10 positions; daily cap 3; priority gap_filled_pct desc; fee 0.15%/side; init equity $100,000)",
               "gates": {"CP": "close_position >= 0.6",
                         "RV": "rel_volume is not None and rel_volume <= 1.5",
                         "D60": "distance_from_high60_pct is not None and distance_from_high60_pct <= -10.0"},
               "design": "8 gate combinations x 2 fill thresholds (30, 60) x 2 phases = 32 portfolio runs; 'none' = EXP-22 arms; 'CP+RV+D60' at fill30 = original strat_signal (X2G1)",
               "phases": {"A": "events 2018-01-01..2022-12-31, cache data_cache_2018_2022",
                          "B": "events 2025-10-30..2026-10-29, cache data_cache_2025_2026, only events with >=20 forward sessions"},
               "pnl_convention": "total_net_pnl_trades_usd = sum of per-trade pnl net of fees (EXP-05 published convention); top5 share uses that sum as denominator (can exceed 100%); max DD from the engine equity curve",
               "phaseB_cache_gap": "16 universe symbols have no file in data_cache_2025_2026; cache-only per instructions — same data as EXP-22, so all comparisons vs the EXP-22 cache-only baseline are apples-to-apples; phase B absolutes sit below the originally published EXP-05 numbers",
               "B_missing_cache_symbols": missing_cache_B,
               "sanity_check": sanity,
               "sanity_ok": sanity_ok},
           "results": results}
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "exp23_gate_ablation.json"), "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    def row(pname, tkey, cname, label):
        m = results[pname][tkey][cname]
        return (f"| {label} | {m['n_trades']} | {m['mean_net_ret_pct']}% | "
                f"{m['win_rate_pct']}% | ${m['total_net_pnl_trades_usd']:,.0f} | "
                f"{m['max_dd_pct']}% | {m['top5_pnl_share_of_net_pct']}% |")

    sA, sB = sanity["A"], sanity["B"]
    L = ["# EXP-23 — Ablation 3 cổng phụ của X2G1 (CP / RV / D60 cộng lại từng cổng một)", "",
         "Engine strategy_v2.py nguyên bản + wiring của EXP-22 (exit X2, regime G1, 10%/lệnh, "
         "tối đa 10 vị thế, cap 3 lệnh/ngày, ưu tiên gap_filled cao nhất, phí 0.15%/chiều, vốn $100k). "
         "Cổng: CP = close_position ≥ 0.6 · RV = rel_volume ≤ 1.5 · D60 = cách đỉnh 60 phiên ≤ −10%. "
         "8 tổ hợp × 2 ngưỡng fill × 2 giai đoạn = 32 lượt.", "",
         "**Sanity check (fill30 + cả 3 cổng = strat_signal gốc, đối chiếu baseline EXP-22):**",
         f"- Tương đương tín hiệu với strat_signal trên mọi sự kiện: {equiv}.",
         f"- Giai đoạn A: {'KHỚP' if sA['match'] else 'LỆCH'} — kỳ vọng 362 lệnh/+0.54%/"
         f"+$17,710.23/DD −19.98%; ra {sA['got']['n_trades']} lệnh/{sA['got']['mean_net_ret_pct']}%/"
         f"${sA['got']['total_net_pnl_trades_usd']:,.2f}/DD {sA['got']['max_dd_pct']}%.",
         f"- Giai đoạn B (cache-only): {'KHỚP' if sB['match'] else 'LỆCH'} — kỳ vọng 119 lệnh/+0.84%/"
         f"+$9,017/DD −13.61%; ra {sB['got']['n_trades']} lệnh/{sB['got']['mean_net_ret_pct']}%/"
         f"${sB['got']['total_net_pnl_trades_usd']:,.2f}/DD {sB['got']['max_dd_pct']}%.", "",
         "| Lượt | Số lệnh | TB ròng/lệnh | Win % | Tổng PnL ròng $ | Max DD | Top-5 chiếm % PnL ròng |",
         "|---|---|---|---|---|---|---|"]
    for pname, plabel in (("A", "A 2018–2022"), ("B", "B 2025–2026")):
        for tkey in ("fill30", "fill60"):
            for gates in combos:
                cname = combo_name(gates)
                L.append(row(pname, tkey, cname,
                             f"{plabel} · {tkey} · {cname}"))
    L += ["",
          "Quy ước $: tổng PnL = tổng pnl ròng từng lệnh đã trừ phí (quy ước EXP-05). "
          "Max DD trên equity curve của engine. Giai đoạn B cache-only như EXP-22 "
          f"({len(missing_cache_B)} mã thiếu file cache: {', '.join(missing_cache_B)}) — "
          "so sánh trong B hợp lệ, số tuyệt đối thấp hơn bản EXP-05 gốc tải Yahoo.", ""]
    with open(os.path.join(OUT_DIR, "exp23_gate_ablation.md"), "w") as f:
        f.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
