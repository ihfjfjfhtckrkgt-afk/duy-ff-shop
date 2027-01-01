# DUY FF SHOP — bản nâng cấp

## Chức năng giữ lại
- Đăng ký/đăng nhập; mật khẩu băm bằng Werkzeug.
- Ví nội bộ; yêu cầu nạp tiền và Admin duyệt thủ công sau khi đối chiếu sao kê thật.
- QR Vietcombank công khai; không kết nối trực tiếp tài khoản ngân hàng.
- Vòng quay và túi mù; Admin chỉnh trọng số giải, giá và kho acc.
- Lịch sử lượt chơi, chatbot AI qua API key tùy chọn.

## Chức năng nâng cấp
- Hồ sơ khách hàng, hạng VIP theo tổng chi tiêu, điểm thưởng và mã giới thiệu.
- Mã giảm giá theo phần trăm/số tiền, giới hạn lượt; mỗi tài khoản dùng một lần; áp dụng cho lượt chơi tiếp theo.
- Giới thiệu bạn bè: đăng ký qua link giới thiệu cộng 50 điểm cho người giới thiệu.
- Chat trực tiếp tại `/support` và `/admin/support`.
- Điểm danh mỗi ngày nhận 10 điểm.
- Bảng xếp hạng theo tổng chi tiêu, sau đó theo điểm.
- Thống kê doanh thu lượt chơi, hoàn tiền, giá vốn acc và lợi nhuận ước tính tại `/admin/finance`.
- Khiếu nại/hoàn tiền tại `/complaints` và `/admin/complaints`.
- Thông báo trong website cho một số sự kiện nạp tiền, kết quả quay, điểm danh và phản hồi Admin.
- Tải backup thủ công trong Admin và script sao lưu tự động `backup_db.py`.
- Chặn đăng nhập sai liên tiếp theo session; phân quyền Admin; giao diện bảng và biểu mẫu co giãn cho điện thoại.

## Chạy thử local
Yêu cầu Python 3.11+.

macOS/Linux:
```bash
cd duy-ff-shop
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Windows PowerShell:
```powershell
cd duy-ff-shop
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Sửa `.env`: đặt `SECRET_KEY` dài/ngẫu nhiên, `ADMIN_USERNAME`, `ADMIN_PASSWORD` mới. Chạy `python app.py`, mở `http://127.0.0.1:5000` và đăng nhập Admin bằng thông tin trong `.env`.

## Kiểm thử đề xuất
1. Tạo hai tài khoản khách; thử link `/register?ref=MA_GIOI_THIEU`.
2. Admin thêm acc và giá vốn; tạo mã giảm giá trong trang Admin.
3. Khách điểm danh, áp mã, quay/túi mù và kiểm tra lịch sử/số dư.
4. Khách gửi chat và khiếu nại; Admin trả lời hoặc xử lý hoàn tiền.
5. Mở `/admin/finance`, `/leaderboard`, `/notifications` và thử giao diện trên điện thoại.
6. Chạy `python backup_db.py`; kiểm tra thư mục `backups`.

## Sao lưu tự động
Linux cron chạy mỗi ngày lúc 02:00:
```cron
0 2 * * * cd /duong-dan/duy-ff-shop && /duong-dan/duy-ff-shop/.venv/bin/python backup_db.py >> backups/backup.log 2>&1
```
Windows: tạo Task Scheduler chạy `python.exe backup_db.py` hằng ngày. Mặc định giữ 30 bản gần nhất; cấu hình `BACKUP_KEEP` để đổi.

## Giới hạn trước khi mở bán thật
- Chưa có webhook ngân hàng. QR chỉ giúp khách chuyển khoản; Admin phải đối chiếu giao dịch thật trước khi duyệt nạp. Không yêu cầu khách cung cấp OTP, mật khẩu hoặc thông tin ngân hàng.
- Chat AI cần `OPENAI_API_KEY`; chưa có key thì chatbot dùng câu trả lời dự phòng. API key và chi phí thuộc tài khoản chủ shop.
- Bảo mật hiện có băm mật khẩu, phân quyền Admin và giới hạn đăng nhập sai cơ bản; **chưa đủ để mở public nhận tiền thật**. Cần bổ sung CSRF protection, rate-limit theo IP, xác minh tài khoản, audit log đầy đủ, HTTPS, kiểm thử bảo mật và khóa giao dịch cạnh tranh.
- Dùng PostgreSQL và backup phù hợp nếu chạy nhiều worker. Script backup chỉ hỗ trợ SQLite.
- Lợi nhuận là ước tính từ lượt chơi, hoàn tiền và giá vốn acc; chưa tính phí thanh toán, thuế, vận hành.
- Chỉ bán acc có quyền chuyển nhượng; kiểm tra điều khoản game và quy định pháp luật liên quan. Tỷ lệ giải phải công bố chính xác, không âm thầm đổi sau khi khách mua lượt.

## Lưu ý dữ liệu
Bản nâng cấp thêm các bảng mới. Với database cũ, `db.create_all()` tạo bảng mới và migration bổ sung `stock.cost_price`; hãy backup trước khi nâng cấp. Không xóa `instance/shop.db` nếu muốn giữ dữ liệu cũ.


## DUY FF SHOP V3 — chức năng mới
- Chợ acc: `/market`; Admin đăng acc trong `/admin/v3/catalog` bằng ID acc kho.
- Flash Sale: Admin tạo tại `/admin/v3/flash-sale`; API đếm ngược `/api/v3/flash-sale`. (Hiện là chiến dịch hiển thị, chưa tự giảm giá ở checkout.)
- Đánh giá acc: `/reviews/<stock_id>`; chỉ người mua acc đó mới đánh giá.
- Phân quyền nhân viên: `/admin/v3/staff`; vai trò support/catalog/finance được lưu. Admin vẫn là người duy nhất truy cập các route quản trị nhạy cảm hiện tại.
- Thống kê khách hàng: `/admin/v3/analytics`.
- DUY AI: API `/api/v3/ai-advisor`, dùng `OPENAI_API_KEY`.
- PWA: manifest và service worker; cài đặt yêu cầu HTTPS hoặc localhost.
- Telegram: cấu hình `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; hàm gửi tin `notify_new_order()` có sẵn để gọi từ luồng đơn hàng.
- Webhook thanh toán: endpoint `/api/v3/payment/webhook/<provider>` chỉ ghi nhận sự kiện khi có secret; **chưa tự cộng ví** vì cần tích hợp schema chữ ký và đối soát riêng của nhà cung cấp được chọn.
- Chấm điểm rủi ro: `risk_score()` tạo sự kiện cảnh báo; đây là luật heuristic, không phải AI chống gian lận đã được huấn luyện.
- Huy hiệu: model và hàm `award_badges()`; cần gọi sau luồng mua/điểm danh tương ứng để trao tự động.

## Cấu hình V3
Thêm vào `.env` nếu dùng tích hợp:
```env
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
# Ví dụ webhook provider; đặt secret riêng, không dùng chung mật khẩu
SEPAY_WEBHOOK_SECRET=
```

## Nâng cấp dữ liệu từ V2
1. Dừng app V2.
2. Sao lưu `instance/shop.db` và cả thư mục `instance/`.
3. Giải nén V3 vào thư mục mới.
4. Chép database V2 vào đúng đường dẫn `instance/shop.db` của V3 (giữ nguyên `.env` và backup).
5. Cài dependencies và chạy `python app.py`; `db.create_all()` tạo các bảng V3 mới.
6. Không xóa hoặc đổi tên database cũ trước khi xác nhận đăng nhập, ví, kho acc và lịch sử vẫn còn.
