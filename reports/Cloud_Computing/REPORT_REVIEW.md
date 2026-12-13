# Biên bản kiểm tra báo cáo

Đợt kiểm 06/12/2026. Báo cáo gồm 42 trang A4, trong đó 33 trang nội dung từ Chương 1 đến hết Chương 9. Có 23 hình, 13 bảng đánh số theo chương và hai bảng phần đầu dành cho thông tin sinh viên và từ viết tắt. Tài liệu kèm theo có 50 câu vấn đáp và kịch bản demo 9 phút.

| Hạng mục | Kết quả | Phạm vi |
| --- | --- | --- |
| Word và PDF | PASS | Microsoft Word cập nhật field và xuất PDF 42 trang. Kiểm ảnh render toàn bộ trang và kiểm bounds văn bản. Không có trang trống, khung bảng vỡ hoặc caption tách khỏi hình |
| Font và dàn trang | PASS | Thân bài Times New Roman 13 pt, Heading 1 16 pt và Heading 2–3 14 pt in đậm. Thân bài căn đều, thụt 1 cm và giãn 1,5. A4, lề trái 3 cm, ba lề kia 2 cm. Font PDF chứa ký tự tiếng Việt. Font thứ hai trong một số field chỉ xuất hiện ở ký tự khoảng trắng |
| Điều hướng | PASS | Một mục lục tự động, hai danh mục tự động, caption SEQ và số trang PAGE. Đối chiếu chín mục chương, 23 hình và 13 bảng đến trang thực tế trong PDF |
| Tham khảo | PASS | 20 nguồn ngoài truy cập được ở lượt kiểm, 5 mục nội bộ. Trích dẫn trong phần liên quan và bản đồ nguồn theo chương |
| Kiến thức cloud | PASS | NIST, IaaS/PaaS/SaaS và bốn mô hình triển khai được phân biệt. Home Lab là self-hosted có Cloudflare ingress. AWS là phương án đề xuất, autoscaling và HA chưa triển khai |
| SQL và storage | PASS | SQL là ngôn ngữ, SQLite là hệ quản trị nhúng. Xác minh registry v5 và DB owner v4 bằng DDL/PRAGMA fixture read-only. ERD giữ FK trong từng file, trình bày snapshot MIDI BLOB riêng với media owner |
| Docker và mạng | PASS | WSL2 có Linux kernel trong máy ảo nhẹ; Docker dùng chung kernel đó. Image, process container, writable layer và volume có vai trò riêng. Edge, tunnel, HTTP nội bộ và Unix socket được chỉ đúng chặng |
| Bảo mật và rollback | PASS | Kiểm ranh giới auth, quyền và tenant. Nêu hashing và encryption riêng. Phân biệt 429 của API cấp tunnel với 429 do quá ngưỡng request đang xử lý. Serve từ xa ghi PENDING |
| Kiểm tra ảnh và thông tin riêng | PASS | Dùng ảnh thực và sơ đồ kỹ thuật. Rà ảnh và tìm mẫu secret trong PDF. Ảnh Control Center cắt phần URL; ảnh quản trị mới chỉ hiển thị cổng đăng nhập. Thông tin cá nhân cần điền được để trống |
| Trạng thái hệ thống | PASS | Health và giao diện trang chủ truy cập được ở thời điểm đo; Kuma 8 Up, 2 Paused. Phép đo trên laptop đi qua edge. Ảnh và xác nhận cũ được ghi rõ môi trường |
| Kiểm chất lượng chuyển âm Phase 09B | FAIL | Kết quả lịch sử. Hai tiêu chí không đạt là trường độ và recall quãng tám. Quyết định giữ 0.8.0 áp dụng cho phase nghiên cứu đó |
| Mobile còn thiếu | UNKNOWN | Đăng ký, tải MIDI và Editor trên iPhone vật lý chưa có evidence. Safari đã xác nhận nghe đàn và tìm, nghe thử Für Elise |
| 429 thực trên EXE mới | UNKNOWN | Test cooldown bằng mô phỏng đã PASS. Sự kiện 429 thực trước đó thuộc phiên connector cũ |
| Docker inspect trực tiếp | UNKNOWN | Operator không có quyền đọc Docker socket. Báo cáo dùng snapshot đã lọc, Compose và tên asset của bản build để đối chiếu. Chưa gán digest container live từ tên bundle frontend |
| Backup mới và CA dài hạn | PENDING | Receipt Dev cũ và restore riêng trên candidate đã có. Archive chứa toàn bộ dữ liệu mới nhất, CA mới và lưu bản sao ngoài laptop vẫn thuộc đợt bảo trì riêng |

## Kết quả phản biện chuyên ngành

Lượt đọc độc lập đã đối chiếu các claim với NIST, Compose, schema và biên bản nghiệm thu. Đã sửa mô tả piano roll thành HTML/CSS, giữ Canvas cho phần nốt rơi và thay câu mô tả chung về Phase 09B bằng hai số đo dẫn tới FAIL. Đã kiểm lại BLOB cộng đồng, đường socket, giới hạn tài nguyên và trạng thái iPhone trong bản xuất cuối.

| Tiêu chí | Điểm trên 5 | Nhận định |
| --- | --- | --- |
| Vấn đề và phạm vi | 5 | Câu hỏi rõ, gắn quy trình triển khai tự quản lý |
| Bối cảnh và nguồn | 4 | Có đối chiếu chuẩn và tài liệu chính thức theo từng chương |
| Phương pháp và bằng chứng | 4 | Phân biệt candidate, production read-only, xác nhận thiết bị thật và fixture cơ sở dữ liệu |
| Phân tích và giới hạn | 4 | Số đo ghi điều kiện. Chưa có tải đỉnh, công suất điện thực đo hoặc RPO/RTO cam kết |
| Trình bày và trích dẫn | 4 | Các chương có hình và bảng liên quan. Có bản đồ truy nguồn kèm báo cáo |

Thông tin khoa, giảng viên, lớp, nhóm và sinh viên chờ điền vào Word. Lượt kiểm chỉ tạo các tệp báo cáo, không thay đổi ứng dụng hoặc cấu hình Home Lab.
