# AI Piano Studio · Phase 07 · Scoring & Practice

**0.7.0 · 29/11/2026 · Windows 11 x64 · Python 3.12.4 · Edge 158.0.4370.45**

## Dùng thử trên laptop

1. Mở `start.cmd` trong thư mục dự án và mở địa chỉ localhost mà launcher hiển thị. Nếu 0.6.0 đang chạy ở cổng mặc định, có thể chọn cổng khác bằng `$env:UVICORN_PORT='8766'` trước khi chạy `.\start.cmd` trong PowerShell.
2. Mở một file MIDI. Chọn tay hoặc track trong **Tùy chọn luyện**. Chọn **Bắt đầu Game**, đánh các nốt bằng bàn phím hoặc chuột và xem phản hồi sát hàng phím. **Thiết lập lượt luyện** cho phép chọn dung sai hoặc ẩn phản hồi từng nốt.
3. Trong kết quả, chọn **Luyện đoạn yếu**. Có thể kéo hai thanh A/B, lấy mốc ngay tại con trỏ MIDI hoặc đặt lại toàn bài. Chọn số lượt, bật **Tốc độ thích nghi** nếu muốn rồi bấm **Bắt đầu Practice**. Chọn **Chờ đánh** trước khi bắt đầu Practice để luyện hợp âm theo từng bước.
4. Chọn **Nghe bản thu** hoặc **Tải MIDI bản thu** khi lượt có input tay. Có thể dùng **Thu bản mới** riêng. Mở **Lịch sử** để xem lại theo ngày, bài hoặc cấu hình. Bản thu MIDI nằm trong bộ nhớ của tab, cần tải xuống trước khi đóng.

## Kiến trúc và quy tắc timing

Parser đọc tick, tempo, track, channel, note ID và thời điểm theo giây của bài. LearningEngine nhóm cùng tick và lọc tay, track, transpose và vùng 88 phím. Một pitch trùng giữa nhiều track tại cùng tick có một mục tiêu vật lý. Game dùng Falling. Practice dùng Guided, Falling hoặc Wait đã chọn. Người dùng phải bắt đầu hoạt động để tạo lượt.

`PracticeSession` đăng ký bus manual và transport hiện có. `ScoreRun` tạo danh sách mục tiêu riêng cho lượt, chỉ mục theo pitch, con trỏ hết hạn, tám đoạn thống kê và bộ đếm theo pitch. Việc tìm đầu đoạn dùng tìm kiếm nhị phân. Mỗi attack xét các onset khả dụng gần nó nhất trên cùng pitch. Nếu khoảng cách bằng nhau, onset trước thắng. Mỗi attack nhận tối đa một pitch. Thành phần hợp âm đã đúng giữ nguyên khi có attack sai. Sự kiện pedal, key-up, phím tự lặp và voice playback không sinh hit.

`actual` là thời điểm sự kiện manual trên đồng hồ AudioContext. Transport đổi thời gian onset của bài về cùng đồng hồ bằng mốc bắt đầu và tốc độ. Sai số có dấu bằng `(actual − expected) × 1000` ms. Tempo map đã xử lý thay đổi nhịp trước bước này. Cửa sổ tính theo thời gian thực ở mọi tốc độ. Cuối bài có thể giữ cửa sổ của onset cuối đến hết hạn. Biên B đóng hẳn lượt đang lặp.

| Preset | Perfect đến | Good đến | Fair đến |
|---|---:|---:|---:|
| Dễ | 80 ms | 150 ms | 240 ms |
| Chuẩn | 50 ms | 100 ms | 180 ms |
| Khó | 30 ms | 65 ms | 120 ms |

