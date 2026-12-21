# Đặc trưng gap-down theo mức độ hồi phục (US, top 600 cap)

- Khoảng dữ liệu: 2025-10-30 → 2026-10-30; 3480 sự kiện gap-down phát hiện được, dùng **2725 sự kiện** còn đủ 60 phiên forward (kết cục đã rõ) cho toàn bộ phân tích dưới đây.
- Nhóm kết cục: **A** hồi ≤5 phiên · **B** hồi 6–20 phiên · **C** hồi 21–60 phiên · **D** không hồi trong 60 phiên (hồi = phiên đầu tiên close ≥ prev close).
- Cỡ mẫu: A = 1170 · B = 626 · C = 426 · D = 503.
- Mọi đặc trưng chỉ tính từ dữ liệu tới hết ngày gap (không look-ahead). Median theo nhóm; n từng đặc trưng có thể nhỏ hơn cỡ mẫu nhóm chút ít ở các đặc trưng cần nhiều lịch sử (MA50, đỉnh 60 phiên) với sự kiện xảy ra sớm trong cửa sổ dữ liệu.
- ⚠️ Đây là tương quan mô tả, KHÔNG phải nhân quả. Universe là top 600 cap hiện tại (survivorship bias — số liệu lạc quan hơn toàn thị trường). Dữ liệu giá không chứa tin tức/earnings: nhóm D có thể gồm mã dính catalyst xấu thật mà giá không nói lên được.

## 1. Median từng đặc trưng theo nhóm kết cục

| Đặc trưng | A (hồi nhanh) | B | C | D (không hồi) |
|---|---|---|---|---|
| Gap % | -3.80 | -3.94 | -4.28 | -4.91 |
| % thay đổi cả ngày gap | -2.54 | -4.44 | -4.72 | -6.42 |
| % lấp gap trong phiên | 35.43 | -1.79 | -2.86 | -16.32 |
| Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh) | 0.680 | 0.499 | 0.487 | 0.399 |
| Close vs open ngày gap % | 1.56 | -0.08 | -0.13 | -1.02 |
| Volume ngày gap / TB 10 phiên trước (x) | 1.08 | 1.23 | 1.35 | 1.51 |
| Return 5 phiên trước gap % | 0.00 | 0.88 | -0.43 | 1.54 |
| Return 20 phiên trước gap % | 0.20 | 3.56 | 0.30 | 3.90 |
| Cách đỉnh 60 phiên % (âm = dưới đỉnh) | -14.35 | -10.48 | -11.68 | -7.42 |
| Biến động 20 phiên trước (SD return ngày, %) | 3.80 | 3.38 | 3.13 | 3.48 |
| Prev close vs MA50 % | 1.41 | 3.87 | 0.58 | 5.76 |
| Breadth: % mã giảm ngày gap | 50.00 | 51.50 | 50.00 | 49.60 |
| Median return toàn thị trường ngày gap % | 0.00 | -0.08 | 0.00 | -0.00 |
| Số mã cùng gap-down ngày đó | 36.00 | 32.00 | 34.00 | 28 |
| Market cap ($B) | 55.80 | 64.33 | 61.50 | 51.19 |
| Giá trước gap ($) | 134.18 | 133.98 | 115.75 | 134.76 |

### Đặc trưng chênh lệch A vs D rõ nhất (hiệu số median chuẩn hoá theo IQR toàn mẫu)

