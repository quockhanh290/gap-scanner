# Strategy V2 — sửa EXIT + REGIME + SIZING (ENTRY đóng băng)

## Thiết kế (khai trước, grid nhỏ — tránh overfit)

- **ENTRY đóng băng** (y hệt V1): gap ∈ [−10%,−3%], lấp gap trong phiên ≥30%, close_position ≥0.6, rel_volume ≤1.5, cách đỉnh 60 phiên ≤ −10%; mua tại close ngày gap; phí 0.15%/chiều.
- **EXIT:** X0 = V1 gốc (hồi về prev close / T+20 / stop −12%) · X1 = thả chạy tới T+20 hoặc stop −12% · X2 = chốt 50% khi hồi về prev close, 50% còn lại thả tới T+20/stop −12% · X3 = thả chạy + stop −20%.
- **REGIME:** G0 = không lọc · G1 = chặn mở lệnh mới khi SPY < MA200 và ret20 của SPY < −8%.
- **SIZING:** 10% equity/lệnh, tối đa 10 vị thế, 1 vị thế/mã, ưu tiên gap_filled cao nhất, cap 3 lệnh mới/ngày — riêng X0G0 không cap ngày để tái hiện V1.
- Equity curve giữ quy ước V1: gross (phí chỉ trừ vào return thống kê từng lệnh) — để mốc V1 đối chiếu được tuyệt đối; expectancy/lệnh là số ĐÃ trừ phí.
- Giai đoạn A 2018–2022: 558 mã có data, 12557 sự kiện gap, 1611 tín hiệu đạt chuẩn, 71 ngày SPY bị G1 chặn trong cửa sổ data.
- Giai đoạn B 2025–2026: 592 mã có data, 3497 sự kiện gap (2025-10-30→2026-10-29), 467 tín hiệu còn đủ 20 phiên forward, 5 ngày bị G1 chặn.
- ⚠️ Survivorship bias: universe là top 600 cap hiện tại (2026) cho CẢ 2 giai đoạn — số lạc quan hơn thực tế, đặc biệt ở 2018–2022.

## Kiểm chứng tái hiện V1 (X0+G0, giai đoạn A)

- V1 gốc (báo cáo 2018–2022): 789 lệnh, win 66.3%, expectancy ròng −0.14%/lệnh, equity $107,937 (+7.94%), CAGR 1.54%, max DD −32.69%.
- V2 chạy lại X0G0: 789 lệnh, win 66.3%, expectancy -0.14%/lệnh, equity $107,937 (7.94%), CAGR 1.54%, max DD -32.68%.

## Kết quả grid

### Giai đoạn A — 2018–2022

| Combo | Số lệnh | Win rate | Expectancy ròng/lệnh | Median/lệnh | Equity cuối | CAGR | Max DD |
|---|---|---|---|---|---|---|---|
| X0+G0 | 789 | 66.3% | -0.14% | 1.37% | $107,937 | 1.54% | -32.68% |
| X0+G1 | 435 | 67.8% | 0.16% | 1.37% | $120,923 | 3.88% | -12.23% |
| X1+G0 | 406 | 45.3% | 0.79% | -2.24% | $125,119 | 4.59% | -39.4% |
| X1+G1 | 362 | 47.2% | 0.96% | -1.27% | $147,615 | 8.12% | -36.35% |
| X2+G0 | 406 | 49.8% | 0.5% | -0.11% | $129,717 | 5.35% | -27.67% |
| X2+G1 | 362 | 51.7% | 0.54% | 0.44% | $131,407 | 5.62% | -19.98% |
| X3+G0 | 374 | 51.9% | 0.73% | 0.39% | $116,333 | 3.08% | -46.68% |
| X3+G1 | 343 | 53.1% | 1.39% | 1.12% | $146,343 | 7.93% | -45.63% |

Benchmark SPY mua-giữ 2018–2022: total 42.29%, CAGR 7.32%, max DD -34.1%.

### Giai đoạn B — 2025–2026