- Điểm bằng `100P + 75G + 40F`. Mỗi hit tăng combo. Miss và Wrong đặt combo về 0.
- Chính xác trực tiếp bằng `điểm / (P + G + F + Miss + Wrong)` phần trăm. Khi hoàn thành, mẫu số bằng tổng pitch mục tiêu cộng Wrong. Mẫu số 0 hiển thị dấu gạch. Early/Late đếm hướng trong tập hit. Hit đúng 0 ms thuộc giữa.
- Game hoàn thành nguyên bài có hạng S từ 95%, A từ 85%, B từ 75%, C từ 60% và D dưới 60%. Ngắt lượt, seek, thay bài hoặc đổi cấu hình kết thúc lượt với trạng thái aborted và giữ phần đã phân xử.
- Mỗi đoạn lưu số phán định, điểm, số hit và tổng sai số có dấu. Kết quả hiển thị phân bố, độ chính xác và sai số theo đoạn. Đoạn có điểm trung bình thấp nhất dưới 100% được đề xuất luyện lại. Với cùng tỷ lệ, ưu tiên đoạn có nhiều quan sát hơn. Pitch yếu được xếp theo tổng số Wrong và Miss.
- Wait nhận sự kiện trực tiếp từ barrier Phase 06. Chỉ đủ hợp âm hoặc bấm bỏ qua mới mở đệm. Số pitch đã nhận là số pitch riêng biệt theo nhóm, kể cả nhóm mới hoàn thành một phần. Thử lại xóa dấu xác nhận của nhóm để chơi lại. Thời gian phản hồi tính từ khi chạm barrier tới lúc hoàn thành, chia cho số nhóm hoàn thành. Wait hiển thị tỷ lệ nhóm cùng số sai, bỏ qua và thử lại.

## Vòng lặp và tốc độ

Scheduler giới hạn lookahead bởi giá trị nhỏ hơn giữa barrier và B. Phạm vi chấm là **[A, B)**, tối thiểu 250 ms. Nốt ngân từ trước A có thể được khôi phục theo quy tắc seek nhưng pitch đó chỉ được chấm khi onset thuộc đoạn. Thời điểm nhả phím và kết thúc hiệu lực của nốt kéo qua B bị cắt ở B. Transport hủy scope cũ và mở scope mới tại A. Source và sustain manual có ownership riêng. Mỗi lần lặp có UUID, bộ đếm và tốc độ riêng. Số lượt 0 là vô hạn.

Tốc độ thích nghi mặc định tắt. Hai lượt liên tiếp từ 95% tăng 5 điểm phần trăm. Lượt dưới 70% giảm 5 điểm phần trăm. Giới hạn mặc định 25–100%, có thể chọn trong miền transport 10–200%. Tốc độ ban đầu được giới hạn theo khoảng đã chọn. Chỉ thay đổi ở ranh giới giữa hai lượt có đánh timing. Wait và đoạn rỗng giữ tốc độ. Thanh tốc độ MIDI cho phép ghi đè, kết thúc lượt hiện tại dưới dạng bỏ dở. Bắt đầu Practice để chấm với tốc độ mới.

## Lịch sử cục bộ

File mặc định là `%LOCALAPPDATA%\AiPianoStudio\studio.sqlite3`. `PIANO_STUDIO_DATA` chọn thư mục khác. Trong giao dịch `BEGIN IMMEDIATE`, backend đọc user_version, tạo bảng preferences khi khởi tạo mới, thêm practice_sessions và hai chỉ mục theo ngày/bài rồi mới đặt user_version bằng 2. Lỗi DDL rollback cả giao dịch. Bốn cột lưu ID, thời gian UTC, SHA-256 của byte MIDI gốc và JSON kết quả có phiên bản `timing-1`. Preferences v1 được giữ nguyên.

| HTTP | Hành vi |
|---|---|
| POST /api/sessions | Tạo kết quả đã validate. Gửi lại cùng ID và nội dung trả lại ID. Nội dung khác với ID cũ trả 409. |
| GET /api/sessions | Mới nhất trước, limit 1–100, offset và bộ lọc fingerprint tùy chọn. |
| GET /api/sessions/{uuid} | Đọc chi tiết hoặc 404. |
| DELETE /api/sessions/{uuid} | Xóa lượt được chọn, trả 204 hoặc 404. |

Request tối đa 64 KiB. Schema kiểm kiểu, giới hạn số, cấu hình, quan hệ điểm với các bộ đếm và trạng thái. Backend trả 413/422 cho request không hợp lệ và 503 khi SQLite không truy cập được. Bảng lịch sử chỉ so thành tích đã hoàn thành khi fingerprint, phiên bản thuật toán, hoạt động, mode, tay, track, ngưỡng tay, đệm, tiếng mẫu, transpose, tốc độ, preset và đoạn đều khớp. Biểu đồ tiến bộ xuất hiện từ hai lượt đủ điều kiện. Ngày lọc theo múi giờ trình duyệt.

## Bản thu và replay