- **% thay đổi cả ngày gap**: median A = -2.54 vs D = -6.42 (chênh 3.88, effect size 0.84 IQR)
- **Close vs open ngày gap %**: median A = 1.56 vs D = -1.02 (chênh 2.58, effect size 0.63 IQR)
- **% lấp gap trong phiên**: median A = 35.43 vs D = -16.32 (chênh 51.75, effect size 0.61 IQR)
- **Gap %**: median A = -3.80 vs D = -4.91 (chênh 1.11, effect size 0.57 IQR)
- **Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh)**: median A = 0.68 vs D = 0.40 (chênh 0.28, effect size 0.54 IQR)
- **Volume ngày gap / TB 10 phiên trước (x)**: median A = 1.08 vs D = 1.51 (chênh -0.43, effect size -0.52 IQR)
- **Cách đỉnh 60 phiên % (âm = dưới đỉnh)**: median A = -14.35 vs D = -7.42 (chênh -6.92, effect size -0.42 IQR)
- **Prev close vs MA50 %**: median A = 1.41 vs D = 5.76 (chênh -4.34, effect size -0.23 IQR)

## 2. Phân tích theo bucket (mẫu đủ 60 phiên forward)

### Gap %

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| ≤ −10% | 112 | 26.8% | 44.6% | 21.5 |
| −10…−8% | 116 | 37.1% | 37.9% | 13.0 |
| −8…−5% | 569 | 58.7% | 25.0% | 6 |
| −5…−4% | 573 | 69.3% | 15.9% | 4.0 |
| −4…−3% | 1327 | 73.5% | 12.6% | 4.0 |

### % lấp gap trong phiên

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < 0% (đóng dưới giá mở cửa) | 1223 | 55.6% | 26.1% | 8.0 |
| 0…30% | 509 | 60.7% | 18.9% | 7 |
| 30…60% | 408 | 67.6% | 16.9% | 4 |
| 60…100% | 295 | 85.4% | 5.1% | 2.0 |
| > 100% (đóng trên mức trước gap) | 290 | 96.2% | 1.4% | 1.0 |

### Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh)

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| 0–0,2 (đóng sát đáy) | 523 | 54.3% | 28.3% | 8 |
| 0,2–0,4 | 450 | 56.9% | 23.6% | 7.0 |
| 0,4–0,6 | 483 | 64.2% | 19.0% | 6 |
| 0,6–0,8 | 597 | 72.5% | 12.9% | 4.0 |
| 0,8–1,0 (đóng sát đỉnh) | 672 | 76.3% | 11.9% | 2.0 |

### Volume ngày gap / TB 10 phiên trước (x)

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < 1x | 886 | 77.0% | 11.1% | 3.0 |
| 1–1,5x | 920 | 68.6% | 16.3% | 5.0 |
| 1,5–2,5x | 574 | 62.5% | 21.1% | 6 |
| 2,5–4x | 244 | 39.8% | 35.2% | 14.0 |
| > 4x | 100 | 26.0% | 48.0% | 19.5 |

### Return 5 phiên trước gap %

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < −10% | 221 | 84.6% | 6.8% | 2.0 |
| −10…−5% | 340 | 69.1% | 12.9% | 5.0 |
| −5…0% | 697 | 60.3% | 18.7% | 6 |
| 0…+5% | 676 | 64.3% | 21.2% | 6 |
| > +5% | 706 | 67.7% | 20.5% | 5 |

### Return 20 phiên trước gap %

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < −15% | 294 | 83.7% | 7.8% | 2 |
| −15…−7% | 348 | 64.7% | 17.2% | 5.5 |
| −7…0% | 477 | 60.4% | 18.2% | 6.0 |
| 0…+7% | 478 | 58.2% | 23.6% | 7 |
| > +7% | 906 | 67.5% | 19.8% | 5 |

### Cách đỉnh 60 phiên % (âm = dưới đỉnh)

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < −30% (sâu dưới đỉnh) | 285 | 82.8% | 8.8% | 2.0 |
| −30…−20% | 398 | 70.1% | 13.6% | 4.0 |
| −20…−12% | 545 | 67.5% | 15.4% | 5 |
| −12…−6% | 491 | 59.5% | 19.3% | 6.0 |
| −6…0% (gần đỉnh) | 740 | 60.4% | 26.4% | 6 |

### Breadth: % mã giảm ngày gap