| Combo | Số lệnh | Win rate | Expectancy ròng/lệnh | Median/lệnh | Equity cuối | CAGR | Max DD |
|---|---|---|---|---|---|---|---|
| X0+G0 | 248 | 65.3% | -0.05% | 1.67% | $104,181 | 4.2% | -19.6% |
| X0+G1 | 179 | 64.2% | -0.25% | 1.67% | $99,910 | -0.09% | -13.45% |
| X1+G0 | 119 | 39.5% | 1.67% | -3.88% | $122,629 | 22.72% | -21.29% |
| X1+G1 | 119 | 39.5% | 1.67% | -3.88% | $122,629 | 22.72% | -21.29% |
| X2+G0 | 119 | 47.9% | 1.04% | -1.0% | $115,302 | 15.36% | -13.71% |
| X2+G1 | 119 | 47.9% | 1.04% | -1.0% | $115,302 | 15.36% | -13.71% |
| X3+G0 | 102 | 52.0% | 4.09% | 0.25% | $145,042 | 45.23% | -20.08% |
| X3+G1 | 102 | 52.0% | 4.09% | 0.25% | $145,042 | 45.23% | -20.08% |

Benchmark SPY mua-giữ 2025–2026 (2025-10-30→2026-10-29): total 13.17%, CAGR 13.22%, max DD -9.13%.

## Theo năm — mốc V1 (X0G0) và các combo

#### A · X0G0 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 81 | -1.99% | 0.38% | $100,000 | $85,767 | -14.23% |
| 2019 | 48 | -0.65% | 1.37% | $85,767 | $85,097 | -0.78% |
| 2020 | 260 | 0.21% | 1.3% | $85,097 | $92,822 | 9.08% |
| 2021 | 144 | -0.07% | 1.76% | $92,822 | $96,132 | 3.57% |
| 2022 | 256 | 0.14% | 1.44% | $96,132 | $107,937 | 12.28% |

#### A · X0G1 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 46 | -1.96% | 0.57% | $100,000 | $92,300 | -7.7% |
| 2019 | 35 | 0.18% | 1.88% | $92,300 | $93,900 | 1.73% |
| 2020 | 110 | 0.78% | 1.52% | $93,900 | $103,360 | 10.07% |
| 2021 | 83 | 0.31% | 1.43% | $103,360 | $109,107 | 5.56% |
| 2022 | 161 | 0.26% | 1.38% | $109,107 | $120,923 | 10.83% |

#### A · X1G0 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 48 | -2.91% | -6.46% | $100,000 | $83,054 | -16.95% |
| 2019 | 34 | 5.88% | 3.03% | $83,054 | $106,185 | 27.85% |
| 2020 | 121 | 1.94% | -3.1% | $106,185 | $118,631 | 11.72% |
| 2021 | 79 | 0.41% | -0.95% | $118,631 | $135,002 | 13.8% |
| 2022 | 124 | -0.06% | -4.64% | $135,002 | $125,119 | -7.32% |

#### A · X1G1 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 44 | -4.34% | -6.07% | $100,000 | $81,120 | -18.88% |
| 2019 | 35 | 3.7% | 2.21% | $81,120 | $94,395 | 16.36% |
| 2020 | 86 | 4.87% | 4.5% | $94,395 | $135,130 | 43.15% |
| 2021 | 79 | 0.41% | -0.95% | $135,130 | $153,779 | 13.8% |
| 2022 | 118 | -0.37% | -4.64% | $153,779 | $147,615 | -4.01% |

#### A · X2G0 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 48 | -1.86% | -2.99% | $100,000 | $89,602 | -10.4% |
| 2019 | 34 | 3.68% | 2.62% | $89,602 | $104,757 | 16.91% |
| 2020 | 121 | 0.93% | -0.21% | $104,757 | $113,621 | 8.46% |
| 2021 | 79 | 0.29% | 0.3% | $113,621 | $124,643 | 9.7% |
| 2022 | 124 | 0.26% | -1.06% | $124,643 | $129,717 | 4.07% |

#### A · X2G1 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 44 | -2.77% | -1.75% | $100,000 | $87,993 | -12.01% |
| 2019 | 35 | 1.94% | 1.66% | $87,993 | $95,847 | 8.93% |
| 2020 | 86 | 2.85% | 2.77% | $95,847 | $119,450 | 24.63% |
| 2021 | 79 | 0.29% | 0.3% | $119,450 | $131,037 | 9.7% |
| 2022 | 118 | -0.15% | -1.36% | $131,037 | $131,407 | 0.28% |

