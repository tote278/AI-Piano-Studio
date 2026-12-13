# Lịch sử thay đổi

## 03/12/2026 · Phase 16.1 · Docker Dev

- Mở rộng Music Hub lên 60 MIDI Mutopia có nguồn, giấy phép và SHA-256. Thêm bộ lọc, tải MIDI và mở thẳng chế độ luyện.
- Cải thiện đăng ký trên điện thoại, hiển thị dung lượng tài khoản và thêm Chờ đánh trong AI Creator.
- Control Center đếm ngược 120 giây trước khi cho thử mở lại Quick Tunnel sau lỗi 429. [Nghiệm thu](PHASE16_1_MUSIC_HUB_HANDOFF.md)

## 03/12/2026 · Phase 16 · Docker Dev

- Mở tự đăng ký theo cấu hình operator, bổ sung hồ sơ và tùy chọn ghi nhớ 7 ngày.
- Music Hub có tuyển tập Mutopia, bộ lọc cá nhân và kho cộng đồng duyệt qua CLI local. AI Creator tạo MIDI theo seed với 5 phong cách.
- Control Center hiển thị lý do connector thất bại khi đăng ký Quick Tunnel. [Chi tiết triển khai và nghiệm thu](PHASE16_MUSIC_HUB_HANDOFF.md)

## 1.1.0-server-preview.3 · Phase 15A

- Caddy TLS loopback, giới hạn Host/Origin, Uvicorn Unix socket và Secure cookie staging.
- Cô lập owner qua HTTPS, monitor CPU/RAM/queue, log xoay vòng và backup v5 có checksum.
- Gói Linux amd64 có frontend build và cấu hình Compose. Linux Native và TLS PASS, Docker runtime UNKNOWN.

## 30/11/2026 · 1.0.0 · Phase 12

- Thêm gói ZIP Windows x64 gồm Python 3.12.10 nhúng, Salamander và Basic Pitch ONNX CPU. `start.cmd` chờ health và mở trình duyệt, `stop.cmd` đóng đúng phiên cùng worker.
- Cài đặt có sao lưu ZIP, xác thực và lên lịch khôi phục qua launcher. Giữ dữ liệu trước lần khôi phục để có thể rollback.
- Hướng dẫn VI/EN dùng mapping hiện tại và có bốn bài MIDI CC0. Thanh điều hướng trên màn hình hẹp tự giãn theo số hàng. [Bàn giao Phase 12](PHASE12_RELEASE_HANDOFF.md)

## 30/11/2026 · 0.11.0 · Phase 11

Tách màn hình nặng thành chunk tải theo nhu cầu, lập chỉ mục vùng nốt trong piano roll và giảm truy vấn SQLite khi duyệt thư viện. Cài đặt có mục Hệ thống. Launcher nhận IPv4/IPv6 loopback và cổng tùy chỉnh. [Bàn giao Phase 11](PHASE11_PERFORMANCE_HANDOFF.md) · [Khả năng chạy trên máy chủ](SERVER_READINESS.md)

## 30/11/2026 · 0.10.0 · Phase 10

- Thêm ba mức phối theo quy tắc, piano roll chỉnh nốt, quantize có mức tác động và preset phần đệm.
- Lưu và xuất MIDI có nguồn gốc riêng. Chuyển bài vào Auto, Guided, Wait, Falling, Game và Practice.
- Thêm thông báo về giới hạn Audio → MIDI và lối mở thẳng trình chỉnh. [Bàn giao Phase 10](PHASE10_AI_ARRANGEMENT_HANDOFF.md)

## 30/11/2026 · Phase 09C, thử nghiệm trong workspace

Đã thử model piano chuyên dụng FP32 với MIDI CC64. Ca quãng tám và C4 yếu cải thiện, sai số trường độ vượt trần. Bộ chọn model sản phẩm và phiên bản 0.8.0 giữ nguyên. [Bàn giao Phase 09C](PHASE09C_SPECIALIZED_PIANO_HANDOFF.md)

## 30/11/2026 · Phase 09B trong workspace

