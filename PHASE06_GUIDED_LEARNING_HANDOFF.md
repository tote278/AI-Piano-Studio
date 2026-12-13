# AI Piano Studio · Phase 06 · Guided Learning Engine

**Bản 0.6.0 · 29/11/2026 · Windows · C:/work/AI-Piano-Studio**

## 1. Kết luận phát hành

Trong Wait, MIDI dừng ở tick của nhóm đích. Người chơi có thể đánh sai, thả phím, đổi quãng và đánh bổ sung từng thành phần hợp âm. Chỉ đủ toàn bộ pitch hoặc bấm Bỏ qua mới mở điểm chặn. Đã nghiệm thu tự động 139/139 test trên build phát hành và chạy chính launcher Windows. [Log release](tests/phase06-release.log) · [Smoke launcher](tests/phase06-launcher.json)

## 2. Kiến trúc

Parser và tempo map cung cấp note instance cùng tick, giây theo bài, channel, track, keyEnd và effective end. `buildLesson` duyệt theo thứ tự onset, chọn tay/track, bỏ kênh 10 và nốt ngoài 21–108 sau transpose. Phân tay dùng hàm chung với ScoreView và cao độ gốc. Tên track có chỉ dẫn tay được ưu tiên. Mỗi nhóm giữ ID songId + tick, các instance gốc, tay, tập pitch duy nhất và trạng thái pending/completed/skipped trong lượt hiện tại.

LearningEngine độc lập React, giữ con trỏ nhóm và nhận bus manual. MidiTransport gọi policy đồng bộ để xét điểm chặn và instance được phát. Cả timeline, bàn phím và Canvas dùng cùng transport và audio clock của Phase 05. Subscription React chỉ đưa thay đổi nhóm tới panel và bàn phím. Nốt được chọn có store riêng.

## 3. Sơ đồ

```mermaid
flowchart LR
    SMF[MIDI đã import] --> Notes[Parser và tempo map]
    Notes --> Lesson[Nhóm theo tick và instance ID]
    Lesson --> Learn[LearningEngine]
    Notes --> Roll[ScoreView và Falling Notes]
    Clock[AudioContext.currentTime] --> Transport[MidiTransport]
    Learn -->|barrier và bộ lọc âm| Transport
    Transport -->|scope playback| Sampler[PianoEngine]
    Transport --> Roll
    Transport --> Timeline[Timeline và BPM]
    Input[Key / pointer] -->|manual| Sampler
    Sampler -->|onManual| Learn
    Sampler -->|onManual| Recorder[MidiRecorder]
    Learn --> Hints[Panel và ký hiệu trên phím]
    Sampler --> Lights[KeyLights]
    Lights --> Piano[Bàn phím 2D và Instrument]
```

## 4. Năm chế độ

| Chế độ | Bài chạy thế nào | Người dùng nghe và thấy gì |
|---|---|---|
| Tự do / Free | Transport nhạc nền nghỉ | Chơi đàn, pedal, thu và xuất manual, không có mục tiêu |
| Tự phát / Auto | Phát toàn bộ melodic MIDI, cho phép đánh cùng | Giữ hành vi Phase 05. Đây là mặc định để tương thích luồng mở bài cũ |
| Hướng dẫn / Guided | Tiếp tục theo tốc độ đã chọn khi bỏ lỡ | Hiện nhóm cần chơi, nốt kế, mapping và phản hồi. Mặc định chỉ phần đệm tự phát |
| Chờ đánh / Wait | Khóa tại từng onset mục tiêu | Nhạc đệm cũng chờ. Nhóm đích luôn dành cho thao tác tay |
| Luyện nốt rơi / Falling | Bài chạy liên tục với Canvas nốt rơi | Gợi ý và phản hồi cơ bản như Guided, tập trung vào đường đánh |

Tiếng mẫu ở Guided/Falling và tiếng đệm có công tắc riêng. Nếu luyện cả bài thì mọi nốt đều là mục tiêu, do đó mặc định có thể chỉ nghe tiếng do tay mình đánh. Người dùng có thể chọn một tay/track để phần còn lại làm đệm. Bộ lọc hiển thị Phase 05 vẫn độc lập với việc chọn phần luyện.

## 5. Barrier và scheduler

Transport gọi `barrier()` lấy giây của onset nhóm chưa hoàn thành. Mọi lần bơm hàng đợi phải thỏa cả horizon 100 ms và `note.start < barrier`. Onset đúng biên thuộc session sau khi mở chặn. `position()` kẹp vào barrier cả giữa hai lần pump. Khi tới điểm chặn, scheduler đóng scope và dừng interval, publish trạng thái waiting cùng cursor chính xác. Một note-on tới đúng hạn giữa hai pump cũng có thể hoàn tất chuyển sang waiting trước khi matching.

