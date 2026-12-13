# AI Piano Studio
Đầu mỗi phiên đọc AGENTS.md, ROADMAP.md, PROGRESS.md, ARCHITECTURE.md, CHANGELOG.md, README.md và TEST_REPORT.md. Kiểm tra cây source và lệnh khởi chạy trước khi sửa. Tiếp tục từ mục đang mở trong PROGRESS.md. Bảo toàn hành vi đã kiểm thử.
- Phát triển tuần tự. Một phase chỉ khép lại sau khi build, lint, typecheck và test chạy thành công. Ghi môi trường, số test, phạm vi, lỗi và giới hạn vào TEST_REPORT.md.
- Để các điều khiển chưa có engine ở trạng thái vô hiệu hóa hoặc chưa xuất hiện. Dữ liệu test chỉ nằm trong tests. Không dùng số đo, tiến độ hoặc bài hát giả trong studio.
- Local-first trên Windows, ưu tiên CPU, SQLite và dịch vụ loopback. Giữ byte âm thanh ngoài React state. Không nạp sample, model hoặc GPU runtime trong quá trình mở studio.
- Tách lớp trình bày khỏi MIDI, audio và AI. Chỉ bổ sung thư viện khi phase cần. Tôn trọng quyền truy cập nguồn nhạc. Giữ UI song ngữ.
- Cập nhật tài liệu và nêu rõ việc chưa kiểm chứng trên laptop thật. Dừng đúng phase người dùng yêu cầu.
