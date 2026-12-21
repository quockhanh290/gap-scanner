# Backtest: Breadth rửa cực đoan → lợi nhuận chỉ số tiếp theo
Chạy 2026-10-30. Script: `breadth_backtest.py` · Data: `breadth_backtest.json`
Câu hỏi: ngày mà ≥10% vũ trụ (top-600) gap-down ≤ −3% lúc mở cửa ("ngày rửa cực đoan") thì SPY 1/3/5/10 phiên sau có bật lại tốt hơn ngày thường không?
Hôm nay 2026-10-30: 94/593 = 15,9% → thuộc nhóm EXTREME.

## Kết quả chính (SPY, close-to-close từ ngày sự kiện)

### 2025–2026 (397 ngày, EXTREME n=17)
| Nhóm | fwd1 | fwd5 | fwd10 |
|---|---|---|---|
| EXTREME ≥10% | **−0,44%** (win 35%) | +1,24% (win 65%) | +1,43% (win 62%) |
| HIGH 5–10% | +0,14% | +0,57% | +1,27% |
| Mọi ngày | +0,08% | +0,51% | +0,99% |

### 2018–2022 (1.550 ngày, EXTREME n=48)
| Nhóm | fwd1 | fwd5 | fwd10 |
|---|---|---|---|
| EXTREME ≥10% | +0,21% (win 58%) | **−0,28%** (med +0,60%, win 60%) | −0,53% (med +1,53%) |
| HIGH 5–10% | +0,08% | +1,00% | +1,35% |
| Mọi ngày | +0,05% | +0,24% | +0,47% |

## Nhóm chứng (chỉ xét ngày SPY giảm ≥1%)
- 2025–26: giảm + breadth <10% → fwd5 **+1,49%**; giảm + breadth EXTREME → fwd5 +0,85%, fwd1 −0,46%.
- 2018–22: giảm + breadth <10% → fwd5 +0,47%; giảm + breadth EXTREME → fwd5 **−0,57%**.
→ Breadth cực đoan KHÔNG cộng thêm lực bật so với một ngày chỉ số giảm thường — nếu có, nó báo còn bán tiếp trước.

## Vì sao mean của EXTREME tệ ở 2018–22: cụm sụp đổ
Ngày EXTREME đi thành cụm trong khủng hoảng thật: 24/02→18/03/2020 có ~12 ngày EXTREME, fwd5 của các ngày đầu cụm: −4,1%, −18,0%, −9,5%, −12,5%... Median vẫn dương (kiểu hình thường là bật nhẹ) nhưng đuôi trái huỷ mean. Tín hiệu "cực đoan" không phân biệt được *bán tháo một lần* với *khủng hoảng hệ thống* ngay trong ngày nó xảy ra.

## Kết luận
- Giả thuyết dạng đơn giản ("ngày rửa cực đoan → mua chỉ số, sắp bật") **KHÔNG đứng vững**: fwd1 phẳng/âm ở cả hai thời kỳ; fwd5 chỉ đẹp ở 2025–26, âm ở 2018–22.
- Điểm sáng duy nhất nhất quán: nhóm HIGH 5–10% (rửa vừa) bật tốt hơn EXTREME ở cả hai thời kỳ.
- Hướng tinh chỉnh chưa test: tách ngày EXTREME *đơn độc* (10 phiên trước không có ngày cực đoan nào) vs EXTREME *trong cụm* — khả năng cao đơn độc mới là tín hiệu bật thật.

## Phụ lục (chạy cùng ngày): EXTREME đơn độc vs trong cụm — `breadth_isolated.py`
Phân loại nhân quả, chỉ dùng 10 phiên trước:
- **ĐƠN ĐỘC** (n=10 ở 2025–26; n=20 ở 2018–22): fwd1 −0,71%/−0,15% (win 30%/50%); fwd5 +0,52%/+0,28%; fwd10 +1,26%/+0,10% → **ngang baseline mọi ngày, không có edge**. Ngày 30/10/2026 thuộc nhóm này.
- **TRONG CỤM** (n=7; n=28): fwd5 mean +2,25% (2025–26) vs −0,68% (2018–22), nhưng median dương cả hai (+0,71%/+0,91%), fwd10 median +2,86%/+2,40% → cụm càng sâu median càng tốt, mean phụ thuộc cụm là correction hay khủng hoảng.
- **Kết luận phụ lục:** giả thuyết "đơn độc mới là đáy" cũng sai — đơn độc là nhóm *yếu nhất* cho kỳ vọng bật ngay. Breadth giữ vai trò thước đo stress/regime, không phải tín hiệu mua. (Ghi sổ: EXP-08 trong EXPERIMENTS.md.)
- Bias: vũ trụ là top-600 hiện tại áp ngược về quá khứ (survivorship) — breadth là tỷ lệ nên ảnh hưởng thứ cấp, kết quả mang tính chỉ dấu.