Nốt đệm bắt đầu trước biên được lập lịch với keyEnd/end tối đa bằng barrier. Khi dừng, engine dùng fade của scope như khi pause. Đuôi âm ngắn là hợp lệ. Resume lấy mốc AudioContext mới, mở scope mới, phục hồi những instance đệm còn hiệu lực và lên lịch lại onset đúng biên một lần. Thời gian chờ ngoài bài không cộng vào cursor. Revision token hủy kết quả preload đã cũ. Danh sách cao độ preload và chỉ mục prefix-max end tái sử dụng theo bài giúp resume bỏ qua phần đầu đã im tiếng.

Pause/resume và thay speed giữ các pitch đã nhận ở nhóm đang chờ. Đổi mix giữ tiến độ nhóm. Seek, đổi transpose hoặc bộ chọn mục tiêu đánh giá lại từ vị trí mới. Seek giữa một nốt dài luyện onset kế tiếp và cho phép tái kích nốt đệm còn hiệu lực. Stop đưa về 0. Đổi bài xóa lựa chọn track cụ thể của file trước. Rời tab hoặc suspend đưa buổi luyện đang chạy/chờ về pause.

## 6. Matching và hợp âm

Gom chính xác tick, giữ nguyên từng instance. Hai track cùng yêu cầu C4 tại cùng tick chỉ cần một attack C4. `◇` chỉ nốt còn thiếu, `✓` chỉ nốt đã đánh. Trong Wait, các nốt được tích lũy theo thứ tự bất kỳ và có thể thả giữa hai lần nhấn. Nốt sai có dấu × và không xóa phần đúng. Lặp pitch ở nhóm sau cần attack mới. Thử lại xóa phần xác nhận của nhóm hiện tại. Skip lưu skipped trước khi tiếp tục.

Guided/Falling dùng cửa sổ 180 ms mỗi phía theo đồng hồ audio. Hệ số speed ánh xạ cửa sổ sang giây trong bài. Khi hai cửa sổ giao nhau, onset gần hơn được ưu tiên. Nốt bỏ lỡ trôi qua cùng transport. Chỉ dẫn đúng/sai phục vụ việc học tại chỗ. Kết quả nhóm nằm trong bộ nhớ của lượt luyện.

## 7. Mapping và Auto Octave

Panel đọc 13 binding thực tế trong prefs. Ở quãng 4 mặc định, C4/E4/G4 lần lượt là A/D/G. Gợi ý ngoài vùng ghi rõ dùng chuột hoặc quãng cần chuyển. Auto Octave chỉ đổi khi không còn pitch thiếu nào trong vùng laptop hiện tại, tất cả nguồn manual đã nhả và pedal đã lên. Panel thông báo quãng mới. Việc chuyển tự động chỉ cập nhật octave và nhãn gõ. Auto Follow tiếp tục điều khiển viewport riêng. Đã hoàn thành hợp âm A0–C4–C8 bằng mapping Z, đổi octave và click phím thật trong browser.

## 8. Ownership, recorder, panic

Bus nhận note-on từ nguồn vật lý `key:Key…` và `pointer:…`. Phím đã giữ trước khi đến điểm chờ không phát sinh attack mới. PianoInput loại key repeat và các DOM event tổng hợp. Pedal, note-off, selection, release tail và gate playback không xác nhận pitch. Bộ lọc âm dựa trên note ID nên đệm trùng cao độ với track mục tiêu vẫn có ownership riêng.

Recorder nghe riêng bus manual, giữ cả nốt người dùng đánh sai. Bấm Skip và matching không gọi noteOn vào recorder. Browser test ghi qua Guided và Wait, xuất rồi mở lại file có đúng hai lần nhấn manual. Stop/mode switch chỉ hủy scope playback. Global panic đưa buổi luyện về trạng thái phù hợp. Manual panic khi chuyển quãng thủ công không làm mất các thành phần hợp âm đã xác nhận.

## 9. File tạo và sửa

| Phần | File |
|---|---|
| Mới, production | `frontend/src/learning/lesson.ts`, `engine.ts`, `LearningControls.tsx`, `frontend/src/selection.ts` |
| Điều phối, input và trình bày | `frontend/src/App.tsx`, `Keyboard.tsx`, `Instrument.tsx`, `studio.css`, `audio/PianoEngine.ts`, `visual/score.ts`, `midi/transport.ts`, `midi/MidiControls.tsx`, `midi/strings.ts` |
| Mới, test | `tests/frontend/learning.test.ts`, `tests/frontend/barrier.test.ts`, `tests/learning_audio_harness.ts` |
| Harness và browser | `tests/midi_audio_harness.ts`, `scripts/browser_test.py`, `scripts/smoke_launcher.py`, kết quả `tests/phase06-*` |
| Version, build | `backend/studio/app.py`, `package.json`, `package-lock.json`, `dist/` |
| Tài liệu | README, ARCHITECTURE, PROGRESS, ROADMAP, CHANGELOG, TEST_REPORT và bản bàn giao này |

