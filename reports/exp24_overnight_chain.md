# EXP-24 — Gap-down → rơi tiếp qua đêm → mở cửa hôm sau: bật lại hay rơi tiếp?

- Dân số: 1028 sự kiện gap ≤ −3%, đóng cửa ngày gap ≥ $10, cửa sổ sự kiện 2025-10-31 → 2026-10-28 (era B). Loại trừ: {'no_daily': 0, 'close_lt_10': 0, 'no_day1': 20, 'no_day0_bar': 0}.
- Độ phủ nến 1-phút ngày +1: 1020 sự kiện (99.2%), cửa sổ ngày+1 ['2025-11-03', '2026-10-29'].

## Liên kết 1→2: after-hours (ngày gap) vs toàn bộ qua đêm (ON = mở cửa ngày+1 / đóng cửa ngày gap − 1)

| | ON < 0 (rơi tiếp) | ON ≥ 0 |
|---|---|---|
| AH < 0 | 239 | 224 |
| AH ≥ 0 | 199 | 362 |

- AH thiếu dữ liệu: 4. AH có volume thật: 97.2% số sự kiện biết AH.
- Trùng dấu AH↔ON: 58.7%. ON trung bình khi AH giảm: -0.12% (n=463); khi AH tăng: +0.53% (n=561).

## Liên kết 3 — kết quả ngày +1 theo nhóm ON (nến ngày, toàn dân số)

| Nhóm | n | Mở→đóng ngày+1 | Đóng→đóng (ngày gap→ngày+1) |
|---|---|---|---|
| CONT [0,-1%) | 208 | mean -0.05% · med +0.02% · win 51.9% (n=208) | mean -0.47% · med -0.35% · win 44.7% (n=208) |
| CONT [-1,-3%) | 162 | mean -0.22% · med -0.07% · win 47.5% (n=162) | mean -1.98% · med -1.98% · win 29.6% (n=162) |
| CONT <-3% | 70 | mean -0.78% · med -0.63% · win 45.7% (n=70) | mean -5.53% · med -5.03% · win 17.1% (n=70) |
| CONT_ALL | 440 | mean -0.23% · med -0.03% · win 49.3% (n=440) | mean -1.83% · med -1.34% · win 34.8% (n=440) |
| UP | 588 | mean -0.68% · med -0.55% · win 41.3% (n=588) | mean +0.93% · med +0.59% · win 58.5% (n=588) |
| ALL | 1028 | mean -0.49% · med -0.43% · win 44.7% (n=1028) | mean -0.25% · med -0.09% · win 48.3% (n=1028) |

Vị trí đóng cửa ngày+1 (mean): CONT [0,-1%): 0.50 (n=208); CONT [-1,-3%): 0.45 (n=162); CONT <-3%: 0.42 (n=70); UP: 0.44 (n=588); ALL: 0.45 (n=1028)

## Liên kết 3 — giờ đầu ngày +1 (nến 1 phút, mẫu đã kéo)

| Nhóm | n | Mở → 10:30 | Mở → 09:45 |
|---|---|---|---|
| CONT [0,-1%) | 207 | mean -0.12% · med -0.13% · win 48.3% (n=207) | mean +0.14% · med +0.09% · win 51.7% (n=207) |
| CONT [-1,-3%) | 160 | mean +0.32% · med +0.22% · win 52.5% (n=160) | mean +0.32% · med +0.20% · win 55.6% (n=160) |
| CONT <-3% | 70 | mean -0.15% · med -0.37% · win 42.9% (n=70) | mean -0.03% · med -0.25% · win 45.7% (n=70) |
| CONT_ALL | 437 | mean +0.04% · med -0.08% · win 49.0% (n=437) | mean +0.18% · med +0.09% · win 52.2% (n=437) |
| UP | 583 | mean -0.38% · med -0.12% · win 47.5% (n=583) | mean -0.26% · med -0.22% · win 44.5% (n=580) |
| ALL | 1020 | mean -0.20% · med -0.10% · win 48.1% (n=1020) | mean -0.07% · med -0.07% · win 47.8% (n=1017) |

## Tay thăm dò (exploratory): mua mở cửa ngày+1 ở nhóm CONT, trừ phí 0,30% vòng

- CONT_ALL: bán 10:30 → mean -0.26% · med -0.38% · win 44.4% (n=437); bán đóng cửa → mean -0.53% · med -0.31% · win 44.2% (n=437)
- CONT [0,-1%): bán 10:30 → mean -0.42% · med -0.43% · win 42.5% (n=207); bán đóng cửa → mean -0.36% · med -0.28% · win 43.5% (n=207)
- CONT [-1,-3%): bán 10:30 → mean +0.02% · med -0.08% · win 47.5% (n=160); bán đóng cửa → mean -0.50% · med -0.35% · win 45.0% (n=160)
- CONT <-3%: bán 10:30 → mean -0.45% · med -0.67% · win 42.9% (n=70); bán đóng cửa → mean -1.08% · med -0.93% · win 44.3% (n=70)

- Tách theo qua đêm của SPY (spy_split_covered_fh): SPY qua đêm giảm → mean +0.22% (n=240); SPY qua đêm tăng → mean -0.19% (n=197).
- Tách theo qua đêm của SPY (spy_split_fullpop_oc): SPY qua đêm giảm → mean -0.08% (n=241); SPY qua đêm tăng → mean -0.41% (n=199).
