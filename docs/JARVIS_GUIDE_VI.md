# Hướng dẫn cho Jarvis: gửi ngược về máy quét gap-down

Máy quét chạy trên raits-vps (100.71.149.14), user `gapscan`. Jarvis có hai khoá, mỗi khoá chỉ chạy được một
nhóm lệnh. Ngoài các lệnh dưới đây, Jarvis không làm được gì khác: không có shell, không đọc tệp, không đặt lệnh.

Kết nối từ jarvis-vps đi qua Tailscale userspace, tức qua SOCKS ở localhost:1055:

```bash
READ="ssh -i ~/.ssh/<khoá jarvis-gapscan-read> -o ProxyCommand='nc -X 5 -x localhost:1055 %h %p' gapscan@100.71.149.14"
WRITE="ssh -i ~/.ssh/<khoá jarvis-gapscan-write> -o ProxyCommand='nc -X 5 -x localhost:1055 %h %p' gapscan@100.71.149.14"
```

Mỗi lệnh in đúng một dòng JSON. Mã thoát có ba giá trị:
- 0: thành công (`status: ok`).
- 2: lệnh sai (`invalid`) hoặc sai khoá (`forbidden`).
- 1: các trường hợp còn lại (`blocked`, `capped`, `error`).

## 1. Đọc thêm tin (khoá read)

```bash
$READ news TECK body     # toàn văn tối đa 5 bài, tin từ 16:00 ET phiên trước tới giờ gọi
$READ news TECK back3d   # tiêu đề 3 ngày trước, tối đa 50 tin
$READ ping               # kiểm kết nối
```

Giới hạn:
- Lệnh bị chặn (`blocked`) trong giờ Track 1 của RAITS:
  - 09:29–09:36 ET
  - 09:58–10:05 ET
  - 10:18–12:32 ET
  - 13:40–16:35 ET
  - 17:30–17:45 ET
  - từ 23:18 ET tới 03:07 ET mùa đông, tới 03:35 ET mùa hè (slot NKD tính theo giờ Tokyo, chặn tới 16:35 JST)
- Tối đa 20 lần mỗi ngày; quá thì trả `capped`.
- Ngoài ra Jarvis tự dừng trước 09:28 ET.

Luật gọi, theo đề xuất của Jarvis:
- Gọi `body` khi:
  - không có tiêu đề nào;
  - tiêu đề chỉ tả giá, không nêu lý do;
  - tiêu đề mơ hồ, không đủ để gán nhãn.
- Gọi `back3d` khi:
  - đọc `body` xong vẫn không thấy lý do;
  - hoặc lý do có thể đã ra từ trước.
- Bỏ qua khi tiêu đề đã nêu rõ một sự thật cụ thể.

## 2. Gửi lý do đã được chủ dự án duyệt (khoá write)

Chỉ gửi sau khi chủ dự án đã xác nhận nhãn. `id` có dạng `YYYY-MM-DD-MÃ`, với ngày là phiên mã đó gap down.

```bash
echo '{"id":"2026-12-21-TECK","catalyst_type":"earnings","is_idiosyncratic":true,
       "catalyst_substance":"hard_fact","magnitude_signal":"large","notes":"Q4 miss"}' | $WRITE reason
```

- Có thể gửi một danh sách tối đa 20 lý do một lần.
- Chỉ cần một lý do sai là cả lượt bị từ chối. Phần `errors` trong kết quả chỉ ra lý do thứ mấy sai.
- Gửi lại cùng `id` thì bản mới thay bản cũ.

Danh sách nhãn:
- `catalyst_type`: earnings, guidance, fda_regulatory, ma_deal, analyst_action, macro_or_sector_wide,
  legal_regulatory_action, management_change, product_launch, rumor_unconfirmed, other, no_clear_catalyst
- `is_idiosyncratic`: true/false. Nếu false thì `catalyst_type` phải là `macro_or_sector_wide`.
- `catalyst_substance`: hard_fact, guidance_or_estimate, rumor_or_speculation, opinion_or_analyst_view
- `magnitude_signal`: large, moderate, small, unclear

## 3. Gửi lệnh đã khớp từ Questrade (khoá write)

Lấy các giao dịch mua/bán cổ phiếu Mỹ từ activities của Questrade và gửi nguyên trạng.
Một lần gửi tối đa 50 lệnh.

```bash
echo '{"fills":[{"date":"2026-12-21","symbol":"TECK","side":"Buy","qty":100,"price":50.90,"fee":4.95}]}' | $WRITE picks
```

- Mỗi lệnh mua (Buy) được gắn vào dòng `YYYY-MM-DD-MÃ` trong sổ paper và đánh dấu là chủ dự án đã chọn.
- Lệnh bán (Sell) được lưu lại nhưng không đánh dấu gì.
- Gửi trùng không sao: lệnh nào giống hệt lệnh đã lưu thì bỏ qua.
- Máy quét đọc lý do và lệnh khớp ở lượt chốt sổ 17:50 ET. Gửi lúc nào trước giờ đó cũng được.
- Lệnh khớp của hôm trước gửi vào ngày hôm sau vẫn được gắn đúng.