Thêm preset Piano Clean dùng cùng model Basic Pitch CPU. Trên đoạn chuẩn 30 nốt, số nốt thừa giảm từ 11 xuống 3 và sai số trường độ giảm từ 318,1 xuống 233,9 ms. Bộ kiểm định mới phát hiện nguy cơ bỏ nốt quãng tám. Giữ phiên bản 0.8.0. [Bàn giao Phase 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md)

## 30/11/2026 · Phase 09 trong workspace, chờ nghiệm thu

Bổ sung Basic Pitch ONNX chạy cục bộ, hàng đợi có hủy, lưu MIDI và mở để luyện. SQLite v4 lưu nguồn gốc cùng kết quả. Giữ phiên bản 0.8.0 vì bài kiểm chất lượng chính đạt 30 TP, 11 FP, 0 FN. [Bàn giao](PHASE09_AI_TRANSCRIPTION_HANDOFF.md)

## 2026-11-30 · 0.8.0 · Phase 08

- Khám phá Mutopia, tải có kiểm giấy phép, import MIDI/MP3/WAV, lưu bản thu, đánh dấu yêu thích và mở bài từ thư viện vào Studio.
- SQLite v3 lưu metadata và lịch sử mở bài. File media dùng SHA-256. Wheel quickjs-ng được đóng kèm cho Windows để dùng chung parser MIDI.
- 188 test đạt, có bằng chứng sampler online/offline và launcher. [Bàn giao Phase 08](PHASE08_ONLINE_MUSIC_LIBRARY_HANDOFF.md)


## 2026-11-29 · 0.7.0 · Phase 07

- Thêm Game chấm từng pitch và hướng timing. Practice hỗ trợ A–B, lượt hữu hạn hoặc vô hạn, tốc độ thích nghi và đánh giá Wait riêng.
- Thêm kết quả theo đoạn, gợi ý đoạn yếu, nghe lại phần tự đánh và tải MIDI. Lịch sử SQLite v2 lọc theo ngày/bài và so kết quả cùng cấu hình.
- Kiểm tra hồi quy 172 test trên Windows cùng launcher ở cổng riêng. [Bàn giao Phase 07](PHASE07_SCORING_PRACTICE_HANDOFF.md)

## 2026-11-29 · 0.6.0 · Phase 06

- Thêm Tự do, Tự phát, Hướng dẫn, Chờ đánh và Luyện nốt rơi. Chọn tay/track luyện, nhạc đệm và tiếng mẫu độc lập với bộ lọc Canvas.
- Wait chặn các onset ở biên trong scheduler. Nhận đủ pitch bằng nhiều lần nhấn theo thứ tự bất kỳ, hỗ trợ thử lại/bỏ qua, mapping riêng và Auto Octave.
- Tách cập nhật phím chọn khỏi toàn trang. Bổ sung test hồi quy scheduler, PCM, recorder và 15 lần đổi chế độ. [Báo cáo Phase 06](PHASE06_GUIDED_LEARNING_HANDOFF.md)

## 2026-11-29 · 0.5.0 · Phase 05

- Sửa phản hồi MIDI trên phím trắng/đen và mô hình Canvas. Phân biệt nhấn tay, playback, cùng cao độ, pedal và đuôi âm.
- Thêm Nốt rơi, fullscreen, căn âm vực, 88 phím, tự cuộn, lọc tay/track, ngưỡng C4, màu và tùy chỉnh lưới/nhãn. Timeline cập nhật BPM khi seek và stop.
- 112 test đạt. Đo đồng bộ với lịch native, benchmark 6.144 nốt và smoke chính `start.cmd` ở cổng thử riêng qua `UVICORN_PORT`. Cổng mặc định là 8765.
- [Bàn giao và bằng chứng](PHASE05_FALLING_NOTES_HANDOFF.md)