| Bucket | n | % hồi trong 20 phiên | % thuộc nhóm D | Median phiên hồi (nhóm đã hồi ≤60) |
|---|---|---|---|---|
| < 35% mã giảm (ngày yên tĩnh) | 309 | 68.3% | 19.4% | 6 |
| 35–50% | 995 | 63.7% | 20.6% | 4.0 |
| 50–65% | 767 | 67.4% | 19.0% | 5 |
| 65–80% | 636 | 66.2% | 14.2% | 5.0 |
| > 80% (ngày bán tháo diện rộng) ⚠ n<100 | 18 | 72.2% | 11.1% | 10.0 |

## 3. Riêng tầng EXTREME + STRONG

Mẫu: 799 sự kiện (EXTREME 229 + STRONG 570); hồi ≤20 phiên: 408; không hồi trong 60 phiên (D): 236.

| Đặc trưng | Median hồi ≤20 | Median không hồi ≤20 | Median hồi ≤60 | Median D |
|---|---|---|---|---|
| Gap % | -6.02 | -7.09 | -6.24 | -7.20 |
| % thay đổi cả ngày gap | -5.47 | -8.32 | -5.85 | -8.54 |
| % lấp gap trong phiên | 20.12 | -7.52 | 11.58 | -9.31 |
| Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh) | 0.670 | 0.443 | 0.633 | 0.423 |
| Close vs open ngày gap % | 1.42 | -0.66 | 0.91 | -1.05 |
| Volume ngày gap / TB 10 phiên trước (x) | 1.46 | 2.03 | 1.57 | 2.00 |
| Return 5 phiên trước gap % | 0.07 | 1.36 | -0.12 | 2.62 |
| Return 20 phiên trước gap % | 3.13 | 4.76 | 3.06 | 6.30 |
| Cách đỉnh 60 phiên % (âm = dưới đỉnh) | -12.32 | -7.92 | -11.93 | -5.72 |
| Biến động 20 phiên trước (SD return ngày, %) | 4.24 | 3.58 | 4.01 | 3.70 |
| Prev close vs MA50 % | 3.97 | 6.00 | 3.61 | 8.21 |
| Breadth: % mã giảm ngày gap | 50.00 | 49.70 | 50.00 | 49.60 |
| Median return toàn thị trường ngày gap % | -0.00 | 0.00 | -0.00 | -0.00 |
| Số mã cùng gap-down ngày đó | 37.00 | 26 | 34 | 26.00 |
| Market cap ($B) | 61.37 | 51.51 | 61.25 | 50.81 |
| Giá trước gap ($) | 142.22 | 131.55 | 133.61 | 161.00 |

Đặc trưng phân biệt hồi ≤60 vs D tốt nhất trong tầng này:

- **% thay đổi cả ngày gap**: median nhóm hồi = -5.85 vs D = -8.54 (effect size 0.50 IQR)
- **Close vs open ngày gap %**: median nhóm hồi = 0.91 vs D = -1.05 (effect size 0.41 IQR)
- **Cách đỉnh 60 phiên % (âm = dưới đỉnh)**: median nhóm hồi = -11.93 vs D = -5.72 (effect size -0.40 IQR)
- **Vị trí đóng cửa trong phiên (0=đáy, 1=đỉnh)**: median nhóm hồi = 0.63 vs D = 0.42 (effect size 0.38 IQR)
- **Gap %**: median nhóm hồi = -6.24 vs D = -7.20 (effect size 0.36 IQR)

## 4. Chân dung 4 nhóm (theo median của nhóm)

**A — Hồi nhanh (≤5 phiên, 1170 sự kiện):** gap không quá sâu (median -3.8%) và quan trọng nhất: trong phiên có người đỡ ngay — lấp lại 35.4% khoảng gap, đóng cửa ở 0.68 biên độ phiên (phía trên), cả ngày chỉ còn -2.5%. Volume phiên gap THẤP (1.1x trung bình) — không có xả hàng. Trước gap, mã thường đã điều chỉnh sẵn: cách đỉnh 60 phiên tới -14.3%, 20 phiên trước gần như đi ngang (0.2%), chỉ nhỉnh hơn MA50 1.4%. Chân dung: 'đã bị bán trước rồi, gap chỉ là cú rũ cuối'.

