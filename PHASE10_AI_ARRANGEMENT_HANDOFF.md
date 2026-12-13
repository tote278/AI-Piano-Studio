# Phase 10 · Phối nhạc và chỉnh sửa MIDI

**AI Piano Studio 0.10.0.** Arrangement Studio chạy phối theo quy tắc và biên tập MIDI trên trình duyệt. Bạn có thể mở từ **Phối nhạc**, **Chỉnh sửa MIDI** trong thư viện hoặc kết quả Audio → MIDI, và **Chỉnh bản thu** tại Studio. Kết quả dùng được làm bài luyện độc lập với lịch sử riêng.

## Từ Audio → MIDI đến bài luyện

1. Nhập WAV/MP3 vào **Audio → MIDI**. Chọn Basic Pitch Cân bằng hoặc Piano Clean và phân tích.
2. Chọn **Chỉnh sửa MIDI**. Xóa nốt thừa, thêm nốt thiếu hoặc kéo mép phải để sửa trường độ. Bật/tắt snap, chỉnh velocity, chọn nhiều nốt, sao chép, dán, undo/redo hoặc nghe đoạn chọn.
3. Tạo bản phối nếu cần. **A · Nghe gốc** phát nguồn và **B · Nghe bản mới** phát bản sửa bằng cùng bộ phát. Đặt tên rồi lưu, xuất MIDI, chọn chế độ Studio hoặc **Học ngay**.
4. Dùng **Mở trong Studio** để phát hoặc luyện. Auto, Guided, Wait, Falling, Game và Practice nhận cùng định dạng MIDI. Vòng A–B, Adaptive Speed, bản thu, xuất bản thu và History dùng pipeline Studio hiện có.

[Ảnh chụp ứng dụng thật](tests/phase10-arrangement.png) · [MIDI gốc 30 nốt](tests/phase09-final.mid) · [MIDI chỉnh sửa 31 nốt](tests/phase10-example.mid) · [Kết quả A/B và SHA-256](tests/phase10-browser.json) · [WAV → Piano Clean → Editor → Falling](tests/phase10-ai-editor.json)

## Thuật toán và giới hạn

| Tính năng | Cách hoạt động |
|---|---|
| Mới bắt đầu | Lấy tuyến giai điệu, bỏ bớt nốt sát nhau, giảm đa âm và hạn chế bước nhảy octave. Có thể thêm phần đệm nếu người dùng chọn. |
| Trung cấp | Giữ giai điệu và một số nốt bass/nốt giữa. Giới hạn đa âm của lớp giản lược và bỏ bớt nhóm phụ quá gần. |
| Nâng cao | Giữ nốt nguồn theo mặc định. Có thể bật giản lược hoặc chọn thay đổi riêng như phần đệm hay octave. |
| Giai điệu | Ưu tiên track được chọn, hoặc track duy nhất có tên gợi ý giai điệu. Với track đa âm, chấm độ gần pitch trước, velocity, trường độ, onset theo nhóm và khoảng cách với bass. Hỗ trợ giới hạn pitch thủ công. |
| Chơi bằng laptop | Gập theo pitch class vào một hoặc hai octave dựa trên mapping và octave đang đặt. Giữ pitch ban đầu nếu chuyển gây đè nốt hoặc không có phím tương ứng. Danh sách nốt đã chuyển và cảnh báo xuất hiện cạnh thống kê. |
| Phần đệm | Bass đơn, block chord, broken chord, arpeggio và ballad. Nhận hợp âm đơn giản từ các nốt đồng thời hoặc dùng chuỗi hợp âm do người dùng nhập. Chọn tay, octave, density và velocity. Tempo chưa xác định hoặc hợp âm mơ hồ có thể khiến đoạn đệm bị bỏ qua. |
| Quantize | Grid tắt hoặc 1/4, 1/8, 1/16, 1/32. Tác động 0–100%, onset và duration độc lập. Dùng tick/PPQ của MIDI và tempo map nguyên gốc. BPM tự đặt tạo lưới theo thời gian, hữu ích khi 120 BPM chỉ dùng để mã hóa MIDI của Basic Pitch. |
| Phím, pedal và metadata | Piano roll 88 phím chỉnh nốt theo tick, có cuộn hai chiều và zoom. Các event tempo, controller như CC64, metadata, track và channel được đưa qua serializer. CC64 giữ nguyên vị trí bản gốc. Trình chỉnh chưa sửa trực tiếp CC64. |
| Độ khó | Hiện số nốt, mật độ, đa âm, phạm vi pitch, hợp âm lớn nhất, chuyển octave, bước cao độ trung bình và tốc độ lặp. Đây là đặc trưng dùng để so hai bản MIDI. |