Recorder Phase 04 thu sự kiện manual, velocity, note-off và CC64. Replay mã hóa SMF bằng exporter, đọc lại bằng parser và dùng cùng sampler/transport ở tốc độ gốc của bản thu. SMF 480 PPQ ở 120 BPM làm tròn khoảng 1,04 ms mỗi tick. Tên bài, đối tượng MIDI gốc, vị trí, cấu hình luyện, transpose và speed được khôi phục khi nghe xong hoặc đóng sớm. Studio trở về trạng thái có thể tiếp tục tại vị trí cũ. Replay đứng ngoài vòng đời lượt. SQLite lưu kết quả tổng hợp, còn MIDI của lần thu gần nhất nằm trong RAM.

## Nghiệm thu và bằng chứng

Baseline 0.6.0 đạt 139/139 (106 frontend, 3 backend, 30 trình duyệt). Bản phát hành đạt **172/172** (130 Vitest, 7 unittest backend, 35 E2E), bao gồm các test cũ. Cả tám bước trong check.py đạt. Smoke launcher chạy riêng và không tính vào tổng.

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Baseline và bảo toàn | PASS | [Baseline](tests/phase07-baseline.log), [kiểm ZIP, sample, dependency và 59 tệp evidence cũ](tests/phase07-preservation.json) |
| Timing, matching, độ khó, combo, hạng, 10–200% và tempo | PASS | [Red khi thiếu module chấm](tests/phase07-scoring-red.log), [unit và regression cuối](tests/phase07-release.log) |
| Wait, phản hồi, retry, skip và đệm | PASS | [Kết quả Wait thật](tests/phase07-wait.json) |
| Loop, adaptive và giữ voice manual | PASS | [Hai lượt A–B](tests/phase07-workflow.json), [PCM đối chiếu](tests/phase07-pcm.json) |
| Replay, export, trả về bài gốc và lịch sử qua reload | PASS | [Game và các lượt luyện](tests/phase07-workflow.json) |
| Migration v1, rollback DDL, preferences, CRUD và lỗi SQLite | PASS | [Các test HistoryTests](tests/phase07-release.log) |
| UI VI/EN, mapping, fullscreen, dọn listener và rAF | PASS | [Hồi quy](tests/phase07-release.log), [5 lượt Game](tests/phase07-activity-cleanup.json), [15 lần chuyển mode](tests/phase07-cleanup.json) |
| Fixture 6.144 nốt và số AudioContext | PASS | [Game](tests/phase07-benchmark.json), [Guided đối chứng](tests/phase07-guided-control.json) |
| Gate trước/sau nâng version và launcher Windows | PASS | [Gate trước nâng](tests/phase07-verified.log), [smoke trước nâng](tests/phase07-verified-smoke.log), [gate 0.7.0](tests/phase07-release.log), [launcher 0.7.0](tests/phase07-launcher.json) |
| Độ trễ vật lý từ bàn phím tới loa của laptop ở bản 0.7.0 | UNKNOWN | Chưa đo bằng thiết bị ngoài. |

Trong lượt Game E2E, ba pitch mục tiêu cho ra 1 Perfect, 0 Good, 0 Fair, 2 Miss và 1 Wrong. Tổng 100 điểm, chính xác 25.0%, hạng D. Hai lượt đoạn yếu có ID riêng, lượt hai giảm từ 100% xuống 95%. Replay phát PCM qua sampler, trả lại bài gốc và giữ nguyên số bản ghi trong SQLite. Backend đã lưu Game khi chạy start.cmd ở cổng thử riêng 63114.

PCM qua OfflineAudioContext được so với lịch sample tham chiếu có một phím tay giữ xuyên biên. RMS sai khác toàn đoạn 4.62e-11. RMS hai lượt lần lượt 0.014597 và 0.022545, sau vòng cuối phím tay còn 0.002664. Test lịch tham chiếu cũng bắt nốt có onset đúng B nếu bị phát thừa.

Đo Edge headless, cửa sổ 1366 × 768. Game đạt 165.0 frame/s, trung vị 6.1 ms, p95 6.7 ms. Guided cùng build và fixture đạt 165.1 frame/s, p95 6.9 ms. Game vẽ tối đa 75 thanh trong khung nhìn và dùng 1 AudioContext. Đây là khoảng cách giữa các khung Canvas quan sát trong khoảng 2.41 giây, không phải số đo FPS hiển thị vật lý. Qua 5 lần bắt đầu/kết thúc Game, số listener quan sát được là 331 trước và 331 sau, rAF còn chờ bằng 0.

