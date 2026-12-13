# Bàn giao GitHub AI Piano Studio

Đích phát hành là repository **Private** [tote278/AI-Piano-Studio](https://github.com/tote278/AI-Piano-Studio), branch `main`. Bản xuất lấy nguồn tại checkpoint local `a78dce004aa8f04917d063af4f43863c9f4eeb6c` và chọn thêm các tài liệu, test, script và báo cáo phù hợp trong working tree. Checkout vận hành và lịch sử local vẫn nằm ở thư mục dự án gốc.

## Phạm vi phát hành

Frontend React/TypeScript, backend FastAPI, SQLite và worker Basic Pitch, Music Hub với 60 MIDI và nguồn quyền, Home Lab Compose/Caddy, Cloudflare, Tailscale và Control Center, script build/backup/restore, test, tài liệu handoff và báo cáo môn học.

Nội dung kiểm kê lịch sử có hostname, địa chỉ quản trị và đường dẫn dành cho laptop. Bản phát hành dùng lịch sử Git riêng. Các tag checkpoint local vẫn dùng cho lịch sử vận hành. Tag trên GitHub chỉ được tạo cho bộ phát hành đã duyệt và trỏ tới snapshot xuất. Các đường dẫn và địa chỉ minh họa trong tài liệu cần được thay bằng cấu hình của operator. Các installer nâng quyền của Home Lab xuất phát từ quy trình snapshot đã duyệt, kiểm checkpoint, CA và đường dẫn. Gói source có mã và hướng dẫn, nhưng kết quả cài mới đầy đủ Control Center trên một máy WSL khác còn UNKNOWN.

Dữ liệu production, credential, chứng chỉ và khóa riêng, runtime/cache, backup vận hành, bản ghi thô, các model nghiên cứu lớn và ảnh chưa rà soát nằm ngoài phạm vi upload. File ONNX phát hành được cấp lại từ nguồn đã ghim và kiểm hash. Giấy phép riêng của dự án đang chờ quyết định của chủ sở hữu.

## An toàn và cập nhật

Quét Gitleaks 8.30.1 đã chạy với redaction trên 25 commit và 15 tag local, working tree gồm path tracked và untracked ngoài ignore, index, và lịch sử bản xuất. Cảnh báo tại `tests/phase15c2_bridge.py:128` là dữ liệu fixture cho WebSocket handshake trong bài test. GitHub chỉ nhận bản xuất đã rà soát.

Các lần cập nhật sau, đồng bộ thay đổi đã duyệt vào checkout GitHub riêng, quét nội dung index và lịch sử sẽ push, kiểm branch main của remote rồi push fast-forward. Kiểm README, ảnh, Mermaid và clone sạch sau khi cập nhật. Tiếp tục lưu file cài đặt riêng, URL phiên public, log, tài khoản và backup trong môi trường vận hành.
