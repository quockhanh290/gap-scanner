# EXP-22 — Gap-down + gap-fill ONLY (bỏ close_position / rel_volume / distance_from_high60)

Engine strategy_v2.py nguyên bản (exit X2, regime G1, 10%/lệnh, tối đa 10 vị thế, cap 3 lệnh/ngày, ưu tiên gap_filled cao nhất, phí 0.15%/chiều, vốn $100k). Chỉ thay cổng entry.

**Kiểm chứng tái hiện EXP-05 X2G1:**
- Giai đoạn A: KHỚP TUYỆT ĐỐI — kỳ vọng 362 lệnh/+0.54%/+$17,710/DD −19.98%; chạy lại ra 362 lệnh/0.54%/$17,710.23/DD -19.98% (equity_end $131,406.98 cũng khớp bản lưu đến từng xu).
- Giai đoạn B: LỆCH NHẸ, đã rõ nguyên nhân — kỳ vọng 119 lệnh/+1.04%/+$11,576/DD −13.71%; chạy lại ra 119 lệnh/0.84%/$9,017.43/DD -13.61%. Nguyên nhân: 16 mã thuộc universe chưa có file trong cache B (VYLR, OXY.WS, FWONA, INSM, OMC, RGLD, LPLA, VTRS, SW, THC, U, XYL, LUV, ONON, BBY, EFX) — bản EXP-05 gốc tải Yahoo bổ sung, lượt này chỉ dùng cache theo lệnh nên nạp 576/592 mã, tín hiệu 446 so với 467 bản lưu. So sánh cánh tay vs baseline TRONG giai đoạn B vẫn cùng một dữ liệu nên hợp lệ; chỉ số tuyệt đối của B lệch khỏi bản đã công bố.

| Cánh tay | Số lệnh | TB ròng/lệnh | Win % | Tổng PnL ròng $ | Max DD | Top-5 chiếm % PnL ròng |
|---|---|---|---|---|---|---|
| A 2018–2022 · X2G1 (5 cổng) | 362 | 0.54% | 51.7% | $17,710 | -19.98% | 116.9% |
| A 2018–2022 · fill ≥ 30 | 630 | 0.28% | 53.5% | $10,923 | -32.29% | 215.7% |
| A 2018–2022 · fill ≥ 60 | 536 | 0.72% | 54.3% | $40,308 | -25.27% | 66.8% |
| B 2025–2026 · X2G1 (5 cổng, cache-only) | 119 | 0.84% | 47.1% | $9,017 | -13.61% | 155.2% |
| B 2025–2026 · fill ≥ 30 | 143 | 1.05% | 51.0% | $15,062 | -11.96% | 112.9% |
| B 2025–2026 · fill ≥ 60 | 139 | 0.46% | 45.3% | $5,638 | -10.96% | 296.8% |

Quy ước $: tổng PnL = tổng pnl ròng từng lệnh đã trừ phí — đúng quy ước đứng sau các số $ EXP-05 đã công bố (kiểm chứng trên strategy_v2.json: A $17,710.23, B $11,575.67). Số theo equity curve gross (equity_end − $100k) lớn hơn và nằm trong JSON (total_pnl_equity_usd). Max DD tính trên equity curve của engine.

Lưu ý: bỏ cổng rel_volume nghĩa là các sự kiện có rel_volume = None (thiếu dữ liệu volume) hoặc distance_from_high60 = None nay được vào lệnh — cổng gốc loại thẳng nhóm này. Số tín hiệu dạng đó ghi trong JSON (signals_with_none_fields).
