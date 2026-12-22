# SỔ THÍ NGHIỆM — tuyến gap-down scanner / stocks ↔ futures

**Quy tắc (Khanh chốt 2026-10-30):** mọi thí nghiệm của tuyến này phải ghi vào sổ này — câu hỏi, data, kết quả số, verdict, tiềm năng thành strategy — để sau này rà lại xem phát hiện nào đủ sức thành strategy. Kết quả âm cũng ghi: một giả thuyết đã chết không đáng bị test lại lần hai.

Verdict tags: `CHẾT` (không dùng được) · `SỐNG-CÓ ĐIỀU KIỆN` · `LỚP TÍN HIỆU` (không đứng một mình được, có thể làm thành phần) · `ĐANG CHẠY`.

Bias nền áp cho mọi thí nghiệm dùng cache cổ phiếu: vũ trụ = top-600 hiện tại áp ngược về quá khứ (survivorship bias) — số tuyệt đối lạc quan hơn thật, so sánh tương đối giữa các nhóm đáng tin hơn.

---

## LUẬT ĐÃ CHỐT (distilled rules — chỉ từ bằng chứng đã kiểm chứng 2 thời kỳ)

### RULE-01 — Cổng lấp gap (Khanh yêu cầu "1 rule reliable", chốt 2026-10-30)
**Chỉ xét mua một mã gap-down khi tới giờ đóng cửa nó đã lấp ≥60% cú gap trong chính phiên đó. Mã đóng cửa DƯỚI giá mở cửa (fill <0%) = vùng cấm bắt đáy.**
- Bằng chứng (EXP-02, n=2.725 sự kiện 2025–26, hồi về prev close trong 20 phiên): fill <0% → 55,6% hồi, **26,1% không bao giờ hồi trong 60 phiên**, median hồi 8 phiên · fill 0–30% → 60,7% · 30–60% → 67,6% · **60–100% → 85,4% hồi, chỉ 5,1% chết, median 2 phiên · >100% → 96,2% hồi, 1,4% chết, median 1 phiên**. Đơn điệu tuyệt đối qua 5 bucket.
- Kiểm chứng ngoài mẫu (EXP-03, 2018–22): median fill của nhóm hồi nhanh +32,4% vs nhóm chết −15,9% — cùng chiều, cùng độ lớn với 2025–26 (+35,4 / −16,3).
- Phạm vi trung thực: luật cho XÁC SUẤT hồi, không cho độ lớn lãi (EXP-12: fill càng cao quãng đường còn lại càng ngắn). Là cổng lọc trước mọi quyết định bắt đáy, không phải strategy trọn gói (vào/ra/size vẫn cần luật riêng).

---

## EXP-01 — Đường đi sau gap-down (forward path) · 2026-10-30 · `LỚP TÍN HIỆU`
- **Câu hỏi:** sau một ngày gap-down mạnh, phiên sau đi tiếp hay hồi? Bao lâu thì về lại giá đóng cửa trước gap?
- **Data:** 3.480 sự kiện, 2025-10 → 2026-10 (Nasdaq daily bars, top-600).
- **Kết quả:** T+1 continuation ≈ 50% ở mọi tầng (coin flip). Hồi về prev close trong 20 phiên: WATCH (−3…−5%) 71,5% · STRONG (−5…−8%) 59,6% · EXTREME (≤−8%) chỉ 33,3%; 41% mã EXTREME không hồi trong 60 phiên. Mọi tầng thường quét thêm ~−8% nữa trong 10 phiên đầu.
- **Verdict:** gap càng sâu càng giống tin xấu thật, không phải bán quá đà. Là nền cho mọi thí nghiệm sau.

## EXP-02 — Chân dung nhóm hồi (A) vs nhóm chết (D) · 2026-10-30 · `LỚP TÍN HIỆU` (tài sản đáng tin nhất của tuyến)
- **Câu hỏi:** đặc điểm nào trong ngày gap phân biệt mã hồi ≤5 phiên (A) với mã không hồi trong 60 phiên (D)?
- **Data:** 2.725 sự kiện có đủ 60 phiên sau, 2025–2026.
- **Kết quả:** phân biệt mạnh nhất là hành vi *trong ngày gap*: % gap được lấp (A +35,4% vs D −16,3%), vị trí đóng cửa trong biên ngày (0,68 vs 0,40); fill >100% → 96,2% hồi ≤20 phiên; fill <0% → chỉ 26,1% hồi. Ngược trực giác: **volume tương đối >4x → 48% chết** (phân phối, không phải bắt đáy); mã đã thấp hơn đỉnh 60 ngày >30% chỉ 8,8% chết, mã đang sát đỉnh (≤6%) bị gap → 26,4% chết ("bị đánh úp lúc đang khoẻ nhất").
- **Verdict:** chân dung A = "té nhẹ tự đứng dậy", D = "bị đánh úp lúc đang khoẻ nhất". Bộ đặc điểm này là đầu vào của EXP-04/05 và là thứ đáng tin nhất đã đo được.

## EXP-03 — Kiểm chứng ngoài mẫu 2018–2022 · 2026-10-30 · `SỐNG-CÓ ĐIỀU KIỆN`
- **Câu hỏi:** thống kê hồi phục và chân dung A/D có giữ nguyên ở thời kỳ khác không?
- **Data:** 12.557 sự kiện, Yahoo chart API (split-adjusted), 559 mã, 2018–2022.
- **Kết quả:** tỷ lệ hồi phục theo tầng gần như trùng 2025–26; **11/12 đặc điểm giữ nguyên chiều A vs D**. Ngoại lệ duy nhất: breadth/cụm hệ thống — gap theo cụm hệ thống ở 2018–22 hồi *tốt hơn* (ngược 2025–26).
- **Verdict:** lõi hiện tượng ổn định xuyên thời kỳ; riêng yếu tố breadth/cụm là không ổn định — báo trước cho EXP-07/08.

## EXP-04 — Strategy V1 (vào theo chân dung A, thoát cố định) · 2026-10-30 · `CHẾT`
- **Câu hỏi:** biến EXP-02 thành luật giao dịch trọn vẹn có lãi không?
- **Data/method:** 2018–2022, entry đóng cửa ngày gap theo bộ lọc A đóng băng; exit = hồi prev close / timeout 20 phiên / stop −12%.
- **Kết quả:** 789 lệnh, trung bình **−0,14%/lệnh**, profit factor 0,92.
- **Verdict:** chết vì bất đối xứng payoff — 138 lệnh dính stop ăn hết các lệnh thắng bị chặn trần. Bài học: đặc điểm tốt ≠ strategy tốt; cấu trúc exit quyết định.

## EXP-05 — Strategy V2 / X2G1 + kiểm định độ ổn định · 2026-10-30 · `LỚP TÍN HIỆU` (không đứng một mình)
- **Luật:** entry gap ∈ [−10%,−3%] + fill ≥30% + close_position ≥0,6 + relvol ≤1,5 + cách đỉnh 60 ngày ≤ −10%; exit X2 = bán 50% khi hồi, giữ 50% tới T+20, stop −12%; cổng regime G1 = nghỉ khi SPY < MA200 và SPY 20 phiên < −8%; size 10%/lệnh, tối đa 10 lệnh, 3 lệnh mới/ngày.
- **Kết quả:** Phase A 2018–22: 362 lệnh, +0,54%/lệnh, ròng **+$17.710**/$100k, maxDD −19,98%. Phase B 2025–26: 119 lệnh, +1,04%/lệnh, ròng **+$11.576** (SPY cùng kỳ +13,17%), maxDD −13,71%.
- **Kiểm định ổn định (quyết định):** top 5 lệnh = **117%** lợi nhuận A và **123%** lợi nhuận B; loại năm 2020 khỏi phase A → **−$8.225**. → Không ổn định để chạy độc lập; tối đa là một sleeve vệ tinh nhỏ hoặc lớp tín hiệu phụ. Paper-trading: CHƯA duyệt.

## EXP-06 — Kiểm tra hiệu ứng thứ Sáu · 2026-10-30 · `CHẾT` (không có hiệu ứng)
- **Câu hỏi:** gap-down ngày thứ Sáu có xấu hơn vì rủi ro tin cuối tuần?
- **Kết quả:** hồi ≤20 phiên của sự kiện thứ Sáu = 69,8% — *tốt nhất tuần* (n=675, 2025–26). Lệnh X2G1 vào thứ Sáu mâu thuẫn giữa hai thời kỳ (A: −1,21% n=56; B: +1,90% n=22). Rủi ro thứ Sáu duy nhất là headline cuối tuần, không nằm trong giá.

## EXP-07 — Breadth rửa cực đoan → chỉ số bật (dạng đơn giản) · 2026-10-30 · `CHẾT`
- **Câu hỏi:** ngày ≥10% vũ trụ gap ≤ −3% (hôm nay 30/10: 94/593 = 15,9%) thì SPY các phiên sau có bật mạnh hơn thường?
- **Data:** `breadth_backtest.py`, SPY close-to-close, 2025–26 (397 ngày) + 2018–22 (1.550 ngày).
- **Kết quả:** EXTREME fwd1: −0,44% win 35% (2025–26) — phiên sau thường *rơi tiếp*. Fwd5: +1,24% (2025–26) nhưng **−0,28%** (2018–22; cụm 3/2020 có fwd5 tới −18%). **Nhóm chứng giết giả thuyết:** trong các ngày SPY giảm ≥1%, ngày breadth <10% bật tốt hơn ngày EXTREME ở cả hai thời kỳ (fwd5 +1,49 vs +0,85; +0,47 vs −0,57).
- **Verdict:** breadth cực đoan đo *mức stress*, không đo *điểm đảo chiều*; không phân biệt được bán tháo đơn lẻ với khủng hoảng hệ thống ngay trong ngày.

## EXP-08 — Breadth cực đoan: đơn độc vs trong cụm · 2026-10-30 · `CHẾT` (làm alpha) / giữ làm thước đo regime
- **Câu hỏi:** tách ngày EXTREME *đơn độc* (10 phiên trước không có ngày cực đoan — kiểu hôm nay 30/10) khỏi EXTREME *trong cụm* thì phía nào bật?
- **Data:** `breadth_isolated.py`, phân loại nhân quả (chỉ dùng quá khứ), 2 thời kỳ.
- **Kết quả:** ĐƠN ĐỘC (n=10 + 20): fwd1 −0,71%/−0,15% (win 30%/50%), fwd5 +0,52%/+0,28% — **ngang baseline mọi ngày (+0,51%/+0,24%), tức không có edge nào**. TRONG CỤM: median fwd5/fwd10 dương ở cả hai thời kỳ (+0,71…+0,91% / +2,40…+2,86%) nhưng mean bị con tin bởi bản chất cụm (2025 cụm = correction sắc nét → mean +2,25%; 2020 cụm = khủng hoảng → mean −0,68%).
- **Verdict:** ngày cực đoan đầu tiên không phải đáy (thống kê yếu nhất cho kỳ vọng bật ngay — đúng cảnh vị thế futures paper đang đỏ). Breadth chỉ đáng giữ làm *thước đo regime/stress* (cùng họ với cổng G1), không phải tín hiệu mua.

## EXP-10 — Cấu trúc tương quan cổ phiếu ↔ futures · 2026-10-30 · `LỚP TÍN HIỆU` (hạ tầng đo lường, không phải alpha)
- **Câu hỏi:** tương quan thật giữa cổ phiếu và futures chỉ số là bao nhiêu, có tăng vọt trong ngày stress không, và hedge bằng futures cắt được bao nhiêu rủi ro của một mã?
- **Data:** cache daily 2025–2026 (592 mã vs SPY) + futures thật MES/MNQ Dec26 từ IBKR (249 phiên chung). Số đầy đủ: `reports/corr_stock_futures.json`.
- **Kết quả:**
  - Futures = chỉ số tiền mặt: corr ngày MES futures vs SPY = **0,997** (MNQ vs SPY 0,920 — khác rổ chỉ số). Hai "thị trường" thực chất là một.
  - Một cổ phiếu top-600 điển hình vs SPY: corr toàn kỳ **0,37** (≈14% phương sai là "thuỷ triều", 86% là chuyện riêng của mã). Vs MNQ chỉ 0,16 vì đa số mã không thuộc Nasdaq-100 → chọn sai chỉ số là hedge sai.
  - Rolling-60d corr tại ngày breadth EXTREME (0,23) **không cao hơn** ngày thường (0,29) trong mẫu này — không thấy "tương quan vọt lên 1" ở dữ liệu ngày (cửa sổ 60d pha loãng ngày sự kiện; và xem điểm dưới).
  - GOOGL: vs SPY corr 0,55, **beta 1,09**; hedge bằng futures chỉ cắt **12–17%** biến động ngày — cú nhảy tin riêng (earnings ±12%) áp đảo phần thị trường.
  - **Phát hiện cấu trúc nối EXP-07/08:** ngày 30/10 breadth cực đoan (94 mã ≤ −3%) nhưng SPY chỉ −1,24% → đó là *đống tin xấu riêng lẻ chất cùng ngày* (mùa earnings), không phải sự kiện hệ thống của chỉ số. Đây là lý do breadth không dự báo được cú bật của chỉ số: chỉ số đâu có sập. Breadth cực đoan có 2 loài khác nhau — (a) hệ thống (chỉ số sập theo, kiểu 3/2020) và (b) chất đống tin riêng (30/10/2026) — refinement chưa test: tách breadth theo độ lớn của cú rơi của chính chỉ số.
- **Verdict:** tương quan cổ phiếu–futures là thật nhưng vừa phải và mang tính hạ tầng (dùng để định cỡ hedge + chọn đúng chỉ số + cổng regime), không phải tín hiệu giao dịch. Mọi kỳ vọng "futures dẫn dắt/bù đắp mạnh cho từng mã" đều bị số này bác.

