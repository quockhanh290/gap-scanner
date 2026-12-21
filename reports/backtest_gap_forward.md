# Backtest: đường đi sau gap-down (US, top 600 cap)

- Khoảng dữ liệu: 2025-10-30 → 2026-10-30 (593 mã có dữ liệu, universe 593 mã).
- Sự kiện gap-down (open/prev close − 1 ≤ −3%, close ngày gap ≥ $10): **3480 sự kiện**.
- Định nghĩa hồi phục: phiên đầu tiên close ≥ prev close (mức đóng cửa trước ngày gap).
- Mỗi mốc thống kê chỉ dùng sự kiện còn đủ phiên forward cho mốc đó (tránh censoring); cột n ghi rõ cỡ mẫu từng mốc.
- ⚠️ Survivorship bias: universe là top 600 theo market cap HIỆN TẠI — mã đã rớt khỏi top/delist trong 12 tháng không có trong mẫu, nên số liệu lạc quan hơn thực tế toàn thị trường.
- Các sự kiện không độc lập hoàn toàn: một mã có thể gap nhiều lần, và nhiều mã gap cùng một phiên bán tháo (sự kiện cụm theo ngày).

## ALL — 3480 sự kiện (gap TB -4.92%, median -4.04%)

### Đi tiếp sau ngày gap (so với close ngày gap)
| Mốc | n | % close thấp hơn close ngày gap | Return TB | Return median |
|---|---|---|---|---|
| T+1 | 3437 | 50.0% | -0.04% | 0.0% |
| T+3 | 3417 | 47.9% | 0.48% | 0.3% |
| T+5 | 3396 | 46.8% | 1.03% | 0.5% |
| T+10 | 3296 | 47.4% | 1.65% | 0.5% |
| T+20 | 3130 | 47.6% | 2.72% | 0.64% |

### Hồi về mức trước gap (prev close)
- Hồi trong 5 phiên: 42.4% · 10 phiên: 54.7% · 20 phiên: 65.7% · 60 phiên: 81.5%
- Không hồi nổi trong 60 phiên: 18.5% (mẫu 2725 sự kiện đủ 60 phiên forward)
- Thời gian hồi (nhóm đã hồi ≤60 phiên): median 5.0 phiên, TB 11.1 phiên

### Rơi thêm sâu nhất trong 10 phiên sau gap (min low vs close ngày gap, n=3296)
- TB -8.06% · median -6.44%

## EXTREME — 284 sự kiện (gap TB -11.72%, median -10.11%)

### Đi tiếp sau ngày gap (so với close ngày gap)
| Mốc | n | % close thấp hơn close ngày gap | Return TB | Return median |
|---|---|---|---|---|
| T+1 | 276 | 50.4% | -0.03% | -0.02% |
| T+3 | 276 | 43.8% | 0.78% | 0.61% |
| T+5 | 273 | 44.3% | 2.0% | 0.67% |
| T+10 | 271 | 50.2% | 0.73% | -0.05% |
| T+20 | 264 | 52.7% | 1.59% | -0.41% |

### Hồi về mức trước gap (prev close)
- Hồi trong 5 phiên: 17.6% · 10 phiên: 24.0% · 20 phiên: 33.3% · 60 phiên: 59.0%
- Không hồi nổi trong 60 phiên: 41.0% (mẫu 229 sự kiện đủ 60 phiên forward)
- Thời gian hồi (nhóm đã hồi ≤60 phiên): median 17 phiên, TB 22.0 phiên

### Rơi thêm sâu nhất trong 10 phiên sau gap (min low vs close ngày gap, n=271)
- TB -7.52% · median -5.67%

## STRONG — 764 sự kiện (gap TB -6.13%, median -5.96%)

### Đi tiếp sau ngày gap (so với close ngày gap)
| Mốc | n | % close thấp hơn close ngày gap | Return TB | Return median |
|---|---|---|---|---|
| T+1 | 752 | 51.6% | -0.33% | -0.09% |
| T+3 | 744 | 49.3% | 0.43% | 0.09% |
| T+5 | 738 | 45.4% | 1.61% | 0.73% |
| T+10 | 714 | 46.5% | 2.06% | 0.73% |
| T+20 | 681 | 49.0% | 2.8% | 0.25% |

### Hồi về mức trước gap (prev close)
- Hồi trong 5 phiên: 35.9% · 10 phiên: 47.3% · 20 phiên: 59.6% · 60 phiên: 75.1%
- Không hồi nổi trong 60 phiên: 24.9% (mẫu 570 sự kiện đủ 60 phiên forward)
- Thời gian hồi (nhóm đã hồi ≤60 phiên): median 6.0 phiên, TB 12.4 phiên

### Rơi thêm sâu nhất trong 10 phiên sau gap (min low vs close ngày gap, n=714)
- TB -8.41% · median -6.5%

## WATCH — 2432 sự kiện (gap TB -3.74%, median -3.62%)

### Đi tiếp sau ngày gap (so với close ngày gap)
| Mốc | n | % close thấp hơn close ngày gap | Return TB | Return median |
|---|---|---|---|---|
| T+1 | 2409 | 49.4% | 0.05% | 0.03% |
| T+3 | 2397 | 47.9% | 0.47% | 0.3% |
| T+5 | 2385 | 47.6% | 0.73% | 0.4% |
| T+10 | 2311 | 47.4% | 1.63% | 0.53% |
| T+20 | 2185 | 46.6% | 2.83% | 0.95% |

### Hồi về mức trước gap (prev close)
- Hồi trong 5 phiên: 47.3% · 10 phiên: 60.6% · 20 phiên: 71.5% · 60 phiên: 86.1%
- Không hồi nổi trong 60 phiên: 13.9% (mẫu 1926 sự kiện đủ 60 phiên forward)
- Thời gian hồi (nhóm đã hồi ≤60 phiên): median 4 phiên, TB 9.8 phiên

### Rơi thêm sâu nhất trong 10 phiên sau gap (min low vs close ngày gap, n=2311)
- TB -8.01% · median -6.52%

