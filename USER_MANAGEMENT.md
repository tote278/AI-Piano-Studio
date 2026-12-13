# AI Piano Studio · Tài khoản và chế độ khách

Mở server thử nghiệm tại **http://127.0.0.1:8767** trên laptop. Vào **Đăng nhập** khi có tài khoản. Nút **Đăng ký** xuất hiện khi quản trị viên mở đăng ký. Tài khoản mới cần username 3–32 ký tự ASCII chữ, số hoặc gạch dưới, tên hiển thị và mật khẩu từ 12 đến 128 ký tự.

Chế độ khách cho phép chơi piano và mở MIDI từ máy để phát/luyện trong trình duyệt. Thư viện server, lưu lịch sử và AI cần đăng nhập. Windows Standalone vẫn chạy offline và tự mở theo launcher.

## Hồ sơ và phiên

Mở **Tài khoản** để xem tên, username, số lượt luyện, quota và các phiên. Ngôn ngữ, mapping và thiết lập piano được lưu theo tài khoản. Bạn có thể thu hồi phiên cũ hoặc đổi mật khẩu. Đổi mật khẩu yêu cầu đăng nhập lại trên mọi phiên. Các tab cùng trình duyệt đồng bộ việc đăng xuất hoặc đổi tài khoản.

## Thư viện và lưu trữ

Bài MIDI/audio, bản phối, lịch sử, AI job và cache thuộc tài khoản đang đăng nhập. Quota mặc định 500 MiB và có thể được chỉnh bởi quản trị viên. Khi quota đầy, ứng dụng trả lỗi và giữ các tệp đã lưu. Hàng đợi AI toàn server xử lý một worker CPU tại một thời điểm.

Trong **Tài khoản → Xuất dữ liệu của tôi**, tải ZIP gồm bài, bản phối, bài luyện, kết quả AI và cài đặt của chính bạn. Chờ tác vụ AI hoàn thành trước khi tạo bản xuất. Khi cần nhập vào tài khoản trên server, đưa ZIP cho operator được phép và chỉ định tài khoản đích. [Hướng dẫn quản trị](ADMIN_GUIDE.md) · [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md)