#### A · X3G0 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 45 | -2.26% | 0.07% | $100,000 | $85,456 | -14.54% |
| 2019 | 34 | 5.75% | 3.03% | $85,456 | $108,797 | 27.31% |
| 2020 | 108 | 1.59% | 1.3% | $108,797 | $119,916 | 10.22% |
| 2021 | 75 | 0.19% | 0.05% | $119,916 | $134,984 | 12.57% |
| 2022 | 112 | -0.07% | -0.59% | $134,984 | $116,333 | -13.82% |

#### A · X3G1 theo năm

| Năm | Số lệnh | Return ròng TB/lệnh | Median | Equity đầu | Equity cuối | Return equity năm |
|---|---|---|---|---|---|---|
| 2018 | 41 | -3.32% | -1.79% | $100,000 | $85,402 | -14.6% |
| 2019 | 35 | 3.58% | 2.21% | $85,402 | $98,960 | 15.88% |
| 2020 | 81 | 5.23% | 6.01% | $98,960 | $145,774 | 47.31% |
| 2021 | 75 | 0.19% | 0.05% | $145,774 | $164,091 | 12.57% |
| 2022 | 111 | 0.45% | -0.8% | $164,091 | $146,343 | -10.82% |

## Đối chiếu tiêu chí 'sống' (khai trước)

Một biến thể được coi là SỐNG nếu: (1) expectancy ròng/lệnh > 0 ở CẢ 2 giai đoạn; (2) độ sâu max DD 2018–2022 nhỏ hơn X0G0 rõ rệt (vận hành hoá: |DD| bé hơn ≥3 điểm %); (3) CAGR 2018–2022 không thua SPY quá xa (vận hành hoá: ≥ CAGR SPY − 4 điểm %).

| Combo | Exp>0 cả 2 giai đoạn | MaxDD A < X0G0 ≥3đ | CAGR A ≥ SPY−4đ | Đạt |
|---|---|---|---|---|
| X0G1 | ✗ | ✓ | ✓ | không |
| X1G0 | ✓ | ✗ | ✓ | không |
| X1G1 | ✓ | ✗ | ✓ | không |
| X2G0 | ✓ | ✓ | ✓ | **SỐNG** |
| X2G1 | ✓ | ✓ | ✓ | **SỐNG** |
| X3G0 | ✓ | ✗ | ✗ | không |
| X3G1 | ✓ | ✗ | ✓ | không |

- Combo đạt cả 3 tiêu chí: X2G0, X2G1; biến thể được chọn (maximin expectancy 2 giai đoạn): **X2G1**.
  (Lưu ý kỹ thuật: bản chạy đầu tiên dùng nhầm dấu bất đẳng thức cho tiêu chí max DD — DD là
  số âm, "nhỏ hơn" phải hiểu theo độ sâu. Đã sửa và chạy lại toàn bộ; mọi con số trong báo cáo
  này là bản đã sửa. Kiểm chứng X0G0 vẫn khớp V1 tuyệt đối sau khi sửa.)

## Phân tích — biến thể nào sửa được bệnh gì

### Bệnh 1: bất đối xứng ở exit (V1 chặn lãi tại prev close, stop −12%)
Thả chạy sửa được expectancy ở MỌI biến thể thả — xác nhận chẩn đoán của V1: X1 +0.79/+1.67,
X2 +0.50/+1.04, X3 +0.73/+4.09 (%/lệnh, A/B). Nhưng cái giá phải trả rất khác nhau:

- **X1 (thả hết, stop −12%):** win rate sập 66% → 45% (A), median/lệnh −2.24% — expectancy
  sống nhờ đuôi phải (2019: +5.88%/lệnh; 2020 bản G1: +4.87%/lệnh). Đổi lại max DD A −39.4%
  (G0) / −36.4% (G1): TỆ hơn V1 (−32.7%) và tệ hơn cả SPY (−34.1%). Vị thế giữ đủ 20 phiên
  xuyên qua nhịp rơi tiếp sau gap (theo characteristics: sau gap giá còn rơi thêm TB ~8–11%
  trong 10 phiên), stop −12% bị quét theo cụm. → Sửa được expectancy, KHÔNG sửa được drawdown.
