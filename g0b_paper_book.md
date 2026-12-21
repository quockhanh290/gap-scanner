# Sổ paper G0b — gap-up giữ 20 phiên

Hệ G0b (EXP-16, xem `EXPERIMENTS.md`): gap-up ≥ +3% vào tại giá đóng cửa, giữ 20 phiên,
không stop. Backtest 2025–26: +5,27%/lệnh, thắng ~60%.

## Sổ

File: `reports/g0b_paper_state.json`, dạng `{"open": [...], "closed": [...]}`.

- Vị thế open: `{symbol, entry_date, entry_close, sessions_held}` (`sessions_held = 0` lúc vào).
- Vị thế closed thêm: `{exit_date, exit_close, net_pct}` với
  `net_pct = exit_close/entry_close − 1 − 0,003` (phí 0,15%/chiều × 2).

## Quy tắc cập nhật (chạy trong lượt chốt phiên 05:30, chỉ khi xử lý phiên MỚI)

Lượt kết thúc lặng vì trùng phiên thì KHÔNG đụng vào sổ.

1. **Vào lệnh mới:** từ nến ngày của phiên vừa quét, chọn mọi mã có
   `gap = open/prev_close − 1 ≥ +3%` và `close ≥ $10`. Pot $10.000 chạy 20 cohort
   chồng nhau — mỗi phiên dùng $500 chia đều: số $ mỗi mã = 500/(số mã phiên này);
   số cổ phiếu = làm tròn xuống của (số $ mỗi mã)/close (ra 0 thì ghi "dưới 1 cp").
   Ngày ra dự kiến = phiên thứ 20 kể từ phiên vào (đếm phiên giao dịch, bỏ T7/CN).
2. **Nâng tuổi + chốt:** với mỗi vị thế open từ các phiên trước: `sessions_held += 1`;
   nếu `sessions_held == 20` → chốt tại giá đóng cửa của mã đó trong dữ liệu phiên
   hôm nay, chuyển sang `closed`. Mã không có nến trong dữ liệu hôm nay → giữ open
   và ghi chú trong báo cáo.

## Trạng thái (tính tới phiên 2026-12-11, sổ đang đóng băng vì outage dữ liệu)

- 477 open / 251 closed; lũy kế 251 lệnh đã chốt: trung bình −3,15%, thắng 35,1%
  (thấp hơn backtest +5,27% / ~60% — còn quá sớm để kết luận, cần ~40–60 cohort).
- 3 vị thế ở 19 phiên (LUV từ 09/11; TTWO, ASX từ 10/11) — chốt ở lượt xử lý
  thành công tiếp theo.
- Phiên 30/11/2026 chưa bao giờ được quét/xử lý — cohort đó thiếu hẳn trong sổ,
  và các phiên 09+10/12, 14–18/12 chưa xử lý (lệch 2 phiên đã ăn vào sổ từ lượt
  xử lý 11/12). Quyết định backfill hay chấp nhận lệch: đang chờ Khanh.