Giản lược dùng quy tắc và có thể bỏ nốt người chơi muốn giữ. Người dùng có thể nghe, hoàn tác hoặc khôi phục nốt gốc. Phần đệm nhận hợp âm trưởng/thứ cơ bản, có thể chỉ định bass bằng ký hiệu như C/E. Hai octave vẫn có thể cần thao tác đổi octave trên laptop. Bản nguồn nhiều track có thể cần chọn track giai điệu rõ ràng. Bộ phối và chỉnh nhịp không thực hiện tách nhạc cụ từ audio.

## Kiến trúc và dữ liệu

- `frontend/src/arrangement` chứa trình chỉnh, bộ phối, thống kê và SMF serializer. Phiên chỉnh giữ lịch sử undo/redo trong bộ nhớ. Bản làm việc được serialize, parse lại và có fingerprint SHA-256 từ byte thực trước khi mở trong Studio.
- `ArrangementWorkspace.tsx` dùng MidiTransport và PianoEngine đang có. Khi nghe đoạn chọn, bộ phát cắt thời điểm kết thúc nốt tại biên đoạn và dùng audio clock của trình duyệt. Khi ngừng preview, bộ phát trả về bài và cấu hình trước đó.
- `POST /api/library/arrangements/{parent}?name=…&level=…` nhận SMF qua thao tác lưu có xác thực nội dung. Parent là SHA-256 của asset MIDI. Nguồn local hoặc bản thu mới được lưu qua API nhập thông thường, kết quả AI đi qua API lưu job. SQLite v4 lưu metadata gồm parent/root, mức phối, thông tin tác giả và provenance đã có. Byte MIDI và fingerprint bản nguồn được giữ. Lưu lại cùng bản có tính idempotent, bản con vẫn truy cập được khi nguồn bị xóa. Export, thư viện và điểm luyện tập dùng cùng fingerprint.
- Frontend gọi API tương đối cùng origin. `PIANO_STUDIO_DATA` cấu hình dữ liệu. Source, model, runtime và media đặt riêng. Mặc định ONNX CPU. Phát audio/clock ở trình duyệt. Tính fingerprint trên trình duyệt cần secure context, đáp ứng bởi loopback hiện tại hoặc HTTPS khi triển khai máy chủ.

Phần máy chủ public, Docker, xác thực đa người dùng và cloud thuộc Phase 13–15 trên lộ trình. Phase 11 vẫn là bước kế tiếp sau bàn giao này. [Lộ trình](ROADMAP.md)

## Quyết định Phase 09

Chủ dự án chấp nhận vận hành Audio → MIDI ở mức ước lượng. UI thông báo rõ có thể thiếu nốt, thừa nốt hoặc sai trường độ và dẫn đến trình chỉnh. Basic Pitch Cân bằng là mặc định, Piano Clean là tùy chọn. Phase 09/09B/09C giữ kết luận nghiên cứu trong evidence. [Bàn giao 09](PHASE09_AI_TRANSCRIPTION_HANDOFF.md) · [Bàn giao 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md) · [Bàn giao 09C](PHASE09C_SPECIALIZED_PIANO_HANDOFF.md)

Đã xác minh lệnh, executable, chủ sở hữu và tiến trình con trước khi dừng benchmark CPU 300 giây, tải wheel CUDA và trình cài CUDA thử nghiệm. Model/checkpoint và môi trường còn trên đĩa. Chưa có kết quả CUDA hoặc CPU 300 giây hoàn tất từ lần đo đó. Theo bản kê sao lưu, thư mục `.ai-piano-env` chiếm khoảng 3,54 GiB, `.ai-piano-cuda-env` khoảng 2,15 GiB kể cả wheel tải dở, và `.ai-piano-runtime` khoảng 164,5 MiB. Các thư mục nằm trong workspace cạnh source. [Tiến trình đã dừng](tests/phase10-stopped.json) · [Số byte từng thư mục](tests/phase10-backup.json)

