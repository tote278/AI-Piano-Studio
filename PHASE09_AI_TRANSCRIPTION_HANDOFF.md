# AI Piano Studio · Phase 09 · Audio-to-MIDI

**30/11/2026 · Windows x64 · workspace 0.8.0 · cổng phát hành 0.9.0 FAIL**

Audio-to-MIDI chạy cục bộ từ nhập tệp đến luyện đàn. Điểm chặn phát hành là độ chính xác. Với preset mặc định, Basic Pitch nhận đủ 30 nốt của đoạn piano kiểm định nhưng sinh thêm 11 nốt. Onset F1 **0,8451**, dưới mốc **0,90** đã đặt trước. Ở cả 30 nốt khớp, thời điểm kết thúc dự đoán muộn hơn lúc nhả phím. Bản hiện tại dành cho Technical Lead review. [Tiêu chí](tests/phase09-protocol.md) · [Đối chiếu từng nốt](tests/phase09-matches.json)

## Dùng thử trên laptop

1. Chạy `start.cmd`. Nếu cổng 8765 đang có phiên cũ, trong PowerShell của dự án đặt `$env:UVICORN_PORT='8766'`, chạy `.\start.cmd` rồi mở địa chỉ launcher in ra. Để dùng dữ liệu thử riêng, đặt `PIANO_STUDIO_DATA` vào một thư mục mới trước khi chạy.
2. Mở **Audio → MIDI**. Trên máy này đã thiết lập model. Trên máy Windows x64 mới dùng Python 3.12, chọn **Thiết lập AI** hoặc chạy `.venv\Scripts\python.exe scripts\setup_ai.py`. Đã kiểm cài sạch qua nút/API thiết lập trong thư mục tạm và xác minh hash model. [Biên bản thiết lập](tests/phase09-clean-setup.json). Lần cài đầu tải tối đa khoảng 78,3 MiB wheel và weights, tùy cache pip. Môi trường AI trên máy đo chiếm 347,2 MiB, model thêm 230.444 byte. Launcher thông thường chỉ xử lý dependency backend.
3. Thả WAV PCM hoặc MP3 vào vùng chọn, hoặc chọn audio từ thư viện. Dùng **Cân bằng** để tái lập kết quả baseline. Nhấn **Phân tích âm thanh**. Có thể rời trang để tiếp tục chơi đàn.
4. **A** nghe bản gốc, **B** nghe piano phát MIDI nhận diện. Dùng **Tải MIDI**, **Lưu vào thư viện** hoặc chọn chế độ rồi **Mở trong Studio**. **Học ngay** mở Chờ đánh. Trong Nốt rơi, bật **Tùy chọn luyện → Tiếng mẫu phần luyện** để nghe phần đang tập. Lịch sử nhận diện cho phép so các bộ ngưỡng, mở lại và xóa từng kết quả.

![Màn hình nhận diện với kết quả 41 nốt thực trên đoạn thử](tests/phase09-studio.png)

## Laptop và lựa chọn mô hình

Intel Core i5-12500H, 12 nhân / 16 luồng. Windows 11 Home 10.0.26200, RAM khả dụng cho hệ điều hành 31,69 GiB, còn trống 15,72 GiB tại lần chụp. Ổ C còn 84,5 GiB, ổ D còn 444,3 GiB. Máy có Intel Iris Xe và NVIDIA RTX 3060 Laptop. Tất cả phép nhận diện trong báo cáo dùng **CPUExecutionProvider**, Python 3.12.4 x64 và ONNX Runtime 1.20.1. [Đo phần cứng](tests/phase09-hardware.json)

