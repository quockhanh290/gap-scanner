# Gap-Down Scanner Bot (US) — v1

Quét cổ phiếu Mỹ mở cửa gap down mạnh kiểu GOOGL ngày 2026-10-29
(prev close $324.89 → open $286.88 = **gap −11.70%**, close −12.64%,
sau earnings miss EPS $2.12 vs dự báo $2.94).

## Cách chạy
```bash
cd ~/workspace/gap-scanner
python3 scanner.py                      # phiên Mỹ gần nhất, top 600 cap, gap <= -3%
python3 scanner.py --date 2026-10-29    # quét 1 phiên cụ thể
python3 scanner.py --top 1000 --min-gap -5 --min-cap 10000000000
```
Báo cáo: `reports/gap_scan_<date>.md` + `.json`, đồng thời in ra stdout.

Gửi Telegram (tuỳ chọn): set env `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` trước khi chạy.

## Tiêu chí mặc định
- Universe: top 600 mã theo market cap (Nasdaq screener), cap ≥ $2B, giá ≥ $10
- Gap = open(phiên) / close(phiên trước) − 1
- Tầng: 🚨 EXTREME ≤ −8% · 🔴 STRONG −5…−8% · 🟠 WATCH −3…−5%
- Kèm theo mỗi hit: % thay đổi cả ngày, % lấp gap trong phiên, volume so TB 10 phiên,
  cờ earnings (EPS thật vs dự báo + surprise %) nếu mã vừa báo cáo hôm đó/hôm trước

## Nguồn dữ liệu
Nasdaq API công khai (screener + historical + earnings calendar) — miễn phí, không cần key.
Yahoo/yfinance và Stooq đều timeout/bot-wall từ VM (đã kiểm chứng 2026-10-30).

## Lịch quét đề xuất (chưa bật cron — chờ Khanh chốt)
- 20:35 ICT (09:35 ET): quét ngay sau mở cửa — bắt gap tại open
- 03:05 ICT (16:05 ET): quét bản chốt phiên — kèm close, % lấp gap, volume