## EXP-11 — Futures "thấy trước": cú định giá qua đêm có quá đà hay thiếu? · 2026-10-30 · `CHẾT` (làm tín hiệu dự báo) / đúng làm hạ tầng thời gian
- **Câu hỏi (Khanh nêu):** futures giao dịch gần 24h nên có biến là futures thấy trước cổ phiếu — vậy cú rơi qua đêm của futures thường *quá đà* (sáng hồi) hay *chưa đủ* (sáng rơi tiếp)?
- **Bằng chứng sống cùng ngày:** 04:04 ET 30/10 NQ futures đã −2,2% (trước mở cửa 5,5 tiếng); earnings GOOGL chiều thứ 5 được futures/after-hours định giá suốt đêm, sáng thứ 6 cổ phiếu mở cửa −11,7% đúng như đã định. Futures thấy trước là THẬT — về mặt thời gian.
- **Data/method:** tách mỗi ngày SPY thành gap qua đêm (open/prev close = sản phẩm của Globex) và phần trong phiên (close/open); corr + thống kê theo nhóm gap, 2 thời kỳ (603 + 1.549 ngày). Số: `reports/futures_lead.json`.
- **Kết quả:** corr(gap, phần còn lại của phiên) = **−0,10 / +0,06** (đổi dấu giữa hai thời kỳ, độ lớn ~0). Ngày gap ≤ −1%: trong phiên +0,22% win 57% (2025–26) nhưng chỉ +0,08% win 52% (2018–22); ngày hôm sau ~0 ở cả hai. Corr(gap, ngày tiếp theo) cũng đổi dấu (+0,17 / −0,14).
- **Verdict:** futures thấy trước vì nó *thức* trước, không phải vì nó *biết* trước — tới giờ mở cửa, tin đã nằm trọn trong giá, không còn phần "quá đà" để fade hay "thiếu" để đuổi ở cấp chỉ số. Lợi thế của futures là **thời gian** (được hành động trong Globex bằng chính futures — việc raits đang làm; và làm chuông báo sớm cho phiên cổ phiếu — việc premarket/open scan đang làm), không phải lợi thế dự báo so với giá mở cửa.
- **Addendum v2 (đo lại theo lệnh Khanh, data futures THẬT từ IBKR — `ib_futures_lead.py`, ES+NQ ghép kỳ hạn, nến 30 phút, 335 phiên 2025-06-24→2026-10-29; số: `reports/futures_lead_v2.json`):** corr(qua đêm, cả phiên) = **−0,06 (ES) / −0,02 (NQ)** → kết luận v1 GIỮ NGUYÊN trên data khắt khe nhất. Điểm mới mà nến ngày không thấy được: sau đêm đỏ ≤ −1%, **giờ đầu phiên bật +0,28% win 83% (ES, n=12) / +0,23% win 70% (NQ, n=27)**, rồi phần còn lại của phiên trả lại gần hết (win 41–42%) → cú bật có thật nhưng nhỏ, dồn ở giờ đầu và tàn nhanh; n nhỏ nên chỉ là *ứng viên thành phần* (vd: không bán tháo vào giờ đầu sau đêm đỏ), chưa phải strategy. Đêm xanh ≥ +1% thì giờ đầu hơi fade (−0,05/−0,08%) — đối xứng yếu.
- **Sổ lệnh giấy (live paper log, bắt đầu theo lệnh Khanh "coi trước tối nay"):** #1 · phiên 30/10/2026: ES qua đêm −1,09% ✓ điều kiện, NQ −2,60% ✓ → giờ đầu **−0,44% cả hai** → 1 MES **−$168**, 1 MNQ **−$252** (tổng đêm đầu: −$420). Thuộc nhóm 17–30% thất bại trong backtest — ngày bán tiếp xuyên giờ đầu. Cộng dồn: 0 thắng / 1 đêm.

## EXP-14 — Rổ 4 chỉ số: đa dạng hoá có cứu được cú bật giờ đầu không? (2026-10-31)
- **Câu hỏi:** áp luật EXP-11 (đêm đỏ ≤ −1% của chính chỉ số → long giờ đầu) lên cả ES/NQ/YM/RTY thì sao?
- **Cách làm:** `ib_futures_basket.py` — kéo thêm YM (CBOT) + RTY (CME) ghép kỳ hạn 30 phút cùng cửa sổ 335 phiên với ES/NQ; tiền quy theo micro (MES $5, MNQ $2, MYM $5, M2K $5)/điểm.
- **Từng chỉ số:** ES +0,28% win 83% (n=12) · NQ +0,23% win 70% (n=27) · YM +0,14% win 60% (n=10) · RTY +0,28% nhưng win chỉ **54%** (n=24 — mean dương nhờ vài cú bật lớn, còn lại tung xu; small-cap giật nhất).
- **Tương quan lợi suất giờ đầu:** ES–NQ **0,88** (gần như cùng một cửa), NQ–YM 0,28 (độc lập nhất), cặp còn lại 0,50–0,68 → rổ 4 ≈ **1,5–2 cửa độc lập**, không phải 4.
- **Cách A (đủ điều kiện là đánh, 1 micro):** 38 đêm · TB **+$223/đêm** · tổng +$8.468 (~$510/tháng) · nhưng chỉ **53% đêm dương** · đêm xấu nhất **−$2.358** (đêm hệ thống: cả rổ kích hoạt và đào tiếp cùng nhau — thua lỗ TẬP TRUNG đúng vào đêm đông cửa nhất).
- **Cách B (chỉ khi CẢ 4 cùng đỏ ≤ −1%):** 6 đêm · TB +$1.256/đêm · 83% đêm dương · tổng +$7.534 ≈ tổng của A với 1/6 số đêm → chất lượng dồn ở đêm washout hệ thống thật; nhưng **n=6 = cỡ giai thoại**, và đêm xấu nhất cũng chính là −$2.358.
- **Live 30/10 theo rổ:** YM qua đêm −0,24%, RTY −0,74% → **không đủ điều kiện, luật không đánh** (đúng thiết kế — giờ đầu của chúng cũng đỏ −0,49%/−0,71%; nếu đánh bừa ngoài luật: −$1.285 MYM / −$100 M2K). Sổ giấy giữ nguyên −$420.
- **Kết luận:** rổ 4 KHÔNG làm luật an toàn hơn (tương quan cao, lỗ dồn vào đêm cả rổ cùng kích hoạt); giá trị thật = thêm đêm đủ điều kiện qua RTY/YM + gợi ý cách B đáng kiểm chứng trên mẫu dài hơn.
- **Thẻ:** ỨNG VIÊN THÀNH PHẦN (cách B cần mẫu lớn) / rổ-naive BỊ LOẠI như lá chắn rủi ro.
- **Tiềm năng strategy:** nếu cách B đứng vững trên mẫu 2023–2024 (kéo thêm kỳ hạn cũ), nó thành module "đêm washout hệ thống" hiếm nhưng đậm; cách A chỉ đáng ở cỡ micro thăm dò.
- **Addendum tháng gần nhất (lệnh Khanh "kéo data 1 tháng lại đây", `futures_last_month.py` — 22 phiên tháng 10/2026, neo đo đã đối chiếu khớp lệnh live 30/10 −$168/−$252):** tháng THÙ ĐỊCH với luật: 7 đêm có cửa đủ điều kiện, chỉ **1 đêm thắng** (15/10 NQ +$140), rổ A tổng **−$1.886**; từng đêm: 7/10 RTY −$26 · 14/10 RTY −$17 · 22/10 NQ −$313 · 23/10 YM −$1.175 · 29/10 NQ −$76 · 30/10 ES+NQ −$420. Cách B: 0 đêm. Theo % mọi đêm thua đều −0,12…−0,53% (cùng cỡ backtest) — tháng 10/2026 là chuỗi sáng-bán-tiếp, regime đối nghịch kéo dài cả tháng, thứ mà trung bình 335 phiên đã giấu.
- **Lỗi thiết kế phát hiện từ addendum:** "1 micro mỗi cửa" KHÔNG phải cỡ đều — danh nghĩa MYM ≈ $262k (5$ × 52k điểm) so với MES $38k / MNQ $58k / M2K $14k → rổ theo $ thực chất là cược Dow gấp ~4,5–18 lần các cửa khác; đêm 23/10 (−0,45% như mọi đêm thua khác) thành −$1.175 chỉ vì điểm Dow to. Mọi bản rổ sau này phải cân theo danh nghĩa/% thay vì đếm hợp đồng, hoặc bỏ YM (stats yếu nhất: +0,14%/win 60%).

## EXP-12 — Phân rã X2G1 theo mức fill lúc vào lệnh · 2026-10-30 · kết quả: cổng fill ≥30% là quá rộng
- **Câu hỏi (Khanh chất vấn):** mã đã lấp 70–80% gap trong phiên thì vào lệnh còn lời gì nữa? Tách 481 lệnh X2G1 đã backtest theo bucket % fill tại giá đóng cửa ngày vào.
- **Kết quả (kỳ vọng ròng/lệnh):** fill 30–50%: **+0,40% (A) / +1,84% (B)**, median dương cả hai thời kỳ, win 55%/72% — bucket lành nhất. 50–70%: +0,97% / −1,66% (đổi dấu theo thời kỳ). **70–90%: −0,66% / +0,18% — bucket yếu nhất** (đúng bucket của EME fill 84% phiên 30/10). >90%: mean +0,74%/+1,98% nhưng median ÂM cả hai (−0,80%/−2,46%) — vài lệnh chạy xa gánh cả bucket.
- **Verdict:** linh cảm của Khanh đúng — fill 70–90% là vùng chết của luật hiện tại: đường tới mốc hồi còn quá ngắn mà xu hướng đi tiếp không bù nổi. Vùng fill 30–50% mới là nơi xác suất hồi và quãng đường còn lại cân nhau. Cổng X2G1 trong cron chốt phiên VẪN giữ nguyên bản đóng băng (chưa có lệnh sửa); phát hiện này là ứng viên sửa luật: ưu tiên/loại trừ theo bucket fill khi Khanh phán.

## EXP-13 — Giải phẫu ngày 23h của futures: phiên Á / Âu / Mỹ · 2026-10-31 · `LỚP TÍN HIỆU` (bản đồ thời gian, không phải tín hiệu hướng)
- **Câu hỏi (Khanh nêu):** futures chạy 23/24 — ban ngày giờ VN (phiên Á) có gì trong đó không? Cú định giá qua đêm xong từ mấy giờ?
- **Data:** `ib_futures_segments.py`, ES/NQ nến 30' ghép kỳ hạn (cache `data_cache_futures/`), 330/326 ngày 2025-06→2026-10. Đoạn: Á = 18:00 ET hôm trước → 03:00 ET (~06:00–15:00 ICT) · Âu = 03:00 → 09:30 ET · Mỹ giờ đầu · Mỹ còn lại. Số: `reports/futures_segments.json`.
- **Kết quả:** (1) Phiên Á là phiên thật: độ lệch chuẩn đoạn 0,31% (ES) / 0,47% (NQ) — ngang phiên Âu, ~60% phiên Mỹ; corr(Á, tổng qua đêm) = **+0,68/+0,73** → tới 15:00 ICT, khoảng *một nửa* câu chuyện qua đêm (theo phương sai) đã viết xong, Âu viết nửa còn lại. (2) Corr giữa các đoạn ≈ 0 (Á→Âu −0,06/+0,04; Á→Mỹ −0,07/−0,04): hướng của phiên Á **không nói gì** về phiên sau — mỗi phiên tự định giá tin của nó. (3) Đêm đỏ ≤ −1%: chân Âu âm 100% số lần (n=30 gộp) — đêm đỏ lớn chưa từng là sự kiện một mình phiên Á, Âu luôn xác nhận. (4) Mẫu giờ đầu Mỹ bật sau đêm đỏ **lặp lại lần 3** ở cách cắt độc lập này: US1 +0,23% win 78% (ES) / +0,11% win 67% (NQ).
- **Verdict:** ban ngày ICT là cửa sổ *thông tin* thật (thấy nửa cú định giá trước giờ Mỹ 6,5 tiếng) nhưng không phải nguồn tín hiệu hướng. Dùng phiên Á để chuẩn bị và canh Globex, không để đoán đoạn sau.

## EXP-09 — Lọc A vs D bằng thông tin premarket (+ quỹ đạo futures) · 2026-10-31 · `CHẾT` (làm đường vào lệnh sớm)
- **Câu hỏi:** chỉ với thông tin lúc 07:00/08:00/09:00 ET ngày gap (trước khi có nến đóng cửa), phân biệt được nhóm hồi A với nhóm chết D không? Vào lệnh ngay giá mở cửa có thắng nổi luật chờ đóng cửa của X2G1?
- **Data:** kéo xong **1.044/1.048** sự kiện (thiếu AZN 20/01, TEVA 26/01 + 21/07, TMO 23/04 — HMDS không có premarket, toàn ADR); bảng đặc trưng 1.033 sự kiện, **786 nhãn đầy đủ** (n_forward ≥ 60). Fit trên train 2025-10→2026-04 (n=440), test nguyên vẹn 2026-05→2026-10 (n=346); phí 0,15%/chiều. Script `premarket_features.py` + `premarket_analysis.py`; số: `reports/premarket_features.csv`. (ret_tN trong event record = lợi suất tính từ GIÁ ĐÓNG CỬA ngày gap — đã kiểm chứng tay với AJG.)
- **(1) Hiệu chuẩn pre-gap:** premarket LẠC QUAN hơn gap thật và hội tụ dần — 07:00 lệch +2,22pp (MAE 2,67; 27% trong ±1pp) · 08:00 +1,67pp (MAE 2,24; 35%) · 09:00 +0,65pp (MAE 1,27; 57%) · 09:29 −0,06pp (MAE 0,33; 96%). → 08:00 biết gap ±2pp kèm hiệu chỉnh −1,7pp: đủ chuẩn bị, không đủ định cỡ.
- **(2) Phân biệt A/D đơn biến (AUC, nhãn đầy đủ):** mạnh nhất = độ sâu pre-gap 09:29 (**0,686**; median A −6,0% vs D −7,3%) + đáy premarket pre_low_gap (0,653) — chính là "gap nông hồi tốt hơn" mà EXP-01 đã biết từ gap mở cửa, không phải thông tin mới. Quỹ đạo gap traj_07_09 **0,458 (ngược dấu kỳ vọng)**, traj_08_0929 0,565 yếu; hồi từ đáy premarket 0,519 (median A = D); giờ có giao dịch đầu tiên ~0,45–0,52.
- **(3) Khối lượng premarket: chết.** AUC 0,486–0,504; phân vị không đơn điệu (Q2 37%A/23%D tốt nhất, Q4 22%/32%, Q1 27%/35%) — không có tín hiệu đơn điệu dùng được.
- **(4) Vào mở cửa vs chờ đóng cửa** (thước chung: hồi về prev close nếu ≤20 phiên, else đóng T+20, trừ phí): train open +0,76% vs close −0,08% → **test open −1,50% vs close −1,09%** — lợi thế vào sớm lật theo thời kỳ; toàn mẫu cả hai mean âm nhẹ, median đều ~+5% (đa số hồi đẹp, thiểu số thảm hoạ ăn mean — đúng hình dạng của cả tuyến).
- **(5) Bộ lọc fit trên train** (traj_08_0929 ≥ −1pp ∧ rec_from_low_0929 ≥ 1% ∧ pre_gap_0929 ≥ −12%; train n=104, +1,30%) → **test n=82: −0,13%**; thành phần A 38% vs nền 34%, D 29% vs 31% — gần như không hơn nền; recall A 26%. **Biến thể futures tệ hơn trên test** (nq_bounce −0,66%, nhiễm D 35%; nq_calm −0,38%); đơn biến nq_overnight 0,428 / nq_bounce 0,451 (<0,5 — "nước yên mới nhảy" bị bác ở dạng cổng lọc).
- **Kết luận:** premarket không tách A/D đủ tin cậy để vào sớm; giá trị thật = vận hành (biết cỡ gap từ 08:00 kèm hiệu chỉnh). Nhánh đo cuối cùng còn mở của tuyến gap đóng lại — tài sản bền vẫn là RULE-01/EXP-02 + ứng viên cú bật giờ đầu EXP-11/14 (đang qua tháng thù địch).

