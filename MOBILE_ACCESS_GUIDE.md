# Pilot truy cập AI Piano Studio trên điện thoại

URL dành cho mạng Wi-Fi đã khảo sát là `https://192.0.2.249:9444`. Caddy hiện nhận loopback ở cổng 9445. Chỉ dùng URL Wi-Fi sau khi chủ dự án xác nhận mạng tin cậy, cho phép IP điện thoại và nghiệm thu rule. Trong thời gian chờ, dùng Preview.2 hoặc Preview.3 từ laptop.

## Chuẩn bị trên điện thoại

1. Kết nối điện thoại vào cùng Wi-Fi riêng. Trong thông tin kết nối Wi-Fi, xem IPv4 của thiết bị và gửi địa chỉ đó để operator lập danh sách cho phép. Nếu IPv4 đổi, operator cần cập nhật kế hoạch.
2. Nhận tệp CA công khai `ca-lan.cer` trong `.release-build/phase15b-trust` từ operator qua kênh bạn tin cậy. Fingerprint SHA-256 của CA đang thử là `7C:19:A8:D7:20:D7:92:43:36:DD:23:DA:BE:12:0C:04:8A:DF:3E:50:B7:9A:0E:1D:CD:35:52:F6:B9:5A:FE:11`. Dùng fingerprint của bundle đang chạy nếu chứng chỉ đã được thay. Tệp này xác minh website Studio. Cấu hình xác thực Wi-Fi và các tệp key của server thuộc quy trình khác.
3. **iOS/iPadOS.** Mở chứng chỉ nhận được, cài profile trong Settings theo hướng dẫn của Apple. Với CA cài thủ công, vào Settings → General → About → Certificate Trust Settings và bật full trust cho đúng CA Studio. Mở Safari và kiểm tra chứng chỉ của URL. Gỡ profile thử trong Settings → General → VPN & Device Management khi kết thúc. [Cài profile trên iPhone/iPad](https://support.apple.com/en-us/102400) · [Tin chứng chỉ cài thủ công](https://support.apple.com/en-us/102390)
4. **Android.** Trên Pixel, mở Settings → Security & privacy → More security settings → Encryption & credentials → Install a certificate, chọn **CA certificate** và chọn tệp đã nhận. Nhãn có thể khác theo hãng máy. Mở Chrome và kiểm tra chứng chỉ của URL. Gỡ đúng CA qua mục Credentials khi kết thúc. [Google Pixel Help](https://support.google.com/pixelphone/answer/2844832)
5. Mở chính xác `https://192.0.2.249:9444` và kiểm tra trình duyệt xác minh chứng chỉ thành công. Nếu cảnh báo, dừng và kiểm tra địa chỉ, ngày giờ và CA. SAN của leaf hiện tại là IP `192.0.2.249`, leaf hết hạn sáng 15/12/2026 giờ Việt Nam.

## Checklist điện thoại thật

- Mở Studio ở Guest Mode, chạm và giữ một phím piano, rồi giữ hai phím cùng lúc. Thử thả từng ngón, cuộn ngoài khu vực phím, chuyển ứng dụng và quay lại. Xoay ngang và thử fullscreen nếu trình duyệt hiển thị tùy chọn.
- Import MIDI, thử Auto, Falling, Wait và Game. Kiểm tra nốt chờ tiến khi chạm đúng phím.
- Đăng nhập, mở Thư viện. Upload một MP3 hoặc WAV ngắn, chạy Audio → MIDI, nghe preview, lưu và tải MIDI. Mở bài vừa lưu trên laptop bằng cùng tài khoản.
- Trong khi điện thoại và laptop đang mở Studio, dùng một tài khoản thử thứ hai để kiểm tra trang riêng và thư viện chỉ hiện dữ liệu của tài khoản đó. Đăng xuất rồi dùng admin thu hồi phiên thử.
- Kiểm tra thêm từ thiết bị có IPv4 ngoài danh sách. Thiết bị đó phải bị chặn ở lớp kết nối. Ghi tên trình duyệt, hệ điều hành, thời điểm và các mục đạt/chưa đạt. [Vận hành và rollback](PRIVATE_SERVER_OPERATIONS.md)