## 10. Acceptance

| Điều kiện | Kết quả | Bằng chứng |
|---|---|---|
| Năm chế độ, playback cũ, ghi/xuất/import, VI/EN, fullscreen, localhost | PASS | Suite cũ và E2E chuyển cả năm mode, recording qua hai mode, local requests |
| Exact tick, pitch trùng, phân tay và track, transpose, chord rộng | PASS | Model có track/channel và instance gốc, unit chọn track kể cả trùng pitch, E2E A0/C8 |
| Chỉ attack mới, tích lũy hợp âm, sai vẫn chờ, skip/retry | PASS | E2E C4 tới hợp âm, snapshot partial, repeat và pedal trong unit |
| Barrier đầu bài/trong horizon, sát nhau, speed 10–200%, tempo, chờ lâu | PASS | Unit transport + engine, PCM đối chiếu lịch độc lập |
| Pause/resume, seek, mode/track/song change, stop, panic, suspend | PASS | Test boundary, hủy preload, suspend/resume native và rời focus |
| Đệm và manual cô lập, đuôi âm hợp lệ | PASS | AnalyserNode ở dist và OfflineAudioContext với sampler thật |
| Hiệu năng và dọn listener/rAF | PASS | Benchmark 6.144 nốt, CDP qua 15 lần đổi mode, unit subscription connect/dispose |
| Âm học loa, độ trễ từ tay tới loa/màn hình, rollover từng bàn phím vật lý | UNKNOWN | Chưa thực hiện phép đo phần cứng cho 0.6.0 |

## 11–12. Baseline và release gate

| Mốc | Frontend | Backend | Browser | Tổng |
|---|---:|---:|---:|---:|
| Baseline 0.5.0 | 86 | 3 | 23 | 112 |
| Acceptance trước nâng version | 106 | 3 | 30 | 139 |
| Phát hành 0.6.0 | 106 | 3 | 30 | 139 |

Trong 20 unit test mới có 19 ca của LearningEngine/mô hình tích hợp và một regression kiểm trực tiếp lịch native trước barrier. Bảy browser test mới bao gồm benchmark Guided và render PCM offline. Build, ESLint, Ruff, TypeScript và mypy đều đạt. Launcher Windows chạy ngoài tổng trên qua `scripts/smoke_launcher.py`, DB tạm và cổng loopback do hệ điều hành cấp. [Baseline](tests/phase06-baseline.log) · [Trước nâng version](tests/phase06-before-version.log) · [Release](tests/phase06-release.log)

## 13. PCM và đồng bộ

Trong browser, nhóm đầu đứng yên ở C4 với Canvas không đổi và RMS bằng 0. Skip cho đệm bass phát, tới barrier thứ hai ở chính 0,5 s rồi im lặng sau khi đuôi âm hết. Lúc đó thao tác đánh phím tạo PCM. Sau khi đủ nhóm, đệm tiếp tục phát và Stop vẫn để E4 manual ngân. [PCM tại giao diện](tests/phase06-pcm.json)

Harness offline dùng parser, LearningEngine, MidiTransport, PianoEngine và MP3 production. Các checkpoint OfflineAudioContext cho phép đặt input vào giờ native biết trước. Adapter báo scheduler đang chạy khi test chủ động khóa clock offline để lên lịch. File reference lập lịch bass trực tiếp theo mốc đã biết và dùng cùng sampler/manual attack. So sánh toàn bộ waveform 4 giây. Các cửa sổ tách lúc chờ, tiếng tay, đuôi release và lần đệm vào lại. [PCM và sai số waveform](tests/phase06-offline-pcm.json)

| RMS ở các cửa sổ | Kết quả release |
|---|---:|
| Live tại barrier đầu và tại barrier sau khi hết tail | 0 / 0 |
| Live đệm sau Skip | 0,005505 |
| Live manual lúc chờ / manual sau Stop | 0,017189 / 0,017225 |
| Offline manual / đoạn tail hợp lệ / đệm sau mở chặn | 0,014501 / 0,013870 / 0,020968 |
| RMS sai khác giữa toàn waveform và reference | 0 |
| Offline sau khi kết thúc release của scope đã dừng | 0 |