## 2026-11-29 · 0.4.0 · Phase 04
- Thêm parser SMF 0/1 PPQ giữ raw tick/event/metadata, tempo map hai chiều, FIFO note pairing theo track/channel/pitch; CC64 theo channel với thứ tự tick/track/order xác định.
- Transport dùng audio clock, preload theo bài, look-ahead 25/100 ms, play/pause/resume/stop/seek, speed 10–200%, transpose ±24 và phục hồi nốt/sustain. Hủy lịch bằng session/generation, xử lý hidden/suspend/stall an toàn.
- Tách manual/playback/channel, hủy voice tương lai và fade riêng; pedal không ảnh hưởng chéo. Đồng bộ input sau panic khi Space còn giữ. Giữ Web Audio/sample/preferences v1/backend schema.
- Kích hoạt timeline, import lỗi giữ bài cũ, highlight MIDI, hợp âm major/minor/slash; manual recorder và export SMF 0 PPQ480, round-trip. Không thêm hoặc nâng dependency; dừng trước Phase 05.
- Bổ sung test-first parser/ownership/transport/recorder, E2E import→export→reimport, input synthetic và PCM nhiều tempo/speed. Kết quả cuối ở TEST_REPORT.md.
- Gate cuối trên0.4.0:95/95 (75frontend,3backend,17browser), build/lint/typecheck đạt; smoke start.cmd và record/export/reimport đạt. Cổng người dùng ban đầu được giữ nguyên; chỉ chạy launcher khi cổng đã trống, dừng riêng server của nhiệm vụ sau smoke. Chưa nghe loa thực tế.

## 2026-11-29 · 0.3.0 · Phase 03
- Thêm piano lấy mẫu Salamander của Alexander Holm (CC BY 3.0), 30 MP3 đóng gói offline, giữ byte gốc, nguồn cố định và SHA-256; tổng 1,919 MiB.
- Tách engine Web Audio API khỏi React, cache theo nhu cầu, 64 voice, retrigger, release, sustain Space, volume tác động âm đang ngân và velocity mô phỏng.
- Theo dõi từng phím/pointer, hủy nốt đã nhả khi đang chờ tải; cleanup khi blur/ẩn tab/modal/unmount/đổi octave hoặc mapping. Giữ điều hướng, zoom, fullscreen và VI/EN.
- Thêm mapping A–Z có thông báo trùng và khôi phục, lưu cùng volume/velocity; tương thích localStorage của 0.2.0. Tách nốt chọn/held/sounding và trạng thái nạp/lỗi/thử lại.
- Bổ sung hồi quy, xác minh sample trong dist, giải mã 30 MP3 và đo PCM qua engine thật. Sửa anchor release được phát hiện qua so sánh tín hiệu offline, và giữ voice khi chỉnh slider volume.
- Windows: build/lint/typecheck đạt, 27 frontend + 3 backend + 14 browser test đạt. Đã chạy nguyên start.cmd và xác nhận footer 0.3.0, A/W/S, hợp âm, pedal và tín hiệu số ở localhost:8765. Chưa nghe trực tiếp trên loa laptop.
- Không triển khai chức năng của Phase 04–12.

## 2026-11-28 · Phase 01
Khởi tạo React/TypeScript/Vite/Tailwind, FastAPI/SQLite, kiểm thử tự động, cấu hình build/lint/typecheck và start.cmd cho Windows.

## 2026-11-28 · 0.2.0 · Phase 02
- Thêm studio tối song ngữ, mô hình bàn phím A0–C8, phối cảnh Canvas, xem nốt bằng chuột/phím laptop, zoom, cuộn, inspector, fullscreen và debug FPS.
- Lưu thiết lập qua lần mở, xác thực dữ liệu cũ/hỏng, thêm trạng thái khi API mất kết nối. Bổ sung timeline và thư viện ở trạng thái chờ có ghi mốc phát triển.
- Sửa trả focus khi đóng hộp thoại và xử lý phím nhả trong khi giữ modifier. Bổ sung kiểm thử hồi quy, kiểm tra giao diện hẹp, ngôn ngữ và asset local.
- Phân phối source kèm dist và 14 wheel có hash cho Windows x64/Python 3.12. Chuyển TestClient sang httpx2 sau cảnh báo ở Phase 01.
