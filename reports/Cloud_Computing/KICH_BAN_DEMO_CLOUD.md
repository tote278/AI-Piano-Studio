# Kịch bản demo AI Piano Studio

**Thời lượng 9 phút.** Người điều khiển dùng laptop. Người hỗ trợ cầm điện thoại 5G. Tất cả thao tác ghi dùng tài khoản demo đã được phép và một audio ngắn có quyền sử dụng.

## Chuẩn bị trước giờ

- Mở Control Center, kiểm WSL2, Docker, health và Kuma. Nếu đã được duyệt mở demo, sao chép URL **hiện hành** hoặc dùng QR sau khi gate đạt. Dùng Safari trên mạng di động thử mở trang, chạm một phím và xác minh phiên riêng của tài khoản demo.
- Chuẩn bị một tệp audio ngắn và bản MIDI kết quả đã kiểm. Giữ PDF, sơ đồ, ảnh nghiệm thu và một bản chạy local đã xác minh trên laptop. Đăng nhập trước vào Portainer và Kuma bằng tài khoản được phép, tắt thông báo và che vùng thông tin riêng khi chiếu.
- Chuẩn bị cửa sổ trình duyệt riêng cho tài khoản demo. Nếu cần đưa thao tác đăng ký vào bài, kiểm trước trạng thái mở đăng ký và dư số tài khoản rồi dùng đúng tài khoản đã được duyệt cho buổi diễn tập.

| Thời gian | Thao tác trình chiếu | Ý cần nói |
| --- | --- | --- |
| 0:00–0:45 | Mở Control Center, chỉ trạng thái và URL tạm | Chủ dự án vận hành laptop. Control Center điều phối, kiểm TLS và lấy receipt |
| 0:45–1:30 | Mở Hình 5.1 trong PDF | Windows chạy Ubuntu WSL2. Docker chia sẻ kernel Linux và cô lập tiến trình |
| 1:30–2:20 | Mở Portainer, xem project, network và volume | Image là gói, container là phiên; volume giữ SQLite và media khi thay container |
| 2:20–3:05 | Mở Kuma, chỉ monitor live và backup | Giải thích health, heartbeat và ngưỡng TLS. Paused là theo cấu hình |
| 3:05–4:20 | Quét QR hoặc dán URL vào điện thoại 5G, mở trang và chạm đàn | Lần đường HTTPS đến edge, connector outbound, Caddy và Unix socket. Âm thanh chạy local trên điện thoại |
| 4:20–5:30 | Vào tài khoản demo, mở Thư viện, tìm Für Elise, tải MIDI | React gửi HTTP đến API. SQLite giữ metadata và phiên; thư viện tư có media riêng |
| 5:30–7:10 | Upload đoạn audio được phép, chạy Audio → MIDI, mở hoặc tải kết quả | Validation, hàng đợi, một Basic Pitch CPU worker và kết quả theo owner |
| 7:10–8:00 | Mở sơ đồ phân tầng và ERD | FastAPI xác minh cookie và chọn owner. Bản cộng đồng là snapshot BLOB trong registry |
| 8:00–9:00 | Mở sơ đồ kiến trúc AWS đề xuất, kết luận | EC2/EBS có thể giữ SQLite trên một máy. Nhiều replica cần session, DB, media và queue dùng chung |

## Phương án trình diễn tại laptop

Nếu đường public hỏng, báo ngắn rằng đường kết nối ngoài đang lỗi và chuyển sang bản local đã kiểm trước. Ưu tiên Piano Docker tại HTTPS loopback 9448 với trust đã xác minh. Nếu tài khoản demo của Dev chỉ có ở registry Dev, dùng phiên local đã chuẩn bị riêng hoặc mở Windows Stable, phát đàn và thử pipeline tại chỗ. Nói rõ phần nào là demo live và phần nào là ảnh nghiệm thu. Trường hợp job chưa hoàn tất khi tới mốc 7:10, mở MIDI kết quả đã kiểm và minh họa màn hình hàng đợi.

Nếu gặp 429 khi mở một Quick Tunnel mới, dùng phần local trong thời gian Control Center đếm ngược 120 giây. Các thao tác Portainer chỉ quan sát. Tránh chia sẻ mật khẩu, khóa, receipt thô hoặc URL cũ khi chiếu.

Câu chốt gợi ý: “Thí nghiệm chứng minh một dịch vụ trên laptop có thể phục vụ trình duyệt qua Internet. Khi cần tăng tải hoặc tăng độ sẵn sàng, nhóm sẽ đo nhu cầu và thiết kế lại phần dữ liệu phải chia sẻ trước khi tăng số máy.”