Chọn **Spotify Basic Pitch ICASSP 2022** vì có weights đa âm chính thức, tham chiếu kiểm thử và runtime CPU tương thích Windows. Commit `fa5997af0a8210982619003269994a1be25eddf3`. SHA-256 của ONNX là `2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec`. Code và model dùng Apache-2.0. Gói Python đầy đủ có thêm thành phần tạo MIDI và sonification. Pipeline trực tiếp chỉ cần runtime, giải mã, resample và hậu xử lý. Demucs là phương án tách nguồn, chưa thử hoặc đưa vào bản này. [Spotify Basic Pitch](https://github.com/spotify/basic-pitch/tree/fa5997af0a8210982619003269994a1be25eddf3) · [Mô tả của Spotify](https://engineering.atspotify.com/2022/6/meet-basic-pitch) · [Manifest](models/basic-pitch/manifest.json) · [License](models/basic-pitch/LICENSE)

Môi trường `.ai-env` riêng dùng NumPy 1.26.4, SciPy 1.13.1, SoundFile 0.13.1, soxr 0.5.0.post1 và ONNX Runtime 1.20.1. Model ở `.ai-runtime/nmp.onnx`. Bộ cài kiểm hash wheel, kích thước và hash weights, nạp thử session CPU trước khi ghi dấu đã cài. SoundFile/libsndfile giải mã MP3 và PCM. Encoder SMF nhỏ ghi trực tiếp timing của output. FFmpeg, Pretty MIDI, CUDA, PyTorch và TensorFlow không phải dependency chạy. [Wheel lock](vendor/requirements-ai-windows.lock) · [ONNX Runtime](https://onnxruntime.ai/) · [SoundFile](https://python-soundfile.readthedocs.io/) · [FFmpeg](https://ffmpeg.org/) · [Pretty MIDI](https://github.com/craffel/pretty-midi) · [Attribution](THIRD_PARTY_NOTICES.txt)

## Pipeline, tiến trình và lưu trữ

- Worker đọc asset theo ID SHA-256, kiểm hash file nguồn và weights. Giới hạn upload thư viện 64 MiB, decode 300 giây, 8–192 kHz, 1–8 kênh và 50 triệu mẫu tính cả kênh. Kiểm NaN/Inf, clipping, triệt tiêu khi lấy trung bình stereo. Resample soxr HQ về 22.050 Hz, giữ im lặng đầu bài.
- Input float32 mono `[1,43844,1]`, stride 36.164 mẫu, overlap 7.680, pad đầu 3.840. Mỗi cửa sổ trả 172 frame, note/onset có 88 bin, contour có 264. Bỏ 15 frame mỗi phía trước khi nối, cắt về độ dài gốc và dùng hiệu chỉnh thời gian upstream. Worker sản xuất đọc note/onset. Test tham chiếu đọc cả ba tensor.
- Bộ trích xuất polyphonic của Spotify cho pitch, onset, offset và amplitude. Velocity MIDI là amplitude được ánh xạ vào 1–127. Model không cung cấp xác suất đúng từng nốt. MIDI format 0, 480 PPQ, tempo mã hóa cố định 120 BPM, độ phân giải khoảng 1,04 ms. Dữ liệu giữ timing tự do, dải 21–108, không suy diễn pedal, bend hoặc tempo thật của tác phẩm. Kết quả rỗng được lưu với cảnh báo và số nốt bằng 0.
- Một hàng đợi nền và khóa hệ điều hành giới hạn một tiến trình inference cho mỗi thư mục dữ liệu. FastAPI khởi động CPython với venv AI và argument riêng, dùng ưu tiên Windows thấp hơn bình thường. Worker có 2 thread tính toán ORT, 1 inter-op, giới hạn private memory 1,5 GiB, timeout 900 s. Worker giám sát tiến trình cha và cấm socket Python khi suy luận. ORT tắt telemetry.
- Tiến độ lấy từ số cửa sổ đã xử lý. Các bước nạp, giải mã, hậu xử lý, tạo và kiểm MIDI chỉ báo trạng thái. Hủy job đang chạy chấm dứt đúng process handle, chờ tiến trình thoát, dọn file sinh dở. Retry tạo UUID mới. Khóa owner cho phép phiên khởi động lại nhận diện job gián đoạn và bảo toàn job của phiên còn sống.
- SQLite v4 thêm `ai_jobs` và index cache trong một transaction. Job giữ hash audio, ID/hash model, version của runtime/pipeline/hậu xử lý, cấu hình, thời gian, hash báo cáo, hash MIDI, số nốt và cảnh báo. Thư mục dữ liệu chứa `transcriptions/<uuid>`. Cache hit yêu cầu đúng fingerprint, hash báo cáo, hash output và số nốt qua parser production.
- Lưu vào thư viện tạo asset MIDI riêng, ghi provenance vào `song_sources`. Xóa kết quả AI chỉ tác động job và tệp kết quả. Xóa audio gốc giữ lại MIDI và kết quả đã tạo. Lịch sử Game/Practice dùng SHA-256 của MIDI thực sự phát. [Migration](backend/studio/db.py) · [Quản lý job và API](backend/studio/transcription.py) · [Kết quả kiểm hủy](tests/phase09-cancel.json) · [Dừng đột ngột server và khôi phục bằng tiến trình mới](tests/phase09-restart.json)

API dưới `/api/ai` dùng cùng kiểm tra Host, Origin, Fetch Metadata và header mutation như thư viện. GET `status`, `models`, `jobs`, `jobs/{id}`, `jobs/{id}/result`, `jobs/{id}/midi`. POST `setup`, `jobs`, `jobs/{id}/retry`, `jobs/{id}/save`. DELETE `jobs/{id}` yêu cầu hủy, DELETE `jobs/{id}/result` xóa bản đã kết thúc. Body tạo job gồm `source` là hash của asset trong thư viện, `model`, `settings`, `force` tùy chọn. Giới hạn JSON 8 KiB. Tối đa 12 job chưa kết thúc, danh sách hiển thị 100 job mới nhất.

## Đo chất lượng

Matching hai phía tối đa số cặp, cùng MIDI pitch và lệch onset tối đa 50 ms. Phép chấm onset+offset yêu cầu thêm lệch offset tối đa 50 ms hoặc 20% trường độ gốc, lấy giá trị lớn hơn. Ground truth dùng thời điểm nhả phím. Onset MAE và duration MAE dưới đây tính trên các cặp đã khớp onset. [Mã đo](ai/evaluate.py) · [Toàn bộ bảng số và phân bố pitch](tests/phase09-quality.json)

| Bộ đo | Nốt thật / dự đoán | TP / FP / FN | Precision | Recall | F1 onset | F1 onset+offset |
|---|---:|---:|---:|---:|---:|---:|
| Piano Salamander sạch, WAV | 30 / 41 | 30 / 11 / 0 | 0,732 | 1,000 | **0,845** | 0,000 |
| MP3 từ cùng WAV | 30 / 39 | 30 / 9 / 0 | 0,769 | 1,000 | 0,870 | 0,000 |
| Piano có nhiễu cố định | 30 / 36 | 30 / 6 / 0 | 0,833 | 1,000 | 0,909 | 0,182 |
| Piano cộng âm tổng hợp có cao độ | 30 / 58 | 30 / 28 / 0 | 0,517 | 1,000 | 0,682 | 0,068 |
| Piano cơ MAESTRO, 15 s đầu | 42 / 61 | 37 / 24 / 5 | 0,607 | 0,881 | 0,718 | 0,019 |

**Fixture cuối** gồm nốt đơn, giai điệu, hợp âm trưởng/thứ, nốt chồng, nốt lặp nhanh và nốt dài qua biên chunk, pitch 36–84. MIDI được parser Phase 04 đọc rồi PianoEngine phát bằng sample Yamaha C5 của Alexander Holm trong OfflineAudioContext. Dữ liệu PCM stereo 44,1 kHz. Onset MAE **11,56 ms**, duration MAE **318,07 ms**. Ví dụ, ở giây 0,36 nốt MIDI 36 tạo thêm nốt 48, ở giây 4,05 nốt 65 tạo thêm nốt 77. Đuôi âm sau nhả phím và bồi âm là các giải thích khả dĩ. Không hiệu chỉnh kết quả sau khi xem điểm. [WAV nguồn](tests/phase09-final.wav) · [Ground truth MIDI](tests/phase09-final.mid) · [MIDI của AI](tests/phase09-inferred.mid) · [MP3](tests/phase09-final.mp3) · [Lịch nốt và RMS nguồn](tests/phase09-final.json)

**Tập thử preset** riêng có 8 nốt. Cân bằng 0,50/0,30/127,7 ms sinh 12 nốt, F1 0,800. Giảm nốt nhiễu 0,65/0,45/160 ms sinh 8 nốt, F1 1,000. Nhạy hơn 0,35/0,20/85 ms sinh 21 nốt, F1 0,552. Ba preset dùng cùng model. Âm lặng và stereo ngược pha đều ra 0 nốt, trường hợp ngược pha có cảnh báo. [Fixture preset](tests/phase09-tuning.json) · [Định nghĩa hai tập](tests/ai_fixture.py)

**Piano cơ** dùng 15 giây đầu của mục đầu tiên thuộc test split MAESTRO v3.0.0, Scriabin, tên tác phẩm theo metadata “Entragete, Op.63”. Đọc 3.096.044 byte từ ZIP qua HTTP Range, cộng CSV metadata riêng. File nguồn chỉ ở thư mục tạm. MIDI bàn phím và piano Disklavier thu thật giúp kiểm tra giới hạn trên diễn tấu độc lập. MAE onset 8,07 ms, MAE trường độ 990,90 ms trên 37 cặp. Giấy phép CC BY-NC-SA 4.0. Chỉ số của một đoạn chưa đại diện cho cả bộ sưu tập. Phép đo hỗn hợp trong bảng là piano cộng nguồn âm tổng hợp, khả năng tách piano trong bản phối thương mại chưa được đo. [MAESTRO và giấy phép](https://magenta.tensorflow.org/datasets/maestro) · [Bản ghi và phép đo](tests/phase09-acoustic.json) · [Mã tái lập](ai/acoustic_check.py)

**Tham chiếu upstream** dùng WAV vocadito cùng tensor và danh sách nốt chuẩn từ checkout đã ghim. Kiểm SHA-256 trước khi đọc từng fixture. Trên 787 frame, sai số tuyệt đối lớn nhất của note, onset, contour lần lượt 0,00000906, 0,00003392, 0,00002144, trong ngưỡng upstream 0,0001. Cả 28 nốt khớp onset, offset và pitch, sai số amplitude tối đa 0,00000632. [Kết quả](tests/phase09-reference.json) · [Bộ test Spotify](https://github.com/spotify/basic-pitch/blob/fa5997af0a8210982619003269994a1be25eddf3/tests/test_inference.py)

## Benchmark CPU

Mỗi hàng dùng tiến trình mới và nạp model mới. Tổng đo từ trước spawn tới khi tiến trình thoát. RTF bằng tổng chia thời lượng audio. Peak RAM là peak working set do Windows ghi cho worker. CPython chạy trực tiếp với venv AI, không sinh tiến trình con, nên cũng là peak của cây inference. CPU ghi bằng số giây CPU của process. Kết quả thay đổi theo tải hệ thống. [Số liệu gốc](tests/phase09-quality.json)

| Audio (s) | Nạp model (s) | Decode (s) | Inference (s) | Hậu xử lý (s) | Tổng (s) | RTF | CPU (s) | Peak MiB | MIDI byte |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0,19 | 0,00 | 0,14 | 0,26 | 0,69 | 0,069 | 0,66 | 116,2 | 339 |
| 30 | 0,19 | 0,03 | 0,38 | 0,28 | 0,97 | 0,032 | 1,08 | 127,0 | 864 |
| 60 | 0,19 | 0,03 | 0,72 | 0,31 | 1,34 | 0,022 | 1,67 | 143,7 | 1.633 |
| 180 | 0,19 | 0,09 | 2,16 | 0,69 | 3,23 | 0,018 | 4,48 | 216,5 | 4.644 |

Đoạn kiểm định stereo 14,90 s mất **0,76 s** tính cả khởi động worker, peak **119,1 MiB**, output 397 byte. Trong phép đo đồng thời có giữ phím thủ công, phát MIDI và hiển thị Falling Notes. Trong 35 cửa sổ, animation frame p95 là 7,3 ms, health p95 là 6,2 ms và có 0 cửa sổ RMS dưới 10⁻⁶. Đã mở Thư viện, Game và Practice khi có job nền. PCM số xác nhận sampler phát tiếng. Dropout vật lý ở loa, độ trễ từ phím thật đến loa và độ ổn định trên buổi luyện dài còn **UNKNOWN**. [PCM và mẫu thời gian](tests/phase09-browser.json)

## Nghiệm thu và tái lập

| Hạng mục | Kết quả |
|---|---|
| Baseline 0.8.0 | **PASS 188/188** gồm 133 frontend, 16 backend, 39 browser |
| Regression workspace | **PASS 195/195** gồm 133 frontend, 23 backend, 39 browser. Build, ESLint, Ruff, TypeScript, mypy đạt |
| Worker và tín hiệu trong bộ AI riêng | **PASS 7/7** gồm 4 technical và 3 tích hợp lifecycle/cache |
| Browser AI riêng | **PASS 2/2** gồm luồng đầy đủ và trường hợp chưa thiết lập model |
| Inference thật, hash, parser, phát PCM, ngoại tuyến, lưu MIDI, mở Wait/Game | **PASS** |
| So sánh với Spotify, migration v1/v2/v3, rollback transaction, disk full, timeout, giới hạn RAM, crash/restart | **PASS** |
| Launcher Windows với data tạm, cổng riêng | **PASS** |
| Onset F1 WAV sạch ≥ 0,90 | **FAIL · 0,8451** |
| Tách riêng piano trong bản phối nhiều nhạc cụ, kiểm loa vật lý | **UNKNOWN** |

Có **204 test tự động đạt** khi cộng regression và 9 test AI riêng. Phép đo chất lượng và smoke launcher được báo riêng. `check_ai.py` trả mã **1** vì điều kiện chất lượng. [Baseline](tests/phase09-baseline.log) · [Regression](tests/phase09-regression.log) · [Từng cổng AI](tests/phase09-acceptance.json) · [Technical](tests/phase09-technical.log) · [Worker và E2E](tests/phase09-system.log) · [Launcher ngoại tuyến](tests/phase09-offline-launcher.log)

Trong thư mục dự án, chạy:

```powershell
.venv\Scripts\python.exe scripts\check.py
.venv\Scripts\python.exe scripts\smoke_launcher.py
.venv\Scripts\python.exe scripts\check_ai.py
```

Bộ cuối chạy với weights đã cài. Fixture Spotify trên máy này ở `%TEMP%\basic-pitch-phase09-ref\tests\resources`. Trên máy khác, checkout đúng commit ghi ở manifest và truyền `--reference <đường-dẫn-tests/resources>`. Script thiết lập môi trường test chặn kết nối Python ra ngoài loopback, giữ trình duyệt trong origin của Studio khi chạy luồng AI. Dữ liệu thư viện và cổng test đều riêng. Để tái lập việc server thoát đột ngột giữa lượt inference, chạy `.venv\Scripts\python.exe tests\ai_restart.py` trên Windows. Đo MAESTRO tùy chọn cần mạng, chạy riêng `.ai-env\Scripts\python.exe ai\acoustic_check.py`.

Lỗi kỹ thuật gặp khi triển khai gồm Win32 pseudo-handle bị thu hẹp khi đo working set và nguy cơ chỉ dừng launcher của venv khi hủy hoặc dọn server E2E. Đã truyền handle đúng độ rộng, chạy trực tiếp interpreter nền với venv riêng và kiểm exit code của chính process. Kiểm thử đỏ đầu tiên ghi lại việc module cấu hình còn thiếu. [Red](tests/phase09-red.log) · [Bằng chứng hủy](tests/phase09-cancel.json)

## File và rollback

- Thêm `ai/{worker,note_creation,windows_limits,reference_check,evaluate,technical_checks,acoustic_check}.py`, manifest và LICENSE trong `models/basic-pitch`, lock AI, `scripts/setup_ai.py`, `scripts/check_ai.py`.
- Thêm `backend/studio/{transcription,ai_runtime}.py`, sửa `app.py` và `db.py`. Thêm `frontend/src/ai/{api.ts,TranscriptionStudio.tsx,transcription.css}`, nối trang vào App và MusicLibrary, build lại dist.
- Thêm `tests/{test_transcription.py,ai_fixture.py,ai_offline_app.py,ai_system.py,ai_restart.py,ai_audio_harness.ts}` và evidence `tests/phase09-*`. Điều chỉnh cách khởi động Uvicorn test trong `scripts/browser_test.py` để khi đóng, Windows chờ đúng tiến trình đang giữ SQLite và khóa. Điều chỉnh kỳ vọng schema hiện tại ở hai test lịch sử/thư viện. Cập nhật .gitignore, README, PROGRESS, ARCHITECTURE, ROADMAP, CHANGELOG, TEST_REPORT và THIRD_PARTY_NOTICES.

Dự án chưa dùng Git. ZIP trước Phase 09 đã kiểm CRC, SHA-256 `0acee443d523b61f0feadb4abde115ca7dba163c21ae4544873a91dfacf1f0de`. Database cá nhân được sao lưu bằng SQLite Backup API, schema 1, không có media cá nhân tại lúc sao lưu. Kiểm lại sau các lượt chạy vẫn là schema 1. Đã đối chiếu 167 tệp evidence và sample cũ với ZIP. [Biên bản backup](tests/phase09-backup.json) · [Đối chiếu](tests/phase09-preservation.json)

Để chạy lại đúng bản phát hành 0.8.0, giải nén [ZIP trước Phase 09](../AI-Piano-Studio-before-phase09-20261130-013021.zip) vào thư mục mới. Chép `%LOCALAPPDATA%\AiPianoStudio\backups\before-phase09-20261130-013021\studio.sqlite3` vào thư mục dữ liệu riêng, đặt `PIANO_STUDIO_DATA` trỏ tới đó rồi chạy launcher từ ZIP. Giữ thư mục dữ liệu v4 cùng media nếu cần quay lại bản review. Khi thử trên một thư viện riêng khác, dùng SQLite Backup và chép media của chính thư viện đó trước lần chạy đầu tiên.

Dừng tại Phase 09 để Technical Lead review kết quả nhận diện và trường độ.