## Nghiệm thu trên Windows

| Phạm vi | Kết quả |
|---|---|
| Build production, ESLint, Ruff, TypeScript và mypy | PASS |
| Hồi quy chung | PASS · 209/209, gồm 142 frontend, 28 backend và 39 Edge |
| E2E riêng Phase 10 | PASS · 3/3 trên Edge 158 với dist. Kiểm tra Undo/Redo, kéo nốt, copy/paste, quantize, nguồn bản thu, MIDI export, lưu thư viện, PCM A/B, Wait và Game. |
| Audio → MIDI | PASS chức năng · 10/10 kiểm thử kỹ thuật và hệ thống, upstream reference và launcher. E2E thêm đường Piano Clean → Editor → Falling Notes và PCM. |
| Cổng chất lượng nghiên cứu | FAIL như baseline. `check_ai.py` thoát mã 1 do `frozen-quality` và `quality-cases`. Điểm trước đây và toàn bộ evidence được giữ nguyên. |
| Dist chạy bằng `start.cmd` | PASS · API và footer 0.10.0, mở MIDI, đo PCM, Wait, lưu Game vào SQLite thử. |
| Ngoại tuyến, VI/EN và bố cục hẹp | PASS · browser E2E chặn request ngoài origin, chuyển ngôn ngữ và kiểm viewport 380 px. |
| Loa vật lý, mở máy chủ public | UNKNOWN · phép đo PCM lấy tín hiệu số. Triển khai máy chủ thuộc lộ trình sau. |

Chạy `scripts/check.py` và `scripts/smoke_launcher.py` bằng Python trong `.venv`. `scripts/check_ai.py` chạy trên bản sao cùng source/dist để việc tạo output không ghi đè evidence 09B. Trên baseline trước sửa, 196/196 kiểm thử hồi quy đạt và hai nhóm chất lượng cũng trả FAIL. [Hồi quy baseline](tests/phase10-baseline-regression.log) · [Hồi quy 0.10.0](tests/phase10-regression.log) · [E2E 3/3](tests/phase10-e2e.log) · [Launcher](tests/phase10-launcher.log) · [Mã thoát nhóm AI](tests/phase10-ai.json)

Bài đo trình chỉnh giữ nguyên SHA-256 nguồn và sinh bản sửa từ 30 lên 31 nốt. PCM RMS quan sát lần lượt 0,005795 và 0,013863 khi nghe A/B. Ứng dụng tạo một AudioContext. Byte MIDI tải xuống và byte lấy lại từ thư viện trùng nhau. Phiên Game ghi fingerprint của bản sửa. Lịch sử undo/redo của phiên chỉnh nằm trong bộ nhớ. Lưu hoặc xuất MIDI để giữ bản làm việc qua lần mở trang. [Số đo trình duyệt](tests/phase10-browser.json)

## Backup và rollback

Source và dist trước khi sửa có trong `C:/work/AI-Piano-Studio-before-phase10-20261130-165722.zip`. Snapshot SQLite nằm tại `C:/Users/operator\AppData\Local\AiPianoStudio\backups\before-phase10-20261130-165722\studio.sqlite3`. ZIP qua kiểm tra CRC, SQLite quick_check trả `ok`, schema v4. Thư mục dữ liệu khi sao lưu có 0 hàng media được quản lý. Đã đối chiếu SHA-256 của 228 tệp evidence Phase 09/09B/09C và các dependency, cấu hình model Basic Pitch. [Bản kê và SHA-256](tests/phase10-backup.json) · [Đối chiếu sau nghiệm thu](tests/phase10-preservation.json)

Khi cần rollback, giải nén ZIP vào thư mục mới cạnh workspace. Chạy bản đó với môi trường phụ thuộc đã thiết lập. Có thể sao chép snapshot DB sang thư mục dữ liệu thử riêng và đặt `PIANO_STUDIO_DATA` trỏ tới thư mục đó. Giữ thư mục dữ liệu hiện tại và các media mới để bảo toàn các bản chỉnh sửa đã lưu sau thời điểm backup.