## EXP-15 — Luật vào lệnh trong phiên trên mã gap-down (đánh nhanh, ra ngay trong ngày) · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh lệnh 2026-11-02):** premarket đã chết (EXP-09) cho đường vào sớm đa phiên — nhưng hành vi *đầu phiên RTH* trên chính mã gap có cho luật vào lệnh trong ngày nào sống được không? (Khanh đòi "đánh nhanh trong ngày" từ 2026-10-31.)
- **Data:** cache `data_cache_premarket/` — nến 1 phút 04:00–20:00 ET đã kéo cho EXP-09 (1.044 sự kiện), cắt đoạn RTH 09:30–16:00 (391 nến/sự kiện). Tập đo = giao của bảng đặc trưng 1.033 sự kiện với cache. Train 2025-10-31→2026-04-30 / test 2026-05-01→2026-10-29 (cùng EXP-09). Phí 0,15%/chiều. KHÔNG có OOS 2018–2022 (IBKR không cho nến 1 phút xa hơn ~1 năm) — rủi ro lật thời kỳ như EXP-09 là có thật, ghi trước.
- **Luật đóng băng (vào tại giá đóng của nến mốc, ra tại giá đóng cửa phiên; fill(t) = (giá(t) − open)/(prev_close − open)):**
  - B0 (cơ sở): mua mở cửa 09:30 → ra đóng cửa, mọi sự kiện.
  - R1: 09:45 giá ≥ giá mở cửa mới mua → ra đóng cửa.
  - R2: 10:00 fill ≥ 30% mới mua → ra đóng cửa.
  - R3: 10:00 fill ∈ [30%, 70%] mới mua → ra đóng cửa.
  - R4: B0 + cổng premarket |pre_gap_0929 − gap thật| ≤ 1pp.
- **Chuẩn phán ghi trước:** luật chỉ "dùng được" khi test kỳ vọng ròng > 0 VÀ thắng B0 trên cùng tập sự kiện nó chọn (matched-B0). Không đạt = CHẾT hoặc yếu, ghi nguyên số.
- **Kết quả** (`intraday_analysis.py`, số: `reports/exp15_intraday.json`): dùng được **1.033/1.033** sự kiện (cache đủ 100%); kiểm chứng chéo nến vs bảng đặc trưng: median |open − entry_open| = 0,000%, |close − entry_close| = 0,013% — dữ kiện sạch. (Lần chạy đầu R4 ra n=0 vì lỗi đơn vị của chính script: pre_gap_0929 dạng thập phân vs gap_pct dạng % — đã sửa và chạy lại, đúng bài học không trộn đơn vị.)
  - **B0 (mua mở cửa → đóng cửa):** train **+0,575%** (win 56,1%, n=440) → test **−0,346%** (win 45,5%, n=593). Đường cơ sở tự nó cũng lật dấu theo thời kỳ — cùng bệnh EXP-09 mục (4).
  - **R1 (09:45 ≥ open mới vào):** train +0,062% (n=267) vs matched-B0 **+2,128%** · test **−0,518%** (n=300) vs matched **+1,369%**. FAIL cả hai vế.
  - **R2 (10:00 fill ≥30%):** train −0,054% (n=106) vs matched **+4,233%** · test **−1,049%** (n=117) vs matched **+2,719%**. FAIL.
  - **R3 (10:00 fill 30–70%):** train −0,306% (n=75) vs matched **+3,078%** · test **−1,356%** (n=95) vs matched **+1,842%**. FAIL — bucket fill "lành" của EXP-12 không cứu được khi vào lệnh lúc 10:00.
  - **R4 (cổng premarket khớp ≤1pp):** chọn 412/440 train và 577/593 test — cổng gần như không lọc gì (khớp EXP-09: 09:29 đã 96% trong ±1pp); kết quả = B0 (+0,492% / −0,348%). FAIL theo chuẩn (test âm).
- **Phát hiện lõi:** thông tin đầu phiên là THẬT — điều kiện ở 09:45/10:00 chọn đúng tập sự kiện mà mua-từ-mở-cửa ăn +1,4% tới +4,2% — nhưng cú hồi **nằm gần hết trong 15–30 phút đầu**: tới lúc điều kiện xác nhận được, giá đã thu xong phần hồi đó. Vào lệnh bằng xác nhận = trả toàn bộ edge để mua sự chắc chắn. Mọi luật phía-vào (entry-side) trong phiên trên mã gap đều chết ở đây.
- **Verdict:** `CHẾT` cho luật vào lệnh trong phiên. Ảnh gương chưa đo (KHÔNG thuộc spec đóng băng, không chạy lén): mua ở mở cửa + dùng mốc 09:45/10:00 làm luật *cắt* vị thế xấu (exit-side) — ứng viên một thí nghiệm riêng, chưa đánh số.

## EXP-16 — Gap-UP: nhảy lên ở mở cửa thì đi tiếp hay quay đầu lấp gap? · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh lệnh 2026-11-02, sau khi thấy scanner chỉ săn phía rơi):** nửa còn lại của thị trường — mã gap-UP ≥ +3% ở mở cửa — có gì dùng được không? Hệ chưa từng đo hướng này.
- **Data:** cache nến ngày có sẵn `data_cache_2025_2026/` (593 mã, thời kỳ B) + `data_cache_2018_2022/` (594 mã, thời kỳ A = ngoài mẫu so với B). Sự kiện: open/prev_close − 1 ≥ +3%, close ngày gap ≥ $10. Tầng gương: WATCH +3…+5% · STRONG +5…+8% · EXTREME ≥ +8%. **Survivorship bias NẶNG hơn phía rơi:** universe là top-600 của hôm nay — mã gap-up rồi chết đã rớt khỏi vũ trụ, số phía lên bị thổi phồng; mọi kết quả phải đọc với cảnh báo này.
- **Đo 3 phần, luật đóng băng trước khi chạy:**
  - (A) Đường đi (mô tả, gương của EXP-01): lợi suất từ giá đóng cửa ngày gap tại T+1/T+5/T+20; % gap bị LẤP (close quay xuống ≤ prev_close) trong ≤5/≤20/≤60 phiên; % giữ gap >20 phiên; excursion lên/xuống sâu nhất 10 phiên.
  - (B) Luật giao dịch (phí 0,15%/chiều): G0a mua đóng cửa ngày gap → ra T+5 · G0b mua đóng cửa → ra T+20 · G1 mua giá mở cửa → ra đóng cửa cùng ngày (đà trong phiên). Báo cáo mean/median/win theo tầng × thời kỳ.
  - (C) Đặc trưng (mô tả, gương EXP-02): nhóm GIỮ gap (không lấp ≤20 phiên) vs nhóm LẤP — so median vị trí đóng cửa trong biên ngày gap, rel_volume ngày gap (vs TB 10 phiên trước), khoảng cách giá đóng cửa so với đỉnh 60 phiên trước ngày gap.
- **Chuẩn phán ghi trước:** luật chỉ `SỐNG-CÓ ĐIỀU KIỆN` khi kỳ vọng sau phí > 0 ở CẢ HAI thời kỳ và median không sập; dương một thời kỳ = yếu/chưa đủ; phần (A)/(C) chỉ là mô tả, không tự thành luật.
- **Kết quả** (`gapup_backtest.py`, số: `reports/exp16_gapup.json`): n = **14.145 sự kiện (A)** / **5.796 (B)**.
  - **(A) Đường đi:** T+1 lật thời kỳ (A −0,31% win 47% · B +0,82% win 55%) — không có hiệu ứng ngày-hôm-sau ổn định. **Đa số gap-up bị LẤP:** close quay ≤ prev_close trong ≤20 phiên ở 57% (A) / 55% (B); EXTREME giữ tốt nhất (bị lấp chỉ 37%/30%). Excursion 10 phiên sau: median lên +6,0%/+7,4%, xuống −5,5%/−5,0% — giữ 20 phiên là phải chịu nhịp xuống ~−5% giữa đường.
  - **(B) Luật (sau phí; nền = kỳ vọng T+5/T+20 của MỌI ngày giao dịch trong cùng cache, cùng công thức — A nền T+20 ròng +0,85%, B +2,09%):**
    - **G1 (mua mở cửa → đóng cửa cùng ngày): CHẾT cả hai thời kỳ** — A −0,05% (win 47%) · B −0,64% (win 41%). Ngày gap-up thường mờ dần trong phiên; mua giá mở cửa là trả tiền cho màn ăn mừng đã xong.
    - **G0a (đóng cửa → T+5): FAIL** — A −0,41% (excess vs nền −0,40) · B +1,11% (excess +0,83): excess lật dấu theo thời kỳ.
    - **G0b (đóng cửa → T+20): ĐẠT chuẩn** — A **+2,70%** (excess **+1,85**) · B **+5,27%** (excess **+3,18**); median vượt nền cả hai (A +1,78 vs +1,15 · B +3,02 vs +1,42), win 57%/60%. Ở B đơn điệu theo tầng (WATCH +4,87 < STRONG +5,93 < EXTREME +6,32 số thô). Hình dạng phân phối: đa số lấp gap, thiểu số chạy rất xa gánh kỳ vọng — gương của phía rơi.
  - **(C) Đặc trưng GIỮ vs LẤP (nhất quán cả hai thời kỳ):** close_pos median 0,67/0,51 vs 0,45/0,39 · rel_vol 1,34/1,37 vs 1,19/1,14 · dist_high60 −11,2/−4,9% vs −14,7/−10,7% · gap median nhỉnh hơn (4,5/4,6% vs 4,0%). Đối xứng gương với EXP-02 phía rơi: ngày sự kiện đóng mạnh + volume thật + gần đỉnh = sự kiện chất lượng ở cả hai chiều.
- **Verdict:** **G0b `SỐNG-CÓ ĐIỀU KIỆN` (yếu)** — ô duy nhất trong tuyến gap-up đạt chuẩn đóng băng. Điều kiện đọc: (1) excess đo trên cùng universe survivorship nên bias bị triệt phần lớn, nhưng hiệu ứng chọn-lọc-mã-đang-thắng có thể còn dư — chưa phải bằng chứng sạch tuyệt đối; (2) sự kiện chồng lấp mạnh (một mã gap nhiều ngày trong một đợt chạy, cửa sổ 20 phiên đè nhau) → n độc lập thật nhỏ hơn nhiều so với 14k/5,8k; (3) tiền chậm 20 phiên, chưa đo biến thể stop/exit nào; (4) muốn lọc G0b bằng đặc trưng (C) phải đăng ký EXP-17 riêng với cổng đóng băng từ (C), cấm vặn trên chính dữ liệu này. G1 và G0a: `CHẾT`.