**Hồi quy đã sửa.** Nhãn tiếng Anh của thiết lập lượt ban đầu trùng với tìm kiếm nút Settings. Đã đổi thành Configure pass. Canvas có thể vẽ khung đầu trước khi keyboard căn lại cuộn ngang, lệch 424 px trong phép thử cũ. Đã dời lượt vẽ đầu sang rAF trước paint để lấy hình học sau layout. Bộ lọc bài trong lịch sử có nhãn truy cập riêng. Một lần kiểm thử gặp Sample HTTP 404 trong lúc build khác đang thay dist. Hai gate nghiệm thu ở trên chạy trên dist ổn định, giữ nguyên ngưỡng PCM và tọa độ của test cũ. [Hồi quy giao diện](tests/phase07-regression-red.log) · [Log trung gian](tests/phase07-acceptance.log) · [Bản thử bộ lọc](tests/phase07-candidate.log)

Ảnh chụp từ dist thật trên Edge tại độ rộng 1366 px.

| Game | Kết quả |
|---|---|
| ![Game](tests/phase07-game.png) | ![Kết quả](tests/phase07-result.png) |
| ![Thiết lập đoạn luyện](tests/phase07-loop.png) | ![Lịch sử](tests/phase07-history.png) |

## Các tệp thay đổi

- Bổ sung `frontend/src/practice/{scoring,session,types}.ts` và `{PracticeControls,ResultPanel,History}.tsx`.
- Tích hợp trong `frontend/src/{App.tsx,Keyboard.tsx,studio.css}`, `learning/{engine,lesson}.ts`, `midi/{transport,types}.ts` và `midi/MidiControls.tsx`. Điều chỉnh lượt vẽ đầu trong `visual/FallingNotes.tsx`.
- Thêm `backend/studio/history.py`, cập nhật `db.py` và `app.py`. Đồng bộ `package.json`, `package-lock.json`, footer, phiên bản FastAPI và build lại `dist`.
- Thêm `tests/frontend/{scoring,practice-session}.test.ts`, `tests/test_history.py`, `tests/practice_audio_harness.ts`. Nối harness trong `tests/midi_audio_harness.ts`. Mở rộng `scripts/browser_test.py` và `scripts/smoke_launcher.py`.
- Cập nhật README, ARCHITECTURE, ROADMAP, PROGRESS, CHANGELOG, TEST_REPORT và báo cáo này. Evidence mới nằm ở `tests/phase07-*`.

## Sao lưu, phục hồi và giới hạn

Workspace không có Git. Bản sao trước Phase 07 có 227 mục, dung lượng 8.753.845 byte, đã xác minh CRC và SHA-256 `715b7b952195c49a32e77dc69d10bdf3b758b353bc1319d464adc83937e8b9a6`. [Tải bản sao 0.6.0](../AI-Piano-Studio-before-phase07-20261129-194217.zip)

Bản sao chứa mã nguồn, dist, sample và wheel ngoại tuyến. Database cá nhân nằm ngoài bản sao. Trước khi lần đầu khởi động bản 0.7.0 trên dữ liệu cá nhân, nếu cần có thể quay lại cả dữ liệu v1, đóng phiên studio rồi sao lưu nguyên thư mục dữ liệu. Để quay lại mã 0.6.0, giải nén ZIP vào thư mục khác, đặt `PIANO_STUDIO_DATA` trỏ tới bản sao dữ liệu v1 hoặc thư mục mới và khởi chạy launcher từ thư mục vừa giải nén. Giữ nguyên thư mục schema v2 để có thể quay lại 0.7.0. Tất cả lần kiểm thử và chạy launcher trong Phase 07 sử dụng database tạm.

Timing đo trên đồng hồ phần mềm. Độ trễ từ phím vật lý tới loa và cảm giác chơi trên màn hình laptop chưa được đo trong Phase 07. Bản ghi và lượt lưu thất bại đang chờ thử lại chỉ còn khi tab mở. Lịch sử dùng cho một người trên localhost. Bảng thống kê tám đoạn diễn tả dữ liệu của lượt đó, không suy rộng trình độ từ một vài nốt.

**Điểm dừng là Phase 07.** Phase 08 nằm trong roadmap.