- **X3 (thả + stop −20%):** expectancy cao nhất ở B (+4.09%) và CAGR A bản G1 7.93% > SPY
  7.32% — nhưng max DD A −46.7%/−45.6%, sâu nhất grid. Stop −20% gần như không bảo vệ vốn
  trong bear (2018 −14.5%, 2022 −13.8%/−10.8%). Số đẹp của X3 dồn vào nhịp bật COVID
  (2020 bản G1: equity +47.3% trong năm) — thắng nhờ đúng một regime, không bền. → Loại.
- **X2 (chốt nửa / thả nửa):** expectancy dương cả 2 giai đoạn, win ~50%, median ≈ 0 — và là
  họ biến thể DUY NHẤT giữ max DD dưới V1: −27.7% (G0) / −20.0% (G1) ở A. Chốt 50% tại
  prev close giữ phần "lãi chắc" của V1; 50% thả chạy hứng đuôi phải. → Sửa được CẢ
  expectancy lẫn drawdown, ở mức vừa phải cả hai.

### Bệnh 2: regime bear 2018 (G1 chặn gia tốc bear)
- **Trên X0, G1 cứu rõ nhất:** equity 2018 −14.23% → −7.70% (bớt ~46% thiệt hại năm), lệnh
  2018 giảm 81 → 46, lệnh dính stop cả kỳ 138 → 64, max DD toàn kỳ −32.7% → −12.2%. Nhưng
  expectancy 2018/lệnh gần như không đổi (−1.99% → −1.96%): G1 không làm từng lệnh trong
  bear tốt hơn — nó CHẶN bớt lệnh khi bear đã tăng tốc (điều kiện SPY < MA200 và ret20 < −8%
  chỉ bật sau khi rơi đã sâu; lệnh mở trước mốc đó vẫn lỗ) và giảm mật độ vị thế chồng chéo.
- **Trên X2:** G1 cải thiện max DD toàn kỳ −27.7% → −20.0%, expectancy A 0.50 → 0.54, CAGR
  5.35 → 5.62. Riêng năm 2018 lại hơi tệ hơn (−10.4% → −12.0%, n nhỏ 48 → 44 — nhiễu).
  Đọc đúng: G1 là công cụ giảm drawdown toàn cục, không phải thuốc chữa riêng năm 2018.
- **Trên X1/X3:** G1 nâng expectancy/CAGR (X1: 0.79 → 0.96, CAGR 4.59 → 8.12; X3: 0.73 → 1.39,
  CAGR 3.08 → 7.93) nhờ cắt lệnh mở vào nhịp bear tăng tốc 2022, nhưng max DD vẫn −36%/−46%:
  drawdown của họ này sinh ra từ việc GIỮ vị thế xuyên rơi — thứ mà G1 (chỉ chặn lệnh mới)
  không chữa được.
- **Giai đoạn B:** G1 gần như no-op (chỉ 5 ngày bị chặn trong cả năm bull; X1/X2/X3 không
  đổi số nào so với G0) — đúng kỳ vọng, không phải lỗi.

### Ghi chú về sizing
Mọi combo V2 (trừ mốc đối chiếu) đều chạy kèm cap 3 lệnh mới/ngày, nên hiệu ứng cap không
tách riêng được khỏi G1 trong grid này (X0G1 khác X0G0 ở cả hai). Số lệnh của họ thả chạy
(406 ở A so với 789 của X0) giảm chủ yếu vì vị thế giữ tới 20 phiên làm nghẽn 10 slot —
đây là hệ quả của exit, không phải của cap ngày.

### Phí và đường cong equity (đọc kỹ trước khi tin CAGR)
Equity curve theo quy ước V1 là GROSS; expectancy/lệnh mới là số đã trừ phí. Trừ phí thật
(0.15%/chiều × tổng vốn đã quay vòng) vào equity cuối:
- X2G1 A: $131,407 → ~$118,916 (CAGR ~3.53% thay vì 5.62%) — vẫn dương và vẫn trong ngưỡng
  "SPY − 4 điểm %" nhưng sát biên (SPY 7.32%).