### Kiểm tra cohort cho G0b (bổ sung EXP-16, tối 2026-11-02 — Khanh nghi "too good to be true")
Đơn vị cược thật là 1 ĐÊM (cohort), không phải 1 sự kiện (`gapup_cohort_analysis.py`, số: `reports/exp16_cohort_check.json`): Era A: 1.353 cohort, mean **+1,37%** (thấp hơn hẳn event-level +2,70% — edge era A dồn vào các đêm cụm lớn), median +1,15%, thắng 56,2%, t=4,83, hai nửa kỳ đều dương (+1,67/+1,08). Era B: 369 cohort, mean **+4,86%**, median +4,22%, thắng 70,2%, t=8,72, hai nửa +4,34/+5,39. Top-10 đêm chỉ chiếm 21–24% tổng lãi → KHÔNG phải vài đêm kéo. Nhưng sd cohort ~10,5% cả hai era: cohort tệ nhất **−61%** (13/02/2020, ngay trước sập COVID; đêm đông nhất 447 mã) và −31% (era B) — mỗi đêm là một cược dao động dữ, trung bình chỉ hiện hình sau hàng trăm đêm. **Nghi phạm chưa xử được: survivorship** (cả hai cache là top-600 của 2026; mã gap-up rồi chết/delisted vắng mặt) + winner's curse cấp chương trình (G0b là ô đẹp nhất trong 19 thí nghiệm). Thuốc giải duy nhất đang chạy: forward paper (vũ trụ lấy tại thời điểm vào lệnh, không nhìn trước).
- **Concentration risk (Khanh hỏi 02/11 — `gapup_concentration.py`, số: `reports/exp16_concentration.json`; sim danh mục theo đúng luật phiếu: pot $10.000, $500/đêm chia đều, ra sau 20 phiên, phí 0,3%):** Theo MÃ: thấp — mã đóng góp lãi nhất chiếm 2,4% (A, MRNA) / 8,3% (B, SNDK); top-10 mã 17,2% / 34,6% (era B tập trung vào chùm AI-hardware qua mặt mã vì cache không có field ngành — ngành = chưa đo). Theo ĐÊM: era A top-10% đêm chiếm **150%** tổng lãi cohort (90% đêm còn lại gộp lại ÂM — lãi era A là hiện tượng của top-decile đêm); era B top-10% đêm = 50,8%. Đêm ≤3 mã (cược đơn mã gần như trọn $500): 46,8% số đêm (A) / 20,3% (B); median đêm chỉ 4/8 mã. Theo DANH MỤC: sim era A +97,8%/5 năm nhưng maxDD **−24,3%**, cửa sổ 20 phiên tệ nhất −23,5%, underwater dài nhất **305 phiên**; era B +89,3%, maxDD −8,0%, underwater ≤104 phiên. Vị thế đồng thời đỉnh 2.067 (A) / 764 (B) — trên pot $10k là bụi vị thế, tiền thật không thi hành nổi toàn độ rộng (paper thì được); chạy tiền thật trên tập con sẽ đổi thống kê.
- **Thang cỡ lệnh (núm rủi ro, không phải luật mới — `gapup_sizing_ladder.py`, số: `reports/exp16_sizing_ladder.json`):** pot $10.000, sim y hệt: cohort $500 → A +97,8%/DD −24,3% · B +89,3%/−8,0% | $375 → A +73,3%/−19,7% · B +67,0%/−6,8% | $300 → A +58,7%/−16,6% · B +53,6%/−6,0% | $250 → A +48,9%/−14,3% · B +44,7%/−5,3% | $200 → A +39,1%/−11,9% · B +35,7%/−4,5%. DD co gần tuyến tính theo cỡ; THỜI GIAN dưới nước không co (305 phiên era A ở mọi cỡ — độ sâu là chuyện tiền, thời lượng là chuyện tape). Khanh chốt trần chịu đựng: DD > 20% là không ai chịu nổi (02/11) → điểm khớp có đệm an toàn: **$300/đêm** (tương đương pot làm việc $6.000/$10.000, DD era xấu đo được −16,6%, chừa ~3,4 điểm % cho tương lai tệ hơn mẫu).
- **Hiệu chỉnh survivorship (Khanh phản biện đúng 02/11):** thiên lệch này chỉ nặng khi universe bị lọc theo kết quả (vd top mega-cap hôm nay soi về quá khứ) hoặc cụ thể hoá hẹp; top-600/$2B+ là vùng nhẹ — turnover chủ yếu là trôi cỡ vốn hoá ở biên, mã chết-hẳn ở cỡ này hiếm, và mã bị M&A (thoát ở giá premium) cũng vắng mặt nên thiên lệch một phần hai chiều. Ước lượng còn lại: vài phần mười %/lệnh là cùng — không giải thích nổi excess +2,79 và cũng không phải nguyên nhân era A mỏng (cái đó do ghép đôi theo đêm). Thứ hạng nghi phạm sau hiệu chỉnh: (1) phụ thuộc regime A↔B, (2) concentration theo đêm, (3) survivorship (bậc hai), (4) winner's curse.
- **Bootstrap (10.000 lần lấy mẫu lại theo cohort, seed 42 — `gapup_bootstrap.py`, số: `reports/exp16_bootstrap.json`):** Era B: RAW mean +4,86% CI95 [+3,79; +5,96], P(≤0) = 0,0%; EXCESS ghép đôi theo đêm (trừ nền của chính đêm đó) **+2,79%** CI95 [+1,76; +3,81], P(≤0) = 0,0%. Era A: RAW +1,37% CI [+0,83; +1,93]; EXCESS ghép đôi chỉ **+0,54%** CI95 [+0,08; +1,00], P(≤0) = 1,1% — era cũ excess thật nhưng MỎNG, sát hoà vốn ở biên dưới (thấp hơn nhiều event-level +1,85 vì ghép đôi theo đêm loại hiệu ứng đêm-beta và trọng số cohort). Phân phối paper-60-đêm (RAW): nếu điều kiện như era B, P(âm) ≈ 0,02%; như era A, P(âm) = 15,5% — paper cần đủ ~60 đêm và một kết quả âm nhẹ ở tape xấu chưa đủ giết. **Giới hạn của bootstrap: nó chỉ đo sai số lấy mẫu quanh một tâm có thể đã lệch vì survivorship — CI đẹp không rửa được thiên lệch dữ kiện.** Số lập kế hoạch thận trọng: excess +0,5%/cohort (era A) ≈ +$2,7 trên cohort $500.

## EXP-17 — Luật CẮT sớm trong ngày trên mã gap-down (phía thoát lệnh của EXP-15) · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh duyệt 2026-11-02):** EXP-15 giết mọi luật *vào* trong phiên, nhưng để lại một cửa gương: tập mã nằm dưới giá mở cửa ở mốc 09:45 rơi tiếp trung bình −2,1% tới đóng cửa (test). Nếu vào hết ở mở cửa rồi *cắt* tập đó ngay tại mốc, giữ mã khỏe tới đóng cửa, kỳ vọng có lật dương không?
- **Data:** y hệt EXP-15 — cache nến 1 phút `data_cache_premarket/` + bảng đặc trưng 1.033 sự kiện; train ≤ 2026-04-30 / test ≥ 2026-05-01; phí 0,15%/chiều. Giới hạn giữ nguyên: chỉ 1 năm dữ kiện, không có OOS 2018–2022 cho nến 1 phút — kể cả khi đạt, cấp tối đa là "yếu".
- **Luật đóng băng (vào tại giá mở cửa 09:30 cho MỌI sự kiện; ra tại giá đóng của nến mốc hoặc giá đóng cửa phiên):**
  - B0 (cơ sở, số EXP-15 phải tái lập y hệt): giữ tất cả tới đóng cửa. Train +0,575% (n=440) · test −0,346% (n=593).
  - X1: mốc 09:45 — giá < giá mở cửa → thoát tại 09:45; còn lại giữ tới đóng cửa.
  - X2: mốc 10:00 — cùng luật với mốc 10:00.
- **Chuẩn phán ghi trước:** luật chỉ "dùng được" khi test kỳ vọng ròng > 0 VÀ thắng B0-test; đồng thời báo riêng tập bị cắt (lỗ tại mốc cắt vs lỗ nếu giữ tới đóng cửa) để thấy cơ chế có đúng như giả thuyết không.
- **Kết quả** (`intraday_cut_analysis.py`, số: `reports/exp17_intraday_cut.json`): B0 tái lập Y HỆT EXP-15 (train +0,575% n=440 · test −0,346% n=593) — dữ kiện khớp tuyệt đối.
  - **X1 (cắt 09:45):** train +0,373% · test **−0,398%** — test âm và thua B0-test. FAIL.
  - **X2 (cắt 10:00):** train +0,332% · test **−0,516%** — tệ hơn X1 (chờ lâu hơn = cắt sâu hơn). FAIL.
  - **Cơ chế — giả thuyết chết ở đây:** tập bị cắt ở test (n=293) lỗ tại điểm cắt **−2,207%**, trong khi giữ tới đóng cửa chỉ lỗ **−2,102%**: sau 09:45 tập "xấu" không rơi tiếp, thậm chí hồi nhẹ +0,1pp. Train còn rõ hơn: cắt −2,336% vs giữ −1,821%. Tức là tập thua lỗ đã rơi *gần hết trong 15 phút đầu* (từ mở cửa tới 09:45 là −2,21% trên tổng −2,10% cả ngày) — cắt ở 09:45 là khoá lỗ ở đáy cục bộ, không tránh được gì.
- **Verdict:** `CHẾT`. Kết luận gộp EXP-15+16+17: trên mã gap, **15 phút đầu chứa cả thông tin lẫn toàn bộ cú di chuyển** — mã tốt thu phần hồi và mã xấu chịu phần lỗ đều trong cửa sổ đó; sau 09:45 cả hai tập đều đi ngang quanh giá đã chốt. Không còn cấu hình trong-ngày nào (vào, ra, hay cắt) có gì để khai thác trên tuyến này. Sổ intraday cổ phiếu gap đóng ở đây.

## EXP-18 — Đào strategy TRONG 15 phút đầu trên mã gap-down (excavation pass) · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh lệnh 2026-11-02):** EXP-15/17 kết luận 15 phút đầu chứa cả thông tin lẫn cú di chuyển, và mọi mốc ≥09:45 đều quá muộn. Vậy vào lệnh *bên trong* cửa sổ đó — 09:31 tới 09:40 — bằng thông tin từng phần lúc đó, có bắt được phần nào không?
- **Data:** y hệt EXP-15/17 (cache 1 phút, 1.033 sự kiện gap-down; train ≤ 2026-04-30 / test ≥ 2026-05-01; phí 0,15%/chiều; vào tại giá đóng của nến tín hiệu, ra tại đóng cửa phiên). Phạm vi: chỉ phía gap-down (không có cache 1 phút cho gap-up).
- **5 luật đóng băng (mỗi luật bám một cơ chế đã đo, không quét tham số):**
  - M1 (sức sớm): 09:35 giá ≥ open → vào.
  - M2 (nến đầu tiên): nến 09:30 đóng ≥ open → vào tại giá đóng nến đó (~09:31).
  - M3 (nhúng rồi giành lại): trong 09:31–09:40, nến đầu tiên đóng ≥ open SAU khi đã có nến đóng < open → vào.
  - M4 (phá biên 5 phút đầu): trong 09:35–09:44, nến đầu tiên đóng > high của 5 phút đầu → vào.
  - M5 (tốc độ lấp): 09:35 fill ≥ 10% → vào.
- **Chuẩn phán ghi trước:** luật là `ỨNG VIÊN` chỉ khi train > 0 VÀ test > 0 (sau phí) VÀ test thắng B0-test (−0,346%); kèm matched-B0 của tập nó chọn để đo tỉ lệ bắt được cú di chuyển. **Cảnh báo multiple-testing ghi trước:** đào 5 luật trên 1 năm dữ kiện — kể cả có luật đạt, cấp tối đa là ỨNG VIÊN chờ forward paper, không phải SỐNG. Ngoài chuẩn = CHẾT.
- **Kết quả** (`intraday_first15_analysis.py`, số: `reports/exp18_first15.json`): B0 tái lập y hệt lần thứ ba. **Cả 5 luật đều FAIL ở test** (train dương cả 5 — mẫu hình đào-in-sample kinh điển):
  - M1 (09:35 ≥ open): train +0,424% (n=229) · test **−0,337%** (n=268); matched-B0 test +1,117%.
  - M2 (nến đầu đóng ≥ open): train +0,677% (n=235) · test **−0,656%** (n=324) — tệ nhất; tập nó chọn ở test cũng là tập yếu nhất (matched-B0 chỉ +0,365%): nến đầu xanh ngay ở thời kỳ test là chân dung dead-cat, không phải sức mạnh.
  - M3 (nhúng rồi giành lại): train +0,671% (n=168) · test **−0,357%** (n=229); matched-B0 test +0,066% — tập M3 ở test vốn đã không có cú hồi nào đáng kể.
  - M4 (phá biên 5 phút đầu): train +0,306% (n=178) · test **−0,183%** (n=181) — ít âm nhất và thắng B0-test, nhưng vẫn âm → không đạt chuẩn; matched-B0 test +1,809%.
  - M5 (fill 09:35 ≥ 10%): train +0,441% (n=156) · test **−0,257%** (n=159); matched-B0 test +1,887% — tập tốt nhất, và giá vào ở 09:35 đã cao hơn mở cửa ~2,1 điểm % trên chính tập đó: chặng hồi đầu tiên nằm trọn trong 5 phút đầu.
- **Verdict:** `CHẾT` cả 5, không có ỨNG VIÊN. Gộp EXP-15 (4 luật) + EXP-17 (2 luật cắt) + EXP-18 (5 luật) + EXP-16 G1: **12 cấu hình trong-ngày, 0 sống sót.** Quy luật khép kín: tín hiệu sớm chọn đúng tập ở cả hai thời kỳ (matched-B0 luôn dương), nhưng cú di chuyển của tập đó hoàn tất trước khi bất kỳ tín hiệu nào kịp xác nhận — kể cả trễ 1 nến. Điểm vào duy nhất bắt được cú hồi là giá mở cửa, mà ở giá mở cửa thì chưa có tín hiệu để chọn. Đây là cấu trúc, không phải thiếu tham số — đào tiếp trong ngày trên tuyến gap là đào vào đá.

## EXP-19 — Lọc G0b bằng đặc trưng ngày gap-up (bước biến EXP-16 thành strategy) · 2026-11-02 · `ĐANG CHẠY`
- **Bối cảnh:** Khanh chốt vấn đề cốt lõi là *cần strategy*, không phải hạ tầng (realtime futures đã sống; cổ phiếu chỉ thiếu một gói đăng ký). Ô dương hai-thời-kỳ mạnh nhất của sổ là G0b (EXP-16) — EXP này kiểm các bộ lọc rút từ chính đặc trưng EXP-16 đo (holders vs fillers) để biến nó thành thẻ lệnh cụ thể.
- **Data:** y hệt EXP-16 (cùng caches nến ngày, cùng hàm sự kiện; G0b gốc phải tái lập +2,70%/+5,27% và excess +1,85/+3,18 làm kiểm chứng toàn vẹn). Phí 0,15%/chiều.
- **3 bộ lọc đóng băng (ngưỡng tại điểm cắt tự nhiên của đặc trưng đã đo, không quét lưới):**
  - F1: `close_pos ≥ 0,6` (đóng cửa trong 40% trên của biên độ ngày gap).
  - F2: F1 + `dist_high60 ≥ −15%` (giá đóng trong vòng 15% dưới đỉnh 60 phiên).
  - F3: F1 + `rel_vol10 ≥ 1,2` (khối lượng ngày gap ≥ 1,2× trung bình 10 phiên trước, theo định nghĩa của EXP-16).
