# PROMPT — Build gap scanner chạy native trên VPS (103.82.26.218)

Đưa prompt này cho Claude (chạy trên máy có SSH tới VPS). Mục tiêu: scanner gap-down Mỹ (X2G1 + G0b paper) chạy hoàn toàn trên VPS, không còn phụ thuộc VM hay tunnel Tailscale tới Legion.

## Bối cảnh (đọc kỹ trước khi làm)

- Scanner hiện chạy trên VM của Tana, cron 05:30 (chốt phiên) + 21:55 (quét mở cửa) giờ VN, báo cáo về chat Telegram với Tana.
- Cả hai đường dữ liệu đều chết từ 16–18/12: (1) Nasdaq API bị chặn ở đường ra — `curl api.nasdaq.com` timeout 20s, 0 byte, cả từ VM lẫn từ VPS (probe 18/12 từ VPS: rc=92, 0 byte). Scanner Nasdaq trả Universe 0. (2) IBKR Gateway: Khanh đã chuyển Gateway sang VPS ngày 18/12, nhưng handshake IBKR timeout 25s liên tục (6 lần từ tối 18/12 tới sáng 21/12) — Gateway chưa trả lời API.
- Kết quả: 7 buổi sáng liên tiếp (15–21/12) không có số chốt phiên. State kẹt ở 2026-12-11. Sổ G0b paper: 477 open / 251 closed; LUV/TTWO/ASX đang 19 phiên.
- Tài khoản IBKR: paper, account DUR125337, dữ liệu delay 15 phút (không có gói real-time — delay nằm ở tài khoản, không phải ở chỗ Gateway chạy).

## Hiện trạng VPS (Tana đo live ngày 21/12 ~13:40, dùng làm ground truth — kiểm chứng lại trước khi làm)

- `/root/gap-scanner/` ĐÃ CÓ nhưng là bản snapshot cũ từ 02/11: `scanner.py`, `screen_close_ibkr.py`, `strategy_v2.py`, `EXPERIMENTS.md` đều là bản cũ (EXPERIMENTS.md trên VPS 28.849 byte, trên VM đã 66.170 byte).
- THIẾU trên VPS: `yahoo_open_scan.py` (quét mở cửa bằng Yahoo, viết 18/12), `premarket_sweep.py`, `ibkr_bars.py`, toàn bộ `data_cache_*` (đặc biệt `data_cache_2025_2026` — cổng dist60 của X2G1 dùng cache này), và các file state/report mới.
- `ib_open_scan.py` trên VPS là bản cũ (7.892 byte, VM đã 10.625 byte).
- Venv SẴN: `/root/gap-scanner/.venv`, `ib_async 2.1.0`, `requests` OK. Python hệ thống 3.14.4, timezone VPS đã là Asia/Ho_Chi_Minh.
- `gap-fwd.service` đang chạy: socat 127.0.0.1:14002 → Legion 100.116.58.45:4002 qua Tailscale — ĐÂY LÀ ĐƯỜNG CŨ, sẽ bỏ.
- **KHÔNG có IB Gateway nào trên VPS lúc đo: không có `~/ibgateway`, `/opt/ibgateway`, không process Gateway, không có gì listen cổng 4002.** Đây là việc phải xử lý đầu tiên trong build (xem bước 2).
- Không có crontab cho root — chưa có cron nào trên VPS.
- Nasdaq từ VPS: `curl` trả 000 (chặn). Yahoo từ VPS: lúc đo trả 429 (rate-limit thoáng qua), các probe trước đó trả 200 — Yahoo vẫn là đường dự phòng sống được.
- SSH từ VM: `ssh -o ProxyCommand="python3 /home/hatch/workspace/fb-scan-chromium/bin/ssh_proxy_connect.py %h %p" -i /home/hatch/.ssh/id_ed25519 -o UserKnownHostsFile=/home/hatch/.ssh/known_hosts -o StrictHostKeyChecking=yes root@103.82.26.218` (host fingerprint SHA256:yTMnoeRmn5UrtKpCw993dZrYsOFYZYf0SHJVdQ7B8N8).

## Việc cần làm

