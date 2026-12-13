# Bàn giao GitHub AI Piano Studio

Đích phát hành là repository **Private** [tote278/AI-Piano-Studio](https://github.com/tote278/AI-Piano-Studio), branch `main`. Bản xuất lấy nguồn tại checkpoint local `a78dce004aa8f04917d063af4f43863c9f4eeb6c` và chọn thêm các tài liệu, test, script và báo cáo phù hợp trong working tree. Checkout vận hành và lịch sử local vẫn nằm ở thư mục dự án gốc.

## Phạm vi phát hành

Frontend React/TypeScript, backend FastAPI, SQLite và worker Basic Pitch, Music Hub với 60 MIDI và nguồn quyền, Home Lab Compose/Caddy, Cloudflare, Tailscale và Control Center, script build/backup/restore, test, tài liệu handoff và báo cáo môn học.

Nội dung kiểm kê lịch sử có hostname, địa chỉ quản trị và đường dẫn dành cho laptop. Bản phát hành dùng lịch sử Git riêng. Các tag checkpoint local vẫn dùng cho lịch sử vận hành. Tag trên GitHub chỉ được tạo cho bộ phát hành đã duyệt và trỏ tới snapshot xuất. Các đường dẫn và địa chỉ minh họa trong tài liệu cần được thay bằng cấu hình của operator. Các installer nâng quyền của Home Lab xuất phát từ quy trình snapshot đã duyệt, kiểm checkpoint, CA và đường dẫn. Gói source có mã và hướng dẫn, nhưng kết quả cài mới đầy đủ Control Center trên một máy WSL khác còn UNKNOWN.

Dữ liệu production, credential, chứng chỉ và khóa riêng, runtime/cache, backup vận hành, bản ghi thô, các model nghiên cứu lớn và ảnh chưa rà soát nằm ngoài phạm vi upload. File ONNX phát hành được cấp lại từ nguồn đã ghim và kiểm hash. Giấy phép riêng của dự án đang chờ quyết định của chủ sở hữu.

## An toàn và cập nhật

Quét Gitleaks 8.30.1 đã chạy với redaction trên 25 commit và 15 tag local, working tree gồm path tracked và untracked ngoài ignore, index, và lịch sử bản xuất. Cảnh báo tại `tests/phase15c2_bridge.py:128` là dữ liệu fixture cho WebSocket handshake trong bài test. GitHub chỉ nhận bản xuất đã rà soát.

Các lần cập nhật sau, đồng bộ thay đổi đã duyệt vào checkout GitHub riêng, quét nội dung index và lịch sử sẽ push, kiểm branch main của remote rồi push fast-forward. Kiểm README, ảnh, Mermaid và clone sạch sau khi cập nhật. Tiếp tục lưu file cài đặt riêng, URL phiên public, log, tài khoản và backup trong môi trường vận hành.

## Kiểm chứng sau phát hành

Ngày 13/12/2026, giờ Việt Nam. GitHub xác nhận owner \`tote278\`, visibility \`PRIVATE\` và branch mặc định \`main\`.

| Hạng mục | Kết quả |
| --- | --- |
| Source đã clone và kiểm thử | **PASS** tại commit \`a0471a730ed3659b8434f43de0b2a89e1d22e714\`, với 527 file và pack Git của clone khoảng 8.45 MiB. Blob lớn nhất là WAV fixture 2.628.404 byte. |
| Build từ GitHub | **PASS**. \`npm ci\`, build, ESLint, Ruff, TypeScript và mypy đạt. Có 153 test Vitest đạt, 44 test Python đạt và một test skip trên Windows, cùng 39 test Edge đạt. |
| Hồi quy checkout Windows | **PASS** sau khi thêm \`.gitattributes\` giữ nguyên byte dữ liệu theo checksum. Bản clone đầu tái hiện Git chuyển xuống dòng của README Salamander. Bản clone mới khớp hash và chạy lại test. |
| README và nội dung | **PASS**. GitHub Markdown API render README với 2 khối Mermaid. Parser Mermaid kiểm cả hai sơ đồ. 28 liên kết tương đối và 7 hình README có file tương ứng. |
| Git history và dữ liệu nhạy cảm | **PASS** trong phạm vi quét. Lịch sử bản xuất và clone chỉ có cảnh báo fixture WebSocket đã xác minh. Không thấy database, khóa riêng hay file \`.env\` thật trong index. |
| Home Lab runtime | WSL không chạy ở thời điểm kiểm trước và sau. Đợt phát hành không khởi động hoặc dừng WSL, Docker, Portainer, Kuma, Studio hay Cloudflare. Health runtime hiện hành **UNKNOWN**. |
| Cài Home Lab trên máy mới | **UNKNOWN**. Nghiệm thu clone Windows bao gồm source ứng dụng và test trình duyệt. Chưa lặp lại cấp chứng chỉ và cài các systemd unit trên host khác. |

## Releases

- [Windows Standalone 1.0.0](https://github.com/tote278/AI-Piano-Studio/releases/tag/windows-standalone-1.0.0) có ZIP gốc 95.519.406 byte và checksum SHA-256.
- [Linux Server Preview 3](https://github.com/tote278/AI-Piano-Studio/releases/tag/linux-server-preview.3) có ZIP gốc 3.626.178 byte và checksum SHA-256. Release được đánh dấu pre-release.
- Cả bốn asset trên GitHub đã kiểm digest với file local. Hai tag phát hành trỏ tới \`ddf16aff58fa4555fae759b4db47a19610d9a0cd\`, snapshot xuất ban đầu. ZIP hiện hành là các artifact lịch sử đã nghiệm thu của từng phase.
- Control Center đã upload source, icon, lockfile và script build. Bộ EXE hiện có phụ thuộc checkout và runtime PySide6 đi kèm. Chưa có đầy đủ hồ sơ điều khoản phân phối kèm thư mục đóng gói, nên release binary này **PENDING**. Artifact đã nghiệm thu vẫn ở máy chủ.

Commit ghi biên bản này nằm sau commit source kiểm thử. Dùng \`git rev-parse HEAD\` để lấy SHA mới nhất tại checkout đã clone.