**B — Hồi vừa (6–20 phiên, 626 sự kiện):** ở giữa mọi thang đo: gap -3.9%, hầu như không lấp được gap trong phiên (-1.8%), đóng cửa giữa biên độ (0.50), volume 1.2x. Không có lực đỡ ngay trong phiên nhưng cũng không bị xả tiếp — cần 1–4 tuần giằng co mới về được mức trước gap.

**C — Hồi chậm (21–60 phiên, 426 sự kiện):** phiên gap xấu giống D nhưng nhẹ hơn: gap -4.3%, lấp -2.9% (âm = rơi thêm sau mở cửa), đóng cửa 0.49 biên độ, volume 1.4x. Cuối cùng vẫn hồi, nhưng mất 1–3 tháng — thường là mã bị tổn thương thật, lành từ từ.

**D — Không hồi trong 60 phiên (503 sự kiện):** chân dung ngược hẳn trực giác 'rơi sâu thì bật mạnh'. Gap sâu nhất (median -4.9%) NHƯNG điểm chết người nằm ở chỗ khác: (1) phiên gap không có lực đỡ — mở gap rồi rơi tiếp, lấp -16.3% (số âm), đóng cửa ở 0.40 biên độ, cả ngày -6.4%; (2) volume XẢ mạnh nhất, 1.5x trung bình; (3) trước gap mã đang Ở VÙNG ĐỈNH chứ không phải đã rơi sẵn: chỉ cách đỉnh 60 phiên -7.4%, 20 phiên trước còn TĂNG 3.9%, nằm trên MA50 tới 5.8% — tức gap sập ngay sau một nhịp tăng, kiểu 'tin xấu đánh úp ở đỉnh'. Đây là nhóm mà base rate hồi rất xấu ở mọi bucket liên quan.

## 5. Lưu ý khi dùng

- Ba tín hiệu phân biệt mạnh nhất, theo thứ tự: (1) HÀNH VI TRONG PHIÊN GAP — lấp được bao nhiêu % gap / đóng cửa ở đâu trong biên độ (bucket lấp >100% gap: 96,2% hồi trong 20 phiên, chỉ 1,4% chết; lấp <0%: 26,1% chết); (2) RELATIVE VOLUME — volume càng bùng nổ càng xấu (<1x: 11,1% chết; >4x: 48,0% chết), ngược với niềm tin 'volume lớn là có người bắt đáy'; (3) VỊ TRÍ TRƯỚC GAP — mã đã rơi sâu/cách xa đỉnh thì hồi nhanh (cách đỉnh >30%: chỉ 8,8% chết), mã gap ngay gần đỉnh sau nhịp tăng thì dễ chết (cách đỉnh <6%: 26,4% chết).
- Độ sâu của gap tự nó cũng đơn điệu (gap −4…−3%: 12,6% chết; gap ≤−10%: 44,6% chết) nhưng yếu hơn ba tín hiệu trên khi xét riêng.
- Bối cảnh thị trường ngày gap (breadth) gần như KHÔNG phân biệt được nhóm nào: % hồi trong 20 phiên dao động 63,7–68,3% ở mọi bucket breadth (bucket >80% chỉ có n=18, không kết luận được). Gap chết hay sống là chuyện của từng mã, không phải của phiên.
- Bucket nào n < 100 đã được đánh dấu ⚠ trong bảng, không nên kết luận chắc từ đó.
- Tương quan không phải nhân quả; một phần nhóm D là mã dính tin xấu thật (earnings miss, guidance cut) — dữ liệu giá thuần không phân biệt được phần này, và chân dung 'gap ở đỉnh + volume xả' rất có thể chính là hình dáng của tin xấu thật khi nhìn qua giá.