- **Chuẩn phán ghi trước:** bộ lọc "nâng cấp được" khi excess của nó thắng excess G0b gốc ở CẢ hai thời kỳ VÀ n ≥ 150 mỗi thời kỳ. **Khai báo vết nhìn-trước:** ngưỡng lọc rút từ đặc trưng đã đo trên chính dữ kiện này — kể cả đạt chuẩn, cấp tối đa là `ỨNG VIÊN-MẠNH`, muốn thành strategy chạy tiền phải có forward paper (phiếu trong báo cáo đóng cửa) xác nhận thêm.
- **Kết quả** (`gapup_filter_analysis.py`, số: `reports/exp19_gapup_filters.json`): kiểm chứng toàn vẹn đạt y hệt — nền tái lập +0,845%/+2,088%, G0b gốc +2,695%/+5,271%, excess +1,850/+3,183 điểm %. **Cả 3 bộ lọc đều FAIL — và đều làm excess TỆ ĐI ở cả hai thời kỳ:**
  - F1 (close_pos ≥ 0,6; n=6.325/2.051): excess **+1,49 / +1,08** (gốc +1,85 / +3,18).
  - F2 (+ gần đỉnh 60; n=3.200/1.574): excess **−0,21 / +1,71** — ở 2018–22 lọc xong còn tệ hơn ngày ngẫu nhiên.
  - F3 (+ rel_vol ≥ 1,2; n=3.314/1.282): excess **+0,43 / +1,43**.
  - **Cơ chế (bài học thật của EXP này):** đặc trưng ngày gap (đóng mạnh, vol cao, gần đỉnh) dự báo *đường đi* — gap có bị lấp hay không — chứ không dự báo *điểm đến T+20*. Tập "giữ gap đẹp" chứa nhiều mã chỉ đi ngang trên giá tham chiếu (không lấp nhưng cũng không chạy); tập "bị lấp" chứa cả những mã nhúng qua rồi chạy mạnh. Edge của G0b sống ở đuôi phải của *toàn bộ lớp sự kiện* — lọc cho "đẹp" là cắt mất chính các mã biến động sinh ra đuôi đó. Đối xứng gương với EXP-02 vì thế chỉ đúng ở phía *xác suất hồi phục* (một claim về đường đi — RULE-01), không đúng ở phía *lợi nhuận điểm-cuối*.
- **Verdict:** 3 bộ lọc `CHẾT`. **G0b NGUYÊN BẢN (không lọc) giữ nguyên vị thế strategy ứng viên số 1 của sổ**: vào tại đóng cửa ngày gap-up ≥ +3% (giá đóng ≥ $10), giữ 20 phiên; kỳ vọng ròng +2,70%/+5,27%, excess +1,85/+3,18 điểm %, thắng 57%/60%. Bản chất là strategy RỔ (era B ~23 sự kiện/phiên trên universe 600) — chạy dạng nhiều lệnh nhỏ đều tay, không phải một mã một đêm. Bước còn thiếu duy nhất trước khi gọi là strategy chạy được: forward paper qua phiếu trong báo cáo đóng cửa 05:30. → **ĐÃ MỞ (Khanh duyệt 21:14 02/11):** phiếu G0b là mục 2 của PHẦN PHIẾU LỆNH trong thân job gap-scan-close; sổ paper tại `reports/g0b_paper_state.json` (open/closed, sessions_held đếm theo phiên quét mới, chốt tại đóng cửa phiên thứ 20, phí 0,3% vòng tròn); báo cáo đầu tiên có phiếu = sáng 03/11 (phiên thứ Hai 02/11 ET); lệnh đầu tiên đáo hạn đầu tháng 12/2026.

## EXP-20 — Cổng regime cho G0b ("chỉ đánh khi tape giống era B") · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh 2026-11-02):** G0b mạnh ở era B, mỏng và đau ở era A — vậy chỉ vận hành khi thị trường đang ở trạng thái giống era B thì sao? Bản testable của ý này = cổng regime cơ học, không phải chọn era bằng mắt.
- **Data:** y hệt EXP-16 + chỉ số proxy = chỉ số equal-weight dựng từ chính cache (trung bình lợi suất ngày của mọi mã trong universe theo từng phiên). G0b gốc phải tái lập sim pot của kiểm tra concentration (A +97,8%/maxDD −24,3% · B +89,3%/−8,0%).
- **Cổng đóng băng (đánh giá tại ngày vào lệnh):** chỉ mở cohort khi proxy > MA200 của nó VÀ lợi suất 20 phiên của proxy > −8% (ảnh gương của cổng G1 trong X2G1). Chưa đủ 200 phiên lịch sử để tính MA200 → không đánh (bảo thủ; era A vì thế bắt đầu hiệu lực từ ~2019). Đêm bị chặn: tiền nằm yên, không cohort.
- **Chuẩn phán ghi trước:** cổng "có ích" khi era A maxDD cải thiện ≥ 1/3 VÀ lãi cuối kỳ era A không thấp hơn bản gốc VÀ era B giữ ≥ 80% lãi gốc. Ngoài chuẩn = cổng CHẾT, "tập trung era B" chỉ còn là lựa chọn tâm lý/cỡ lệnh, không phải luật.
- **Nghi ngờ ghi trước:** các đêm lãi nhất của era A phần lớn là đêm bật từ đáy (proxy còn DƯỚI MA200) trong khi đêm tệ nhất (−61%, 13/02/2020) xảy ra khi proxy còn TRÊN MA200 — cổng có thể cắt đúng đêm ngon và giữ đúng đêm tệ. Đo mới biết.
- **Kết quả** (`gapup_gate_analysis.py`, số: `reports/exp20_gate.json`): sim gốc tái lập y hệt (A $19.780/−24,3% · B $18.932/−8,0%). **Cổng FAIL cả hai điều kiện era A:** maxDD chỉ cải thiện −24,3% → −20,8% (cần ≥ 1/3, đạt 14%) và lãi era A sụt +97,8% → **+54,4%**; underwater còn DÀI HƠN (432 so với 305 phiên). Era B đạt điều kiện phụ (giữ 94% lãi, chặn chỉ 26/369 đêm — era B vốn gần như luôn ở trạng thái qua cổng). Nghi ngờ ghi trước ĐÚNG gần như nguyên văn: cổng chặn 260 đêm era A mà các đêm bị chặn có trung bình ≈ **+3,3%** — cao hơn hẳn các đêm được đánh (+0,9%); nó cắt 43/135 đêm top-decile; và đêm tệ nhất 13/02/2020 (−61%) thì cổng cho QUA (proxy còn trên MA200 trước cú sập). Excess ghép đôi của đêm được đánh: A 0,46 (gốc 0,54) · B 2,96 (gốc 2,79).
- **Verdict:** cổng `CHẾT`. Bài học cấu trúc: "era A / era B" là nhãn dán hồi tố — trong cùng một tape 2020, đêm +67% và đêm −61% cách nhau vài tuần; edge của G0b một phần SINH RA từ việc đánh xuyên qua đoạn xấu (các cohort bật từ đáy là động cơ top-decile). Không tồn tại công tắc cơ học tách hai era trước khi chúng xảy ra. "Tập trung era B" chỉ còn nghĩa hợp lệ duy nhất: lấy số era B làm kỳ vọng NHƯNG ngân sách rủi ro phải tính theo era A (DD −24%, 15 tháng dưới nước) — và forward paper chính là cách đo "era hiện tại" trung thực thay vì chọn quá khứ.

## EXP-21 — Short nhóm gap-down không hồi phục (góc phần tư cuối của bản đồ gap) · 2026-11-02 · `ĐANG CHẠY`
- **Câu hỏi (Khanh duyệt 2026-11-02):** mọi strategy trong sổ đều long. Nhóm mã mà RULE-01 cấm MUA (gap-down đóng cửa dưới giá mở cửa — 26,1% không bao giờ hồi ≤60 phiên ở tầng EXTREME) thì đem SHORT có ăn được không?
- **Data:** cùng hai cache nến ngày; sự kiện gap = open/prev_close − 1 ≤ −3%, giá đóng ≥ $10. Đặc trưng tính như EXP-16 (rel_vol = vol ngày gap / TB 10 phiên trước).
- **Luật đóng băng (short tại giá đóng cửa ngày gap, cover tại đóng cửa phiên thứ 20):**
  - S0 (đối chứng): short MỌI sự kiện.
  - S1: chỉ sự kiện đóng cửa < giá mở cửa (fill < 0% — vùng cấm của RULE-01).
  - S2: S1 + rel_vol10 > 4 (đặc trưng "48% chết" của EXP-02).
  - Chi phí: 0,15%/chiều giao dịch + **phí vay 0,50% mỗi kỳ giữ 20 phiên** (giả định vay phổ thông large/mid-cap, ghi nhãn; mã hard-to-borrow thật sẽ đắt hơn — dữ kiện không cho biết, là một vết mù thuận lợi cho phía short trong backtest này).
  - Chuẩn đối chiếu: short ngày ngẫu nhiên = −(nền long) − 0,8% chi phí → A ≈ −1,65% · B ≈ −2,89%.
- **Chuẩn phán ghi trước:** arm là `ỨNG VIÊN` chỉ khi lãi ròng TB > 0 ở CẢ hai era VÀ excess so với chuẩn short-ngẫu-nhiên > 0 ở cả hai era. Bắt buộc báo kèm thống kê đuôi: lệnh lỗ nặng nhất, % lệnh bị giá chạy ngược > +20%, và max adverse excursion (đỉnh cao nhất trong 20 phiên so với giá vào) — phía short sống chết ở đuôi, không ở trung bình.
- **Kết quả** (`short_losers_backtest.py`, số: `reports/exp21_short_losers.json`; chuẩn short tái tính từ nền gross của chính cache: A −1,95% · B −3,19%): **cả 3 arm FAIL ở cả hai era, và arm "đúng lý thuyết" nhất thua đậm nhất:**
  - S0 (short tất cả): A **−3,33%** · B **−7,18%**.
  - S1 (vùng cấm RULE-01): A **−4,14%** · B **−6,84%** — excess −2,20/−3,65: short nhóm không-hồi-phục còn tệ hơn short bừa ở era A.
  - S2 (+ rel_vol > 4): A −0,98% (excess +0,96 — excess dương duy nhất của cả thí nghiệm, nhưng ròng vẫn âm) · B −4,51%.
  - **Cơ chế:** "không hồi phục tới giá trước gap" ≠ "tiếp tục rơi". Nhóm này chủ yếu ĐI NGANG rồi trôi lên nhẹ: tỉ lệ thắng của phía short chỉ 33–46%, trung vị lệnh nào cũng lỗ. Đuôi đúng như lo ngại: lệnh tệ nhất **−123% tới −201%** (mã gấp đôi ngược chiều), 12–16% lệnh bị chạy ngược > +20%, MAE trung vị ~10–12% (một nửa số lệnh bị ngược 10%+ trước khi xong), p90 ~33%.
- **Verdict:** `CHẾT` toàn bộ. Bản đồ hiện tượng gap khép kín cả bốn góc: long mã hồi (X2G1 — sống yếu) · long trôi-sau-sự-kiện phía lên (G0b — sống có điều kiện) · short mã thua (chết) · short/intraday (chết). "Chết" trong từ điển của EXP-02 có nghĩa là *không quay lại*, không phải *đi về 0* — và khoảng ngang giữa hai khái niệm đó chính là nơi phía short chảy máu.

## EXP-22 — X2G1 rút gọn: chỉ gap-down + fill sau mở cửa (bỏ close_position / rel_volume / distance_from_high60) · 2026-11-11 · `CHẾT` (làm bản thay thế X2G1)
- **Câu hỏi (Khanh đặt 2026-11-11):** bộ 5 cổng của X2G1 có thừa không — chỉ giữ gap-down + gap fill sau open thì số chạy thế nào?
- **Data/method:** `exp22_gap_fill_only.py` — import nguyên `strategy_v2.py`, chỉ thay `strat_signal`; exit X2 + regime G1 + sizing/cap giữ nguyên của EXP-05; 2 era như cũ. Kiểm chứng động cơ: Phase A tái hiện EXP-05 CHÍNH XÁC (362 lệnh, +0,54%/lệnh, +$17.710, maxDD −19,98%). Phase B lệch nhẹ do cache thiếu 16 mã (VYLR, OXY.WS, FWONA, INSM, OMC, RGLD, LPLA, VTRS, SW, THC, U, XYL, LUV, ONON, BBY, EFX — bản gốc tải Yahoo trực tiếp): baseline B trong lượt này = 119 lệnh, +0,84%/lệnh, +$9.017, maxDD −13,61% (bản công bố: +1,04%, +$11.576, −13,71%); mọi so sánh trong B là cùng mặt bằng cache. Số $ = tổng PnL ròng từng lệnh trên pot $100k (đúng quy ước EXP-05). Số: `reports/exp22_gap_fill_only.json` + `.md`.
- **Kết quả:**
  - A 2018–2022 · fill ≥ 30% only: 630 lệnh, **+0,28%/lệnh**, thắng 53,5%, **+$10.923**, maxDD **−32,29%** (vượt trần 20% của Khanh), top-5 = 215,7% lợi nhuận.
  - A 2018–2022 · fill ≥ 60% only: 536 lệnh, **+0,72%/lệnh**, thắng 54,3%, **+$40.308**, maxDD −25,27% (vẫn vượt trần 20%), top-5 = 66,8% (phân bổ lành nhất trong các arm).
  - B 2025–2026 · fill ≥ 30% only: 143 lệnh, **+1,05%/lệnh**, thắng 51,0%, **+$15.062**, maxDD −11,96%, top-5 = 112,9%.
  - B 2025–2026 · fill ≥ 60% only: 139 lệnh, **+0,46%/lệnh**, thắng 45,3%, **+$5.638**, maxDD −10,96%, top-5 = **296,8%** (phần còn lại của sổ lỗ ròng).
- **Verdict:** hai era cãi nhau — fill≥60 tốt nhất ở A nhưng tệ nhất ở B; fill≥30 tốt nhất ở B nhưng ở A kỳ vọng giảm nửa, maxDD −32,29%. Không arm nào thắng baseline 5 cổng ở CẢ hai era. Ba cổng bị bỏ đi không thừa: chúng là thứ giữ drawdown thời kỳ xấu trong trần. Bệnh giống hệt EXP-20 — pattern chỉ sống ở một era thì không phải edge. X2G1 giữ nguyên; bản rút gọn `CHẾT` với vai trò thay thế. (Quan sát phụ: ở A, fill≥60 cho kỳ vọng + tập trung lợi nhuận tốt hơn X2G1 nhưng maxDD −25,27% vẫn ngoài trần — không đủ điều kiện hồi sinh nếu không có thêm cơ chế chặn drawdown được kiểm chứng riêng.)