Smoke 0.6.0 qua cổng tạm 4338 ghi nhận health OK, hợp âm tự phát đúng ba phím và Wait tiếp tục khi đánh đủ A/D/G. RMS ở đoạn tự phát là 0,040548. Không có lỗi JavaScript trong smoke.

## 14. Benchmark và vòng đời

Fixture 6.144 nốt trong Guided, luyện tay phải, đệm tay trái, viewport 1366 × 768 và lookahead hình ảnh 3 giây. Edge headless 158.0.4370.45 vẽ 399 lượt trong 2,4053 s, tương đương 165,47 lượt/s. Khoảng cách giữa lượt vẽ trung vị 6,0 ms, p95 7,0 ms. Mỗi frame vẽ 72–75 thanh, chỉ một AudioContext. Parser production xử lý riêng cùng dữ liệu trong 5,0 ms. JS heap từ 5.379.936 lên 16.683.115 byte gồm probe và dữ liệu đo.

Trong lần đo vòng đời riêng, CDP đếm 324 native JS event listener cả trước và sau 15 lần đổi chế độ, khi trở về cùng trạng thái UI. Sau khi ổn định còn 0 callback rAF mới đang chờ, 1 AudioContext. Unit test truy vết đúng một subscription manual và một subscription transport của LearningEngine trong lúc kết nối, cả hai về 0 sau dispose.

[Benchmark](tests/phase06-benchmark.json) · [Listener, rAF và AudioContext](tests/phase06-cleanup.json)

## 15. Lỗi phát hiện và hồi quy

Test đỏ trước khi tích hợp policy ghi nhận 1 buffer source cho onset 50 ms đã nằm trong horizon, kỳ vọng 0. Sau sửa scheduler, cùng fixture không queue source và cursor dừng ở 0,05 s. Test thời điểm chỉ cách nhau 1 tick kiểm tra mở chặn đúng một lần. [Red](tests/phase06-barrier-red.log) · [Green](tests/phase06-green.log)

Các lần chạy qua UI đã phát hiện việc cấu hình phần luyện làm trạng thái ready chuyển thành paused, khiến nút phát ban đầu đổi nhãn thành Tiếp tục. Đã giữ nguyên ready/ended khi cấu hình ở trạng thái nghỉ, bổ sung tên truy cập rõ ràng cho các select. Khi thử Auto Octave, một thao tác gõ trong lúc preload xảy ra trước barrier. Bài test hiện đợi trạng thái waiting trước khi nhấn, có unit riêng kiểm tra trường hợp đã giữ từ trước.

## 16. Thử trên laptop

Mở PowerShell trong thư mục dự án và chạy `.\start.cmd`. Mở http://127.0.0.1:8765, chọn **Mở MIDI → Tùy chọn luyện → Tay luyện → Chờ đánh → Phát nhạc**. Khi gặp hợp âm, thử nhấn sai rồi nhấn từng nốt đúng. Sau đó thử Tạm dừng/Tiếp tục, đổi quãng và chơi một hợp âm bằng chuột. Chọn Hướng dẫn để luyện liên tục ở 25–50%.

[Wait chờ hợp âm](tests/phase06-wait-chord.png) · [Wait đã nhận từng nốt](tests/phase06-wait-partial.png) · [Guided đang phát](tests/phase06-guided-playing.png)

## 17. Backup và rollback

Không có Git. Bản sao trước Phase 06 chứa 200 mục, 8.489.337 byte, đã kiểm CRC và SHA-256 `1f493841817f9105007192c7982a26eb8b872d900b47ac0312281b726775c590`. [Backup 0.5.0](../AI-Piano-Studio-before-phase06-20261129-164132.zip)

Để chạy lại 0.5.0, giải nén ở thư mục mới rồi mở start.cmd ở đó sau khi dừng phiên mình đã mở hoặc chọn cổng riêng bằng UVICORN_PORT. Backup có source, dist, sample và wheel offline, không chứa .venv, node_modules hay SQLite cá nhân. Đã so byte sample và so các mục dependency trong lockfile với bản trước.

## 18–19. Giới hạn và điểm dừng

Khoảng chờ dựa trên tick gốc, hợp âm rải thành các tick khác nhau sẽ thành nhiều nhóm. File thiếu thông tin tay dùng ngưỡng cao độ ước lượng. Resume có thể tái đánh sample đệm đang ngân, như cách seek ở Phase 04. Cửa sổ nhận trong Guided/Falling là quy tắc hướng dẫn cơ bản. Phiên luyện và lựa chọn từng nhóm nằm trong RAM. Nhịp vẽ đo ở Edge headless không xác định FPS hiển thị vật lý.

**Dừng tại Phase 06 để Technical Lead review.** Phase 07 vẫn ở roadmap.