- X2G1 B: $115,302 → ~$111,576 (+11.6% thay vì +15.36%) — sau phí thì THUA nhẹ SPY (+13.17%)
  ở giai đoạn B.
- Đối chiếu: X0G0 (V1) A: $107,937 → ~$86,200 sau phí — tức V1 trên cơ sở equity thực ra
  ÂM sau phí; đây là lý do expectancy ròng/lệnh (đã trừ phí) là thước đo chính của phán quyết.

## Phán quyết cuối

**Đạt tiêu chí "sống": X2G0 và X2G1. Biến thể được chọn: X2 + G1** (maximin expectancy
0.54 vs 0.50 của X2G0, kèm max DD thấp hơn hẳn −20.0% vs −27.7%).

Luật đầy đủ của biến thể được chọn:
- **Entry (đóng băng):** sự kiện gap ≤ −3%, close ngày gap ≥ $10, gap ∈ [−10%,−3%],
  gap_filled_pct ≥ 30%, close_position ≥ 0.6, rel_volume ≤ 1.5, distance_from_high60 ≤ −10%;
  mua tại close ngày gap.
- **Exit X2:** phiên đầu tiên close ≥ prev close → bán 50% tại close đó; 50% còn lại giữ tới
  close T+20; stop −12% cho toàn bộ phần còn nắm (low ≤ entry×0.88 → thoát tại
  min(open phiên đó, entry×0.88); stop kích trước khi chạm đích thì thoát toàn bộ).
- **Regime G1:** không mở lệnh mới vào ngày SPY close < MA200(SPY) và return 20 phiên của
  SPY < −8%; vị thế đang mở giữ nguyên luật thoát.
- **Sizing:** vốn 100.000; 10% equity/lệnh; tối đa 10 vị thế đồng thời; 1 vị thế/mã;
  tối đa 3 lệnh mới/ngày; thừa tín hiệu ưu tiên gap_filled_pct cao nhất. Phí 0.15%/chiều.

Số của X2G1 — A 2018–2022: 362 lệnh, win 51.7%, expectancy +0.54%/lệnh (đã trừ phí),
equity $131,407 gross (CAGR 5.62%, max DD −19.98%); sau phí ~$118,916 (CAGR ~3.53%).
B 2025–2026: 119 lệnh, win 47.9%, expectancy +1.04%/lệnh, equity $115,302 gross
(CAGR 15.36% vs SPY 13.22%, max DD −13.71%); sau phí ~$111,576 (+11.6%, thua nhẹ SPY).

**Cảnh báo overfit & giới hạn (bắt buộc đọc kèm phán quyết):**
1. Grid chỉ có 8 combo khai trước và chọn theo tính bền 2 giai đoạn — nhưng việc chọn
   combo tốt nhất trong 8 vẫn mang một lớp selection bias; expectancy +0.5–1%/lệnh là mỏng
   so với độ phân tán từng lệnh và nhạy với giả định khớp lệnh (mua tại close ngày gap cần
   quyết định sát giờ đóng cửa; stop khớp tại min(open, stop)).
2. X3G1 có expectancy và CAGR cao hơn X2G1 ở cả 2 giai đoạn nhưng bị loại vì max DD A
   −45.6% — ai ưu tiên return tuyệt đối hơn drawdown sẽ chọn khác; phán quyết này đứng về
   phía sống sót.
3. Survivorship bias ở cả 2 giai đoạn (universe cap 2026); số thật sẽ xấu hơn, đặc biệt 2018.
4. Giai đoạn B chỉ có 1 năm (2025-10-30→2026-10-29) và là năm bull — bằng chứng "bền 2 giai
   đoạn" vì thế bất đối xứng: A là 5 năm đủ regime, B là 1 năm thuận.
5. Khuyến nghị: X2G1 đủ điều kiện để paper-trade forward (chạy cùng scanner hằng ngày),
   chưa đủ điều kiện để tin như một hệ thống đã chứng minh.