## EXP-23 — Ablation 3 cổng X2G1 (CP / RV / D60): cổng nào gánh việc? · 2026-11-11 · `LỚP TÍN HIỆU` (chẩn đoán cấu trúc — không đổi spec X2G1)
- **Câu hỏi (Khanh, tiếp EXP-22):** thêm lại 3 cổng thì sao — từng cổng đóng góp gì?
- **Data/method:** `exp23_gate_ablation.py` — 8 tổ hợp cổng × 2 ngưỡng fill (≥30%, ≥60%) × 2 era = 32 lượt, cùng động cơ/dữ liệu EXP-22. Kiểm chứng: tổ hợp đủ 3 cổng tái hiện baseline EXP-22 chính xác ở cả hai era (A: 362 lệnh, +0,54%, +$17.710, −19,98%; B cache-only: 119 lệnh, +0,84%, +$9.017, −13,61%). Số: `reports/exp23_gate_ablation.json` + `.md`.
- **Kết quả:**
  - **D60 = cổng drawdown của era A:** ở fill≥60, mọi tổ hợp chứa D60 có maxDD −16,71…−18,81%, mọi tổ hợp thiếu D60 nằm ở −23,91…−26,57% (D60 một mình: −25,27 → −18,81). Ở fill≥30, chỉ cả 3 cổng cùng lúc mới kéo DD era A về trong trần −20% (−19,98%).
  - **RV = cổng kỳ vọng/chất lượng:** era A fill≥30, RV một mình nâng kỳ vọng +0,28 → **+0,73%/lệnh** (hơn cả bộ đầy đủ +0,54) và hạ top-5 concentration 215,7% → 61,6% (lành nhất lưới), nhưng DD chỉ −24,09. Era B fill≥30, RV một mình tốt nhất cả lưới (**+1,79%**, DD −9,02) trong khi bộ đầy đủ xếp 7/8 (+0,84%, DD tệ nhất −13,61) — ở era B các cổng chủ yếu *trừ* kỳ vọng, DD ở đâu cũng lành (−9…−13,6%).
  - **CP = cổng yếu và thất thường nhất:** hữu ích ở B/fill≥30 (+1,49 một mình), có hại ở B/fill≥60 (+0,39 — dưới cả không-cổng +0,46), ở A chỉ phụ kéo DD khi đi cùng cổng khác, không dẫn đầu ở trục nào.
  - **Quan sát trong mẫu (chưa phải verdict):** nâng ngưỡng fill 30 → 60 *bên trong* bộ đầy đủ 3 cổng cải thiện đồng thời kỳ vọng và DD ở cả hai era — A: 298 lệnh, **+0,73%/lệnh**, thắng 52,3%, maxDD **−16,71** (X2G1 hiện tại: +0,54 / −19,98); B: 102 lệnh, **+0,93%/lệnh**, maxDD **−12,25** (hiện tại: +0,84 / −13,61). Đổi lại: ít lệnh hơn, và ở B median lệnh **−2,13%**, thắng chỉ 43,1% — kỳ vọng do đuôi gánh. Ô này nổi lên từ lưới 32 tổ hợp trên cùng một dữ liệu → rủi ro chọn-trong-mẫu; muốn thăng cấp phải có forward paper riêng, không sửa spec đóng băng chỉ bằng backtest này.
- **Verdict:** 3 cổng không thừa nhưng vai trò khác nhau và lệ thuộc era: D60 là bảo hiểm drawdown thời kỳ xấu, RV gánh chất lượng lệnh, CP đóng góp ít và thất thường nhất. Không tổ hợp con nào tái lập được hồ sơ của bộ đầy đủ ở cả hai era → **giữ nguyên X2G1**. Cùng EXP-22, hướng "rút gọn / tinh chỉnh cổng bằng backtest trong mẫu" khép lại; ngoại lệ duy nhất còn mở là biến thể fill≥60 + đủ cổng, chờ quyết định của Khanh về việc mở track forward paper riêng.

## EXP-24 — Chuỗi 3 mắt xích: gap-down ngày 0 → rơi tiếp after-hours/premarket → bật ở mở cửa ngày+1? · 2026-11-11 · `CHẾT`
- **Câu hỏi (Khanh đặt 2026-11-11):** mã gap-down trong ngày, tiếp tục rơi after/premarket, thì ở opening ngày kế tiếp có rebound không — quan hệ giữa ba mắt xích này là gì?
- **Data/method:** `exp24_overnight_chain.py` — dân số 1.028 sự kiện gap ≤ −3% có ngày+1 (của 1.048 sự kiện EXP-09; 20 sự kiện 2026-10-29 loại vì cache chưa có ngày+1), cửa sổ 2025-10-31 → 2026-10-28, CHỈ era B (không có nến 1-phút era A). AH_ret từ cache 1-phút ngày gap (16:00 → 20:00); ON_ret = mở cửa ngày+1 / đóng cửa ngày gap − 1 (nến ngày); kết quả ngày+1 đo mở→đóng, đóng→đóng, vị trí đóng cửa.
- **Mắt xích 1→2 (after-hours → cả đêm):** trùng dấu AH↔ON = 58,7% (một phần cơ học vì ON chứa đoạn AH); ON trung bình khi AH giảm = −0,12% (n=463, win 47,9%) vs khi AH tăng = +0,53% (n=561, win 62,9%) — có tín hiệu tiếp diễn yếu ở chân AH, độ lớn nhỏ.
- **Mắt xích 3 (ngày+1 theo nhóm ON; mean mở→đóng · win):** CONT [0,−1%) n=208: −0,05% · 51,9% | CONT [−1,−3%) n=162: −0,22% · 47,5% | CONT <−3% n=70: −0,78% · 45,7% | CONT tất cả n=440: −0,23%, đóng→đóng −1,83% (phần lớn là chính chân qua đêm ON mean −1,61%, không phải rơi thêm trong phiên) | UP (ON ≥ 0) n=588: **−0,68% · win 41,3%** (đóng→đóng +0,93% — cú bật qua đêm nằm hết ở giá mở cửa rồi fade trong phiên) | Baseline tất cả n=1.028: −0,49% · 44,7%. Độ trôi trong phiên của nhóm CONT tăng ĐƠN ĐIỆU theo độ sâu qua đêm → tiếp diễn yếu, không đảo chiều. Tách SPY: CONT mở→đóng −0,08% khi SPY qua đêm giảm (n=241) vs −0,41% khi SPY tăng (n=199) — không phải beta SPY ngây thơ.
- **Tay thăm dò:** mua mở cửa ngày+1 nhóm CONT → bán đóng cửa, ròng phí 0,30%: mean **−0,53%**, median −0,33%, win 44,1% (n=440); âm ở cả 3 độ sâu (−0,35 / −0,52 / −1,08).
- **Chân giờ-đầu ngày+1 (nến 1 phút, đo bổ sung tối 2026-11-11 sau khi đường IBKR thông lại):** độ phủ kéo 1.023/1.028 sự kiện (99,5%), mẫu phân tích n=1.020, ngày+1 2025-11-03 → 2026-10-29, 0 failed (5 ca IBKR trả rỗng: AZN/TEVA/TMO/BRKRP — cùng các ca thiếu của EXP-09); tháng 11/2025 sát mép retention vẫn đủ 71/71. Mở→10:30 (mean · median · win): CONT [0,−1%) n=207: −0,12% · −0,13% · 48,3% | CONT [−1,−3%) n=160: **+0,32% · +0,22% · 52,5%** | CONT <−3% n=70: −0,15% · −0,37% · 42,9% | CONT tất cả n=437: +0,04% · −0,08% · 49,0% (mở→09:45 +0,18%) | UP n=583: −0,38% · 47,5% | tất cả n=1.020: −0,20% · 48,1%. Tay thăm dò mua CONT bán 10:30 ròng phí 0,30%: CONT tất cả **−0,26%**; riêng bucket [−1,−3%) **+0,02%** với median −0,08% — hoà vốn là cùng.
- **Verdict:** `CHẾT` toàn bộ, giờ đầu xác nhận nến ngày chứ không lật nó. Có một cú nảy giờ đầu mờ mà nến ngày che mất — chỉ ở bucket rơi-tiếp tầm trung [−1,−3%) (+0,32% ở cả 09:45 và 10:30) — nhưng nhỏ hơn chi phí giao dịch; nhóm rơi sâu nhất không nảy ngay cả trong giờ đầu. Mua mở cửa ngày+1 sau đêm rơi-tiếp là bắt dao rơi ở mọi cửa sổ giữ lệnh, kể cả 60 phút. Cùng EXP-11 (futures): cú bật giờ đầu sau đêm đỏ là hiện tượng cấp chỉ số với n nhỏ, không chuyển được xuống cấp mã-riêng-lẻ sau gap-down.

---
*Cập nhật sổ mỗi khi một thí nghiệm chạy xong — kể cả kết quả âm. Strategy chỉ được đề xuất từ các mục `SỐNG-CÓ ĐIỀU KIỆN`/`LỚP TÍN HIỆU` có số kiểm chứng ngoài mẫu.*

## EXP-25 — Luật thật của Khanh: vào TRONG PHIÊN khi mã gap-down đã hồi ≥40%, giữ 5 phiên, không cắt lỗ · ĐĂNG KÝ TRƯỚC 2026-12-21 · `CHẾT` (cả 4 nhánh)
- **Vì sao:** EXP-15/17/18 chỉ đo vào trong phiên rồi THOÁT CÙNG NGÀY (12/12 chết); X2G1 vào ở giá đóng cửa. Tổ hợp "vào trong phiên + giữ nhiều ngày" — cách Khanh đang giao dịch — chưa ai đo.
- **Luật đóng băng (không quét tham số):** sự kiện = gap ≤ −3% lúc mở cửa, prev_close ≥ $10. fill(t) = (giá(t) − open)/(prev_close − open). Vào tại giá đóng của nến 1 phút ĐẦU TIÊN trong 09:31–15:30 ET có fill ≥ 40%. Ra tại giá đóng cửa phiên thứ 5 sau ngày vào (lịch phiên thật). Không stop. Phí 0,15%/chiều.
- **Mốc so:** (M) cùng các sự kiện được chọn, mua giá mở cửa, cùng ngày ra = giá phải trả cho việc chờ xác nhận; (N) mọi sự kiện gap ≤ −3% cùng thời kỳ, mua giá mở cửa, ra T+5.
- **Data:** `data_cache_premarket/` (nến 1 phút, 1.033 sự kiện, 2025-10-31→2026-10-29) + nến ngày cho T+5. Train ≤ 2026-04-30 / test ≥ 2026-05-01 (cùng EXP-09/15). Không kéo thêm nến 1 phút từ IBKR (hạn mức dùng chung với RAITS).
- **Chuẩn phán ghi trước:** `ỨNG VIÊN` chỉ khi lãi ròng TB > 0 ở CẢ train và test, VÀ test thắng mốc (N). Báo kèm: median, % thắng, lệnh tệ nhất, phân bổ top-5. Chỉ 1 năm dữ liệu → cấp tối đa là ỨNG VIÊN chờ forward paper. Mô tả phụ (không dùng để phán): ra T+3 và T+10.
- **Bổ sung đăng ký trước (2026-12-21 ~04:10 ET, dữ liệu đã về nhưng CHƯA tính bất kỳ con số kết quả nào; mới chỉ đọc định dạng 1 tệp):**
  - **Biến thể ngưỡng 30%:** y hệt luật chính, chỉ đổi fill ≥ 40% → fill ≥ 30%. Chọn ngưỡng theo TRAIN; TEST chỉ để xác nhận. Không có ngưỡng thứ ba.
  - **Biến thể bracket (cách Khanh đặt lệnh ở Questrade):** cùng điểm vào. TP = prev_close. SL = đáy thấp nhất của các nến 1 phút 09:30→nến vào lệnh, trừ 0,1×ATR14 (ATR14 = trung bình đơn TR của 14 phiên trước ngày gap, nến ngày). Ngày vào: duyệt nến 1 phút SAU nến vào tới 15:59 — nến nào chạm SL tính SL trước (kể cả khi cùng nến chạm TP). Ngày 1–5: mở cửa ≤ SL → ra ở giá mở; mở cửa ≥ TP → ra ở giá mở; rồi low ≤ SL → SL; high ≥ TP → TP; hết phiên 5 → giá đóng. Chuẩn phán giống luật chính, áp riêng.
  - **Sạch dữ liệu (tự kiểm, ghi số loại bỏ):** giá mở = open của nến 09:30 trong tệp 1 phút; prev_close = close nến ngày phiên trước (Yahoo, đã đối chiếu không lệch phiên). Loại sự kiện có |open nến ngày Yahoo / open nến 09:30 − 1| > 1% (lệch thang giá/chia tách) và báo số bị loại.
  - **Mô tả độ bền (không dùng để phán):** số ngày phân biệt; trung bình theo ngày (trung bình của trung bình từng ngày) vì nhiều sự kiện chung một ngày không độc lập.
- **Kết quả** (`exp25_intraday_hold.py`, số: `reports/exp25_intraday_hold.json`; chạy 2026-12-21 sau commit đăng ký bc2a867): 1.045 tệp → 1.005 sự kiện sạch (loại 29 lệch giá mở >1% so với Yahoo, 9 thiếu nến 09:30, 1 không đủ gap). Train 427 / test 578.
  - **Luật chính (≥40%, giữ 5 phiên, không stop):** bắn ở 40,6% sự kiện, trung vị 21 phút sau mở cửa. Train **+1,26%** (median −0,30%, thắng 48,5%, top-5 = 66% lãi) · test **−0,73%** (median −0,35%, thắng 47,6%, tệ nhất −32,5%). FAIL.
  - **Bracket ≥40%:** train −0,15% (median +1,65%, thắng 54,8%) · test −0,90% (thắng 49,3%, tệ nhất −22,9% do mở cửa xuyên SL). ~50% chạm TP, ~37–48% chạm SL. FAIL.
  - **Biến thể 30%:** giữ 5 phiên train +1,27% / test −0,28%; bracket train −0,18% / test −0,93%. FAIL cả hai.
  - **Mốc M (cùng sự kiện, mua giá mở cửa):** train **+4,59%** / test **+2,42%** (thắng 70%/61%). M nhìn trước tương lai (chọn mã biết sẽ hồi) nên KHÔNG giao dịch được — nó đo giá của việc chờ xác nhận: **~3,3 / 3,1 điểm mỗi lệnh**, gần hết lãi. Lặp lại đúng cơ chế EXP-15: cú hồi nằm trong ~20 phút đầu, vào bằng xác nhận là trả lại nó.
  - **Mốc N (mọi gap ≤ −3%, mua giá mở cửa, giữ 5 phiên):** train **+1,49%** / test **+1,38%** ròng (median +0,42/+1,03, thắng 52,5/53,8%); SPY cùng cửa sổ ≈ +0,50/+0,44% → vượt SPY ≈ +1,3/+1,2 điểm mỗi sự kiện ở CẢ hai nửa. **Không phải kết quả đã kiểm**: N là mốc so, không được đăng ký làm luật; đã nhìn số trên chính dữ liệu này nên dữ liệu này không còn dùng để xác nhận được — muốn dùng phải đăng ký riêng và kiểm forward. Ghi chú: 1 năm, thị trường đi lên; trung bình theo ngày thấp hơn hẳn (+0,42 / +0,21) → phụ thuộc vài ngày nhiều sự kiện.
