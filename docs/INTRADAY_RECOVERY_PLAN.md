# Theo dõi mức hồi 30–45 phút đầu phiên — đặc tả ngắn và kế hoạch kiểm đăng ký trước (EXP-30)

Ghi ngày 2026-12-21, **trước khi tính bất kỳ con số nào** cho câu hỏi này. Chưa có code live, chưa có timer mới.
Chỉ khi kế hoạch dưới đây ra `ỨNG VIÊN` mới bàn tới chuyện viết code chạy trong phiên.

## 1. Câu hỏi

Mức hồi của mã gap-down sau 30–45 phút đầu phiên có giúp quyết định không:

- **Q1 — giữ hay cắt:** đã mua ở giá mở cửa, nhìn mức hồi lúc 10:15 ET thì có nên bán ngay không?
- **Q2 — vào muộn:** chưa mua, nhìn mức hồi lúc 10:15 ET thì có nên mua lúc đó không?

EXP-25 đã trả lời một câu khác: vào ở **lần đầu tiên** mức hồi chạm 30% hoặc 40% (bất kỳ lúc nào tới 15:30).
Câu đó `CHẾT`. Ở đây mức hồi được nhìn tại **một giờ cố định**, và có thêm câu giữ hay cắt.

## 2. Định nghĩa (đóng băng)

- **Sự kiện:** đúng 1.005 sự kiện sạch của EXP-25: gap ≤ −3% lúc mở cửa, giá đóng hôm trước ≥ $10.
  Cùng luật làm sạch, cùng ranh giới train ≤ 2026-04-30, test ≥ 2026-05-01.
- **Mức hồi tại giờ C:** fill(C) = (giá đóng nến 1 phút kết thúc lúc C − open) ÷ (prev_close − open) × 100.
  Giá mở = open của nến 09:30. Công thức trùng với dòng "fill" trong tin 09:34.
- **Giờ chính:** C = 10:15 ET (45 phút). **Giờ phụ, chỉ mô tả:** 10:00 ET (30 phút).
- **Ngưỡng duy nhất:** 0%, tức giá lúc C đã quay lên trên giá mở hay còn nằm dưới. Không quét ngưỡng.
- **Ra lệnh:** giá đóng cửa phiên thứ 5 sau ngày gap (lịch phiên thật), không stop. Phí 0,15% mỗi chiều.

## 3. Luật cần kiểm

- **Q1 (cắt):** mua ở giá mở. Nếu fill(10:15) < 0 thì bán ở giá lúc 10:15; còn lại giữ tới hết phiên thứ 5.
  So với **N** = mua mọi sự kiện ở giá mở và giữ 5 phiên, trên cùng sự kiện.
- **Q2 (vào muộn):** chỉ mua những sự kiện có fill(10:15) ≥ 0, mua ở giá lúc 10:15, giữ tới hết phiên thứ 5.
  So với **N**.

## 4. Chuẩn phán ghi trước

Một luật được nhãn `ỨNG VIÊN` chỉ khi **đủ cả ba**:

1. Lãi ròng trung bình mỗi sự kiện tốt hơn N ở **cả train và test**.
2. Ở test, trung bình theo ngày (trung bình của trung bình từng ngày) cũng tốt hơn N.
3. Với Q2: lãi ròng trung bình > 0 ở cả train và test.

Không đủ thì `CHẾT`. Không nới ngưỡng, không đổi giờ C sau khi thấy số.

Báo kèm, không dùng để phán: median, tỉ lệ thắng, lệnh tệ nhất, tỉ lệ sự kiện bị cắt hoặc được mua, số ngày phân biệt,
kết quả ở giờ phụ 10:00.

## 5. Giới hạn phải nói trước

- **Dữ liệu này đã bị nhìn.** EXP-25/26/27 dùng cùng 1.005 sự kiện, và kết quả của N đã được xem. Vì vậy dù đạt,
  nhãn cao nhất là `ỨNG VIÊN` chờ kiểm forward, không phải bằng chứng.
- **Một năm dữ liệu** (2025-10-31 → 2026-10-29), thị trường đi lên.
- **Kiểm forward cần dữ liệu trong phiên mới.** Lượt 09:34 hiện chỉ lưu một giá lúc ~09:35, chưa đủ cho 10:15.
  Muốn kiểm forward phải có một lượt đọc giá lúc 10:15. 10:15 nằm sát cửa sổ cấm 10:18–12:32 của Track 1,
  nên đó là quyết định riêng, cần chủ dự án duyệt. Kế hoạch này không thêm lượt chạy nào.

## 6. Cách chạy (khi được giao)

- Script ngoại tuyến `exp30_checkpoint_fill.py`, cùng khuôn với `exp25_intraday_hold.py`.
- Nguồn: `data_cache_premarket/` (nến 1 phút IBKR đã có) và nến ngày Yahoo đã cache.
- **Không kéo thêm dữ liệu từ IBKR.** Hạn mức dữ liệu dùng chung với RAITS.
- Ghi số vào `reports/exp30_checkpoint_fill.json` và một mục EXP-30 trong `EXPERIMENTS.md`.