### 1. Đồng bộ code mới từ VM sang VPS (VM là bản chuẩn — chỉ copy, KHÔNG sửa file trên VM)

- Rsync toàn bộ `~/workspace/gap-scanner/` trên VM sang `/root/gap-scanner/` trên VPS, LOẠI TRỪ `.venv/`, `__pycache__/`, `*.log`. Bao gồm: toàn bộ `*.py` (đặc biệt `yahoo_open_scan.py`, `premarket_sweep.py`, `ibkr_bars.py`, `ib_open_scan.py`, `screen_close_ibkr.py`, `scanner.py`, `strategy_v2.py`), `EXPERIMENTS.md`, `README.md`, toàn bộ `data_cache_*`, toàn bộ `reports/` (đặc biệt `reports/.last_close_scan.txt` = `2026-12-11`, `reports/g0b_paper_state.json`, `reports/gap_scan_2026-12-18_open_yahoo.json` — file hit set Yahoo của phiên 18/12).
- Sau rsync, kiểm chứng: số file hai phía bằng nhau, `EXPERIMENTS.md` trên VPS phải đúng 66.170 byte, `yahoo_open_scan.py` phải tồn tại.

### 2. IB Gateway trên VPS — xử lý trước mọi thứ khác

- Tìm xem Gateway đã được cài ở đâu chưa (kiểm tra cả `/root/Jts`, `/opt`, `~/IBGateway`, user khác). Nếu chưa có: cài IB Gateway stable từ IBKR (https://www.interactivebrokers.com/en/trading/ib-gateway.php), paper trading, API port **4002**, bật API connections, cấu hình để nó chạy nền (systemd service, tự khởi động lại khi reboot).
- Gateway PHẢI đăng nhập bằng tài khoản paper **DUR125337** và trả lời API. Nếu gặp lỗi **10141** (paper trading disclaimer) thì cần bấm Accept trong cửa sổ Gateway — báo lại cho Khanh biết, đây là bước chỉ người mới làm được (cần mở GUI/Xvfb hoặc Khanh thao tác).
- Nếu Gateway từ chối IP của VPS thì thêm VPS vào trusted IPs trong cấu hình Gateway.
- Kiểm chứng bằng probe readonly: kết nối `127.0.0.1:4002`, clientId **556**, lấy 3 nến ngày SPY — phải trả về account DUR125337 và nến tới phiên gần nhất. Probe thành công thì mới làm bước 3.

### 3. Đổi đường kết nối trong code scanner sang Gateway local

- Audit các file `ib_open_scan.py`, `screen_close_ibkr.py`, `ib_fwd.py`, `ibkr_bars.py`, `ib_history_probe.py`: tìm mọi chỗ hardcode cổng `14002`, địa chỉ Legion `100.116.58.45`, Tailscale, proxy `3130` — đổi sang kết nối trực tiếp `127.0.0.1:4002` (Gateway chạy cùng máy, không cần forwarder, không cần Tailscale).
- Dừng và disable `gap-fwd.service` (đường cũ sang Legion) sau khi đường local đã kiểm chứng sống. KHÔNG xóa file service — để lại để còn đường lui.
- **TUYỆT ĐỐI KHÔNG `pkill -f ib_fwd.py`** — pattern này khớp cả dòng lệnh shell của chính mình và sẽ tự kill shell đang chạy. Kill bằng PID cụ thể nếu cần.

### 4. Nguồn dữ liệu — thứ tự ưu tiên sau khi build

- Nasdaq API: vẫn bị chặn từ VPS (đo lại ở bước kiểm chứng; nếu nó hồi thì dùng lại như cũ).
- IBKR (Gateway local 4002) là đường chính cho cả quét mở cửa (`ib_open_scan.py`) và chốt phiên (`screen_close_ibkr.py`).
- Yahoo (`yahoo_open_scan.py`) là đường dự phòng cho quét mở cửa khi IBKR chết — đã chứng minh chạy được một đêm 18/12 (577 mã, 9 gap-down).
- **KHÔNG đổi nguồn dữ liệu trong build này.** Alpaca (Khanh chọn ngày 18/12) vẫn đang dở dang ở bước đăng ký Cloudflare — đó là việc riêng, không đụng vào đây.

### 5. Cron trên VPS (giờ VN, Asia/Ho_Chi_Minh)

- Quét mở cửa: **21:55 hàng ngày** → `ib_open_scan.py`. Có chống trùng (file `reports/.last_open_scan.txt`) và cuối tuần/lễ Mỹ không có phiên mới thì kết thúc lặng, không báo lỗi giả.
- Chốt phiên: **05:30 hàng ngày** → `scanner.py --top 600 --min-gap -3` (Nasdaq); nếu Nasdaq trả Universe 0 hoặc phiên cũ hơn kỳ vọng thì chờ 15 phút chạy lại 1 lần, rồi chuyển sang `screen_close_ibkr.py <ngày phiên kỳ vọng>`; chỉ khi cả hai đường lỗi mới ghi 1 dòng cảnh báo `⚠️ Chưa có dữ liệu chốt phiên <ngày> từ cả Nasdaq lẫn IBKR`. Không ghi state, không đụng sổ G0b khi lỗi.
- Cả hai job ghi log riêng, và ghi báo cáo đầy đủ vào `reports/gap_scan_<ngày>.md` theo đúng format cũ trong `~/workspace/gap-scanner/reports/` (tiêu đề → phiếu X2G1 → phiếu G0b → thống kê → GOOGL bracket).
- **Lưu ý về GOOGL trong báo cáo chốt phiên:** template cũ còn ghi 55 cp / giá vốn 283,39 — SỐ ĐÚNG HIỆN TẠI là **70 cp, giá vốn gộp $285,55** (35 @ 282,75 + 20 @ 284,50 + 15 @ 293,50), và báo cáo phải có thêm dòng GEV (10 cp @ $770). Sửa template theo số này.

### 6. Kiểm chứng cuối (làm đủ mới coi là xong)

1. Probe readonly clientId 556 → account DUR125337, nến SPY tới phiên gần nhất. ✅
2. Chạy tay `ib_open_scan.py` một lần (ngoài giờ quét thật thì chỉ chạy dry-run, không ghi state trùng) — phải quét được ~591 mã.
3. Chạy tay `screen_close_ibkr.py 2026-12-18` dùng file hit set Yahoo đã copy sang — phải ra được `reports/x2g1_screen_2026-12-18.json` (9 gap-down, 2 gap-up DRI/PANW) và tính được fill/pos/relvol/dist60 cho từng hit.
4. Hai cron đã cài (`crontab -l` thấy đủ 2 dòng), timezone đúng, log ghi được.
5. In ra một bảng tổng kết: file nào đã đồng bộ, Gateway version + trạng thái login, kết quả 3 kiểm chứng trên.

## Ràng buộc cứng (không thương lượng)

- **Paper account only, readonly — KHÔNG gọi bất kỳ lệnh đặt mua/bán nào qua IBKR.** Scanner chỉ đọc dữ liệu.
- Client ID: **555** cho data pull, **556** cho scan/probe, **557** ad hoc. **KHÔNG BAO GIỜ dùng 0/1/88/90/91/99** (đó là ID của hệ RAITS trên cùng tài khoản).
- Không đụng vào stack TrueNest/Radar trên VPS (`/opt/truenest`, Chrome profile `/home/radar/profile`, các service khác). Không đụng cron/systemd của hệ khác.
- Không sửa file trên VM — VM chỉ là nguồn copy.
- Không ghi mật khẩu, token, API key vào file prompt/log/chat. Nếu cần credential thì hỏi Khanh qua kênh riêng.

## Sau khi build xong — việc còn lại cho Khanh/Tana (không làm trong build này)

- Báo cho Tana biết để đổi thân 2 job `gap-scan-open` / `gap-scan-close` sang đọc báo cáo từ VPS (hoặc SSH sang VPS chạy scan) rồi mới tắt 2 job cũ trên VM — **không chạy song song 2 nơi** (sẽ trùng state và trùng sổ G0b).
- Quyết định còn mở, chưa cần trả lời trong build này: có backfill các phiên 09+10/12 và 14–18/12 (state đang kẹt 11/12, sổ G0b lệch 2 phiên) hay chấp nhận lệch và chạy tiếp từ phiên mới nhất.