- **Verdict:** `CHẾT` — luật "vào khi đã hồi ≥ 30–40%, giữ 5 phiên" không có lợi thế, có hay không có bracket. Phần lãi của nhóm mã hồi nằm ở đoạn TRƯỚC tín hiệu.

## EXP-26 — Bracket khi vào ở GIÁ MỞ CỬA (thăm dò) · ĐĂNG KÝ 2026-12-21 trước khi tính · `THĂM DÒ: bracket làm giảm lãi`
- **Vì sao:** EXP-25 cho thấy phần lãi nằm trước tín hiệu hồi; Khanh muốn đặt bracket. Nhãn trung thực: **THĂM DÒ** — mốc N (mua mọi gap ở giá mở, giữ 5 phiên) đã được nhìn trên chính dữ liệu này, nên kết quả dưới đây không xác nhận được gì; chỉ dùng để chọn cấu hình cho sổ paper forward.
- **Luật đóng băng:** cùng 1.005 sự kiện sạch của EXP-25. Vào = open nến 09:30 (giả định khớp lệnh mở cửa). TP = prev_close. **SL chính = open − 1,0×ATR14** (ATR14 như EXP-25). Phụ (mô tả): SL gương = open − (prev_close − open). Giữ tối đa 5 phiên. Ngày vào: duyệt MỌI nến 1 phút 09:30→15:59 (kể cả nến 09:30), chạm SL tính trước. Ngày 1–5 và phí như bracket EXP-25.
- **Báo:** train/test, mean/median/thắng/tệ nhất/trung bình theo ngày, lý do thoát; so với N (giữ 5 phiên không stop) trên cùng sự kiện.
- **Kết quả** (`exp26_open_bracket.py`, `reports/exp26_open_bracket.json`; 1.000 sự kiện có đủ ATR14): ATR14 trung vị chỉ bằng **0,66 khoảng gap** → SL theo ATR nằm gần hơn TP.
  - Giữ 5 phiên không stop (N): train **+1,45%** · test **+1,45%** (median +0,40/+1,08; thắng 52/54%; tệ nhất −26,6/−40,4%; trung bình theo ngày chỉ +0,26/+0,28).
  - Bracket SL = open − 1×ATR14: train +0,69% · test **−0,05%** (median −0,84/−2,41; ~46–50% lệnh dính SL, 100 lệnh dính ngay trong ngày vào).
  - Bracket SL gương (open − gap): train +0,73% · test +0,16% (median +1,24/+0,03; tệ nhất −16/−21%).
  - **Đọc:** mã gap-down thường lún thêm trước khi hồi; stop gần bị quét rồi giá mới đi lên. Bracket cắt đuôi lỗ (tệ nhất −21% thay vì −40%) nhưng trả bằng gần hết lãi trung bình. Nhãn THĂM DÒ — chỉ dùng để chọn cấu hình cho sổ paper forward, không phải bằng chứng.

## EXP-27 — Kết hợp mọi thông tin có tại 09:30 để chọn mã gap-down mua ở giá mở · ĐĂNG KÝ 2026-12-21 trước khi tính · `CHẾT` (mô hình gộp)
- **Câu hỏi (Khanh):** gộp hết thông tin thì có lợi thế không? Kết quả cơ sở N (mua mọi gap ở giá mở, giữ 5 phiên) đã nhìn thấy → câu hỏi ở đây là CÓ CHỌN ĐƯỢC tập con tốt hơn N không, đo trên nửa test chưa dùng để học.
- **Mục tiêu:** lãi ròng giữ 5 phiên mua ở giá mở (như N, phí 0,15%/chiều).
- **12 đặc trưng, tất cả biết trước 09:30 (đóng băng):** gap%; pm_gap (giá nến cuối trước 09:30 / prev_close − 1); open_vs_pm (open / giá đó − 1); pm_trend (giá cuối trước 09:30 / open nến premarket đầu tiên − 1); log(khối lượng $ premarket + 1); dist_high60; dist_low60; ret5 (prev_close / close 5 phiên trước − 1); relvol_prev (vol phiên trước / TB 10 phiên trước đó); atr_pct (ATR14 / prev_close); breadth (số sự kiện cùng ngày); spy_gap (SPY open / close hôm trước − 1).
- **Một mô hình duy nhất:** hồi quy ridge (λ = 10) trên đặc trưng chuẩn hoá bằng trung bình/độ lệch của TRAIN, mục tiêu cắt ±30%, học trên train. Ngưỡng "top 1/3" = phân vị 2/3 điểm số trên train; áp nguyên cho test.
- **Chuẩn phán ghi trước:** `ỨNG VIÊN` chỉ khi ở TEST: TB nhóm top > TB mọi sự kiện test (N) VÀ khoảng tin cậy 90% của chênh lệch (bootstrap theo NGÀY, 2.000 lần) nằm trọn trên 0 VÀ TB nhóm top theo ngày > 0. Mô tả phụ (không phán): bảng 3 nhóm cho từng đặc trưng riêng lẻ (ngưỡng từ train), hệ số mô hình.
- **Ngoài phạm vi (vòng sau nếu cần):** loại tin tức, cổ tức, biến động ngầm định — không có dữ liệu lịch sử trong tay.
- **Kết quả** (`exp27_combined_open.py`, `reports/exp27_combined_open.json`): train 423 / test 565 sự kiện. Mô hình gộp chọn top 1/3: train +4,33% (đã học trên chính nó) · **test +1,95% vs mọi sự kiện +1,39%**, chênh +0,56 nhưng khoảng tin cậy 90% theo ngày **[−1,19 ; +2,43]** chứa 0; trung vị như nhau (+1,07). → `CHẾT`: 12 đặc trưng gộp không chọn được tập tốt hơn hẳn mua tất cả.
- **Mô tả phụ (36 phép so, KHÔNG phải kết quả — dễ trúng ngẫu nhiên):** đổi chiều giữa hai nửa: gap, open_vs_pm, pm_trend, dist_high60, dist_low60. Cùng chiều cả hai nửa: vol phiên trước cao → tệ (0,39 / 0,44 vs ~1,7–3,3; khớp EXP-02 "vol cao = phân phối"); 5 phiên trước rơi mạnh → tốt (2,36 / 2,69); **ngày cả thị trường cùng rơi** (SPY gap thấp nhất: 2,98 / 5,31; nhiều mã gap cùng ngày: 3,24 / 3,42) → tốt — nhưng đó là ít ngày, nhiều mã, nên n thật nhỏ. Ứng viên đăng ký riêng nếu muốn: "gap-down trong ngày cả thị trường gap-down" (cùng cơ chế cú bật giờ đầu EXP-11/13), kiểm forward.

## EXP-28 — Loại tin có tách được mã gap-down tin-riêng không? · ĐĂNG KÝ 2026-12-21 ~04:50 ET trước khi tải tin · `KHÔNG CHẠY ĐƯỢC` (thiếu tin lịch sử)
- **Nhóm (đóng băng):** sự kiện sạch của EXP-27 nằm ở ngày có ≤ 5 sự kiện (breadth ≤ 5 — gap vì tin riêng; ngày cả thị trường rơi bị loại vì lý do là vĩ mô). Mục tiêu như EXP-27: mua giá mở, giữ 5 phiên, phí 0,15%/chiều.
- **Tin:** IBKR reqHistoricalNews (DJ-N, DJ-RTG, DJ-RTPRO, BRFG, BRFUPDN), tối đa 50 tin mới nhất TRƯỚC 09:30 ET ngày gap, chỉ giữ tin đăng sau 16:00 ET phiên trước (cửa sổ qua đêm). Không thân bài, chỉ tiêu đề.
- **Phân loại mù giá:** người phân loại chỉ thấy mã, ngày, tiêu đề — không thấy gap, giá, kết quả. Mỗi sự kiện một catalyst_type theo bảng 12 loại của orb_stocks/classify_catalysts.py.
- **Hai nhóm:** CỨNG = earnings, guidance, fda_regulatory, legal_regulatory_action, ma_deal, management_change. MỀM = analyst_action, product_launch, rumor_unconfirmed, other, macro_or_sector_wide, no_clear_catalyst (kể cả không có tin nào).
- **Chuẩn phán ghi trước:** `ỨNG VIÊN` chỉ khi TB(MỀM) > TB(CỨNG) ở CẢ train và test, VÀ TB(MỀM) ở test > 0 với khoảng tin cậy 90% bootstrap theo ngày nằm trọn trên 0. Mô tả phụ: bảng theo từng loại; nhóm khối lượng premarket > $106M (gợi ý từ EXP-27) cắt chéo với CỨNG/MỀM.
- **Dừng ở bước tải tin (chưa phân loại, chưa tính lãi):** thử 10 sự kiện + dò độ sâu kho tin. Kho Dow Jones của IBKR (DJ-N, DJ-RTG) trả **0 tin** cho các ngày tháng 1–5/2026; lần dò trước thấy tin BMY sớm nhất 2026-08-07 → kho chỉ giữ ~4 tháng. Briefing chỉ còn vài dòng nâng/hạ hạng rải rác. Trong 335 sự kiện chỉ 94 nằm trong cửa sổ đó, toàn bộ ở nửa test → không làm được phép so train/test đã đăng ký. Không có lỗi hạn mức trong 10 + 12 yêu cầu đã gửi.
- **Hệ quả:** tin IBKR dùng được cho VẬN HÀNH (tin báo hằng ngày) và sổ paper forward, không dùng được để kiểm lùi một năm. Nguồn kiểm lùi khả dĩ: hồ sơ 8-K SEC EDGAR (miễn phí, đủ năm, chỉ bắt "tin cứng" do công ty nộp; cần email liên hệ) hoặc kho tin Polygon (cần key riêng).

## EXP-29 — "Giá mở trừ 10%" (thăm dò) · ĐĂNG KÝ 2026-12-21 trước khi tính
- **(a) Bracket SL = open × 0,90:** như EXP-26 (vào giá mở, TP = prev_close, giữ tối đa 5 phiên, chạm SL tính trước, mở cửa xuyên mức thì ra ở giá mở), chỉ đổi SL.
- **(b) Lệnh mua giới hạn = open × 0,90, hiệu lực trong ngày gap (09:30–15:59):** khớp ở giá giới hạn tại nến 1 phút đầu tiên có low ≤ mức đó; giữ tới đóng cửa phiên thứ 5 sau ngày gap, không stop. Báo tỉ lệ khớp.
- Cùng 1.005 sự kiện, phí 0,15%/chiều, train/test như cũ. Nhãn THĂM DÒ — không dùng làm bằng chứng.
- **Kết quả** (`exp29_open_minus10.py`, `reports/exp29_open_minus10.json`):
  - (a) SL −10%: train **+0,56%** · test **+0,36%** (median +1,47 / +2,03; thắng 56%; tệ nhất −12,8 / −21,1% do mở cửa xuyên mức). Thấp hơn giữ 5 phiên không stop (+1,49 / +1,38) về trung bình, nhưng median cao hơn và đuôi lỗ ngắn hơn. ~47% lệnh hết 5 phiên không chạm mức nào; SL chạm 16% (train) / 25% (test). Trung bình theo ngày ≈ 0.
  - (b) Mua giới hạn −10%: chỉ khớp **12/427 và 17/578 (~3%)** — quá hiếm để kết luận (TB +3,8 / +8,0% trên 29 lệnh là giai thoại; khớp đúng tại đáy nến còn lạc quan vì lệnh chạm giá chưa chắc khớp).
- **Bổ sung (2026-12-21, đăng ký trước khi tính, lần quét mức stop thứ 3 trên cùng dữ liệu — rủi ro chọn-theo-may tăng):** lặp (a) và (b) với 5% thay cho 10%.
- **Kết quả 5%** (`reports/exp29_open_minus5.json`, script = exp29_open_minus10.py với 0,95):
  - (a) SL −5%: train +0,53% · test **+0,005%** (median −0,31 / **−4,35**; thắng 49,6 / 43,8%). SL bị chạm 41% / 50% lệnh, phần lớn ngay ngày vào. Tệ hơn cả −10% lẫn không stop — stop càng gần càng bị quét trước cú hồi.
  - (b) Mua giới hạn −5%: khớp 80/427 (19%) · 118/578 (20%). TB +1,10% / +3,47% (median +1,98 / +0,43; thắng 60 / 52%; tệ nhất −18 / −25%). Train thấp hơn mua tất cả ở giá mở (+1,49), test cao hơn (+1,38) nhưng trung bình theo ngày chỉ +0,03 → dồn vào vài ngày. Không nhất quán.

## EXP-31 — Sổ $50k, $7.500 mỗi lệnh: giới hạn chỗ và biến thể A/B ở mức danh mục (thăm dò) · ĐĂNG KÝ 2026-12-21 ~23:15 ET trước khi tính
- **Vì sao:** Khanh đặt vốn $50k, 15%/lệnh = $7.500, sổ giấy đếm chỗ (6 chỗ = 50k/7,5k, chiếm chỗ khi B còn mở). EXP-25/26/29 chỉ đo theo từng lệnh; chưa ai đo ở mức danh mục, nơi giới hạn chỗ bỏ bớt lệnh — và EXP-27 gợi ý ngày nhiều mã cùng gap lại là ngày tốt, đúng những ngày giới hạn chỗ cắt nhiều nhất.
- **Nhãn trung thực:** `THĂM DÒ`. Mọi lệnh đơn của dữ liệu này đã được nhìn (EXP-25/26/29), nên kết quả chỉ dùng để chọn cấu hình cho sổ giấy forward, không phải bằng chứng lợi thế.
- **Sự kiện (đóng băng):** đúng 1.005 sự kiện sạch của EXP-25 (gap ≤ −3% lúc mở, prev_close ≥ $10, cùng luật loại bỏ), vào ở open nến 09:30. Phí 0,15%/chiều. Train ≤ 2026-04-30 / test ≥ 2026-05-01.
- **Biến thể lệnh:** A = giữ tới đóng cửa phiên thứ 5, không stop. B = TP prev_close, SL open × 0,90, tối đa 5 phiên, luật chạm như EXP-29(a) (kể cả nến 09:30, chạm SL tính trước, mở cửa xuyên mức ra ở giá mở).
- **Danh mục:** mỗi lệnh $7.500 cố định. 6 nhánh = {A, B} × {4 chỗ, 6 chỗ, không giới hạn (chỉ để so, cần thêm vốn)}. Trong một ngày, mã gap sâu nhất lấy chỗ trước (như máy quét). Lệnh chiếm chỗ từ ngày vào tới ngày ra; chỗ trống lại từ phiên SAU ngày ra (sáng hôm sau máy quét mới biết lệnh đã đóng). Mỗi nhánh chạy liên tục cả kỳ; số train/test tách theo ngày vào.
- **Báo cho mỗi nhánh, train/test/cả kỳ:** số lệnh vào, số lệnh bị bỏ vì hết chỗ, tổng lãi ròng $, % trên $50k, TB mỗi lệnh, sụt giảm lớn nhất của vốn đánh giá theo giá đóng cửa hằng ngày ($ và % trên $50k), ngày tệ nhất, số tháng dương. Mốc so: SPY mua-giữ $50k cùng kỳ.
- **Cách đọc ghi trước:** giữ cấu hình hiện tại (B, 6 chỗ) trừ khi một nhánh khác có tổng lãi $ cao hơn ở CẢ train và test VÀ sụt giảm lớn nhất không quá 1,5 lần của (B, 6 chỗ). Nhánh "không giới hạn" không được chọn (vượt vốn), chỉ để thấy giới hạn chỗ cắt bao nhiêu.
- **Giới hạn đã biết:** giả định khớp ở giá mở (tỉ lệ khớp thật sau giờ báo chưa đo trên dữ liệu lịch sử); 1 năm dữ liệu, thị trường đi lên.
- **Kết quả** (`exp31_portfolio.py`, `reports/exp31_portfolio.json`; 1.005 sự kiện, tự kiểm đạt; dùng cache Yahoo, không tải mới). Lãi ròng $ (train / test / cả kỳ), sụt vốn lớn nhất cả kỳ:
  - A 4 chỗ: +950 / +7.227 / +8.177 · sụt −11.551 (23% của $50k) · 156 lệnh, bỏ 849.
  - A 6 chỗ: +3.804 / +2.739 / +6.542 · sụt −13.027 (26%) · 230 lệnh, bỏ 775.
  - B 4 chỗ: +2.001 / +4.560 / +6.560 · sụt −10.144 (20%) · 209 lệnh.
  - **B 6 chỗ (hiện tại): +4.572 / −4.809 / −237** · sụt −11.300 (23%) · 296 lệnh, bỏ 709.
  - Không giới hạn (chỉ để so, cần tới 69 vị thế cùng lúc): A +107.480, B +33.560. TB mỗi lệnh khớp EXP-25 N (A 1,49/1,38%) và EXP-29a (B 0,56/0,36%) → mô phỏng nhất quán với các lần đo trước.
  - SPY mua-giữ $50k: +2.683 (31/10→30/4) / +3.380 (1/5→29/10) / +3.734 (31/10→5/11, kéo tới ngày ra lệnh cuối; SPY −4,7% trong 29/10→5/11). Ba cửa sổ khác nhau nên không cộng được; đối chiếu: 1,0537 × 1,0028 × 1,0676 × 0,9527 = 1,0747 khớp cả kỳ (phiên VPS phát hiện lệch, 21/12).
- **Theo cách đọc ghi trước:** không nhánh giới hạn nào thắng (B, 6 chỗ) ở cả hai nửa → giữ cấu hình hiện tại. Nhưng chính (B, 6 chỗ) lỗ ở nửa test và cả kỳ ≈ 0; các nhánh giới hạn đổi thứ hạng giữa hai nửa → khác biệt giữa chúng là nhiễu.
- **Cơ chế (mô tả, từ sự kiện của EXP-27):** 60% sự kiện (599/988) rơi vào ngày có ≥ 7 mã cùng gap, và đó là nhóm lãi TB cao nhất (train +2,56%, test +1,82%/lệnh, giữ 5 phiên). Sổ 6 chỗ đầy ngay trong những ngày đó nên bỏ phần lớn chúng; TB mỗi lệnh của nhánh giới hạn chỉ còn 0,2–1,2% so với 1,43% khi lấy hết. Giới hạn chỗ cắt đúng phần lãi.
- **Verdict:** `THĂM DÒ` — với $7.500/lệnh và 6 chỗ, sổ giấy không có lợi thế đo được trên năm dữ liệu này (cả kỳ: B 6 chỗ −$237, A 6 chỗ +$6.542 với sụt 26%; SPY +$3.734). Hướng đáng đăng ký tiếp (chưa tính): chia vốn theo số mã trong ngày thay vì $7.500 cố định, để không bỏ ngày nhiều mã.

## EXP-32 — Grid điều kiện chọn mã khi sổ chỉ có 6 chỗ (thăm dò, có hàng rào chọn-theo-may) · ĐĂNG KÝ 2026-12-22 ~00:00 ET trước khi tính
- **Vì sao:** EXP-31: sổ 6 chỗ × $7.500 bỏ phần lớn ngày nhiều mã; ưu tiên hiện tại (gap sâu nhất) không có cơ sở (gap đổi chiều giữa hai nửa ở EXP-27). Khanh yêu cầu grid search điều kiện chọn tín hiệu.
- **Nhãn:** `THĂM DÒ`. Mọi đặc trưng đã được nhìn ở EXP-27 trên chính dữ liệu này. Cấp cao nhất có thể đạt: ỨNG VIÊN cho sổ giấy forward.
- **Sự kiện, lệnh, danh mục:** như EXP-31 (1.005 sự kiện; A giữ 5 phiên; B TP prev_close / SL open×0,90; $7.500/lệnh; **6 chỗ**; chỗ trống từ phiên sau ngày ra; phí 0,15%/chiều). Chỉ dùng sự kiện có đủ 12 đặc trưng của EXP-27 (ghép theo mã + ngày; báo số bị loại).
- **Đặc trưng:** đúng 12 đặc trưng của EXP-27 (đều biết trước 09:30), không thêm.
- **Grid (đóng băng), mỗi cấu hình chạy cho cả A và B:**
  - G1 — thứ tự ưu tiên: 12 đặc trưng × 2 chiều (tăng/giảm) = 24 cách xếp hạng; hoà thì theo mã.
  - G2 — điều kiện lọc: 12 đặc trưng × 3 nhóm (dưới / giữa / trên 1/3, ngưỡng tính trên TRAIN) = 36 bộ lọc; mã không qua lọc thì không vào sổ; trong ngày ưu tiên gap sâu nhất như hiện tại.
  - Mốc: cấu hình hiện tại (lọc không gì, ưu tiên gap sâu nhất).
  - Tổng 60 cấu hình × 2 biến thể = 120.
- **Chọn:** với mỗi biến thể, cấu hình có tổng lãi $ cao nhất ở TRAIN. TEST chỉ đọc cho cấu hình được chọn.
- **Hai phép so ngẫu nhiên (đóng băng):**
  - (R) ưu tiên ngẫu nhiên: 200 lần xáo thứ tự trong ngày, không lọc → dải phân vị của tổng lãi test.
  - (S) chọn-theo-may: 200 lần, xáo giá trị đặc trưng giữa các sự kiện (giữ nguyên kết quả lệnh), chạy lại cả grid, lấy cấu hình tốt nhất ở train, ghi lãi test của nó → phân phối "tốt nhất trong 60 khi không có tín hiệu".
- **Chuẩn phán ghi trước:** `ỨNG VIÊN` chỉ khi cấu hình được chọn có lãi test > phân vị 95% của (R) VÀ > phân vị 95% của (S) VÀ lãi test > lãi test của cấu hình hiện tại VÀ sụt vốn cả kỳ không quá 1,5 lần cấu hình hiện tại. Thiếu một điều → không đổi cấu hình máy quét.
- **Báo:** bảng 60 cấu hình × 2 biến thể (train/test $, số lệnh), cấu hình được chọn, hai dải ngẫu nhiên, phân vị của cấu hình được chọn trong mỗi dải.
- **Kết quả** (`exp32_selection_grid.py`, `reports/exp32_selection_grid.json`; 988 sự kiện có đủ đặc trưng, loại 17; hạt giống R 0–199, S 1000–1199). Lãi $ test của cấu hình tốt nhất ở train:
  - A: lọc dist_low60 nhóm cao — train +23.825 → test **+2.880**; dải R (5/50/95%) −3.607 / +3.140 / +10.569 → hạng 48,5%; dải S −7.909 / +1.728 / +11.389 → hạng 59%. Mốc hiện tại test −1.785.
  - B: lọc pm_gap nhóm cao — train +13.660 → test **−4.593**; dải R −5.096 / +2.605 / +8.888 → hạng 6,5%; dải S −9.922 / −877 / +6.641 → hạng 24%. Mốc hiện tại test −2.891.
  - Top-5 train của B đều âm ở test (−4.593, −3.751, −3.145, +751, +11.225); dải S cho thấy "tốt nhất trong 60" khi không có tín hiệu vẫn đạt tới +11k test → độ rộng của nhiễu ở sổ 6 chỗ lớn hơn mọi khác biệt giữa cấu hình.
  - Tự kiểm: đếm lệnh khớp ở mọi cấu hình. Phép so mốc trong script là vòng tròn (gọi cùng hàm hai lần) — phiên VPS bắt được mốc EXP-32 lệch EXP-31. Đối chiếu thật (22/12 ~01:00 ET): chạy mô phỏng của EXP-32 trên đủ 1.005 sự kiện ra A +3.803,53 / +2.738,51, B +4.571,73 / −4.808,75 — khớp tuyệt đối EXP-31. Chênh chỉ do 17 sự kiện thiếu đặc trưng bị loại: bỏ 1,7% sự kiện làm A test đổi từ +2.739 sang −1.785 và B từ −4.809 sang −2.891, vì lệnh nào lấy chỗ thay đổi dây chuyền. Đó chính là độ nhạy của sổ 6 chỗ; các so sánh trong EXP-32 đều trên cùng 988 sự kiện nên verdict giữ nguyên.
- **Verdict:** `CHẾT` — không điều kiện lọc hay thứ tự ưu tiên nào trong 120 cấu hình vượt được thứ tự ngẫu nhiên ở nửa test; cấu hình thắng train rơi về giữa (A) hoặc đáy (B) dải ngẫu nhiên. Không đổi cấu hình máy quét. Mô tả phụ (không phán): trung vị của thứ tự ngẫu nhiên ở test (A +3.140, B +2.605) cao hơn mốc "gap sâu nhất trước" (A −1.785, B −2.891) — chưa kiểm, không dùng để đổi luật.

## EXP-33 — Sổ đầy thì bán vị thế cũ nhất để lấy chỗ (thăm dò) · ĐĂNG KÝ 2026-12-22 ~01:20 ET trước khi tính
- **Vì sao:** EXP-31: phần lãi nằm ở ngày nhiều mã, sổ 6 chỗ bỏ lỡ chúng. Khanh hỏi: bán vị thế sớm nhất để lấy chỗ thì sao. Một luật duy nhất, không grid.
- **Nhãn:** `THĂM DÒ` (cùng 1.005 sự kiện đã xem ở EXP-25..32).
- **Như EXP-31** (A giữ 5 phiên; B TP prev_close / SL open×0,90; $7.500/lệnh; 6 chỗ; ưu tiên gap sâu nhất; phí 0,15%/chiều; chỗ tự trống từ phiên sau ngày ra), **thêm một luật:** ở phiên D, với mỗi mã mới khi sổ đầy, bán vị thế có ngày vào sớm nhất (hoà: mã đang lãi ít nhất tính theo close phiên trước, rồi theo mã) ở **giá mở cửa phiên D**, tính phí bán; mã mới lấy chỗ đó. Vị thế vào cùng ngày D không bị bán. Vị thế đã bán không quay lại.
- **Báo** cho A và B: train / test / cả kỳ $, số lệnh, số lần bị bán sớm, lãi TB của lệnh bị bán sớm so với kết quả nếu giữ đủ luật cũ, sụt vốn lớn nhất (đánh dấu theo ngày), so với (biến thể, 6 chỗ) của EXP-31 và với không giới hạn.
- **Chuẩn phán ghi trước:** `ỨNG VIÊN` chỉ khi lãi $ cao hơn (biến thể, 6 chỗ) ở **cả** train và test VÀ sụt vốn ≤ 1,5× của nó. Thiếu một → không đổi.
- **Tự kiểm bắt buộc:** tắt luật bán (cờ) phải ra đúng số EXP-31 A_cap6 / B_cap6 trên 1.005 sự kiện; số vị thế mở không bao giờ > 6.
- **Kết quả** (`exp33_evict_oldest.py`, `reports/exp33_evict_oldest.json`; tự kiểm đạt: tắt luật bán ra đúng EXP-31 từng cent, không lúc nào > 6 vị thế, đếm lệnh khớp; cộng chéo train+test = cả kỳ khớp).
  - A: +11.359 / **−10.165** / +1.194 (6 chỗ: +3.804 / +2.739 / +6.542); 627 lệnh, 591 lần bán sớm; sụt −14.364 (29%).
  - B: +7.564 / **−11.004** / −3.440 (6 chỗ: +4.572 / −4.809 / −237); 426 lần bán sớm; sụt −19.524 (39%, quá 1,5×).
  - Lệnh bị bán sớm: A TB −$4 thực tế so với +$43 nếu giữ; B −$56 so với −$25. Bán ở giá mở phiên sau lấy đi đúng phần hồi phục mà lệnh đang chờ, và cộng thêm một lần phí.
- **Verdict:** `CHẾT` — thắng ở train, thua nặng ở test cả hai biến thể; sụt vốn tăng. Không đổi.
