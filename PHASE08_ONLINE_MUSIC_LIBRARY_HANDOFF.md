# AI Piano Studio · Phase 08 · Online Music Library

**0.8.0 · Windows x64 · 30/11/2026**  
Workspace `C:/work/AI-Piano-Studio`

## Dùng thử

Mở **start.cmd → Thư viện → Khám phá**, nhập **Arabesque**, chọn bản của Burgmüller rồi nhấn **Tải MIDI**. Trong **Tải xuống**, chọn **Xem bài đã lưu**, chọn chế độ và **Mở trong Studio**. Các chế độ gồm Tự phát, Hướng dẫn, Chờ đánh, Nốt rơi, Game và Practice. Nếu phiên Studio cũ còn mở, có thể chạy launcher ở cổng khác với `$env:UVICORN_PORT='8766'` trong PowerShell.

**Của tôi → Nhập từ máy** nhận MIDI, MP3 hoặc WAV PCM. Dùng biểu tượng sao cho yêu thích, chọn bộ lọc Gần đây để xem những bản đã mở. Sau khi thu, bấm **Lưu bản thu vào thư viện** nếu muốn giữ qua lần đóng tab. Nút xóa bài tác động tới media và metadata của bài. Các lượt luyện đã lưu vẫn xem được trong Lịch sử.

## Nguồn, bản quyền và phạm vi tìm kiếm

Mutopia là provider tìm kiếm đang hoạt động. Adapter dùng form tìm kiếm chính thức, lấy bảng kết quả HTML theo trang và các bộ lọc từ trang tìm kiếm nâng cao. Khi người dùng tải, adapter đọc RDF của bản phối, kiểm tra tên, liên kết tài sản và giấy phép trước khi nhận MIDI. Phần chi tiết giữ tác giả, bản phối, nguồn, thể loại, nhạc cụ và người đóng góp khi nguồn cung cấp. [Mutopia](https://www.mutopiaproject.org/) · [Tìm kiếm chính thức](https://www.mutopiaproject.org/advsearch.html) · [Giấy phép](https://www.mutopiaproject.org/legal.html)

| Cách tiếp cận | Quyết định |
|---|---|
| Form tìm kiếm, HTML và RDF của website | Trả đúng các bản đã xuất MIDI, lấy một trang theo yêu cầu. Dễ cache. Adapter phụ thuộc cấu trúc bảng và tên trường RDF, cần cập nhật nếu website đổi. |
| Kho LilyPond của Mutopia trên GitHub | Hữu ích để đối chiếu nguồn biên tập. Quét toàn bộ cây hoặc build LilyPond làm tăng dung lượng và công bảo trì cho tìm kiếm trên laptop. [Kho chính thức](https://github.com/MutopiaProject/MutopiaProject) |
| Duyệt toàn bộ FTP | Có tệp MIDI và RDF gốc nhưng cần nhiều request để tự lập chỉ mục. Phase 08 chỉ truy cập tài sản được chọn. |

Bản phối được tải khi xác định được Public Domain hoặc giấy phép Creative Commons Attribution / Attribution-ShareAlike mà adapter nhận biết. Byte gốc và attribution được giữ cùng nguồn. “Tải từ liên kết” còn hỗ trợ các URL MP3 Salamander khớp chính xác manifest đã đóng gói, có đối chiếu SHA-256 và CC BY 3.0. Đây là nguồn tài sản trực tiếp. Khám phá hiện tìm trong catalog Mutopia. Những bản không có một liên kết MIDI đơn được xác minh chỉ hiện metadata. Tìm artist tùy thuộc metadata thực tế. Độ khó không được suy đoán.

## API, cache và lưu trữ

Hợp đồng **library v1** dưới `/api/library`. Interface Provider định nghĩa search, filters và metadata. Search rỗng dùng để duyệt. Danh mục dùng debounce 250 ms và AbortController khi thay truy vấn, lọc hoặc đổi trang. Mutopia trả 10 mục/trang. Thư viện cá nhân trả 20 mục/trang. Tìm trong dữ liệu đã lưu dùng Unicode casefold, chuẩn hóa dấu và đ/Đ. Với truy vấn nhiều từ, adapter có thể thử thêm một trang theo từ khóa rồi lọc kết quả đã chuẩn hóa. Độ phủ tìm kiếm vẫn phụ thuộc vào chỉ mục và cách viết của nguồn.

| API | Chức năng |
|---|---|
| GET providers, filters | Phiên bản, nguồn, trạng thái cache, lựa chọn lọc, dung lượng catalog và media. |
| GET search hoặc catalog | q, composer, instrument, genre, source, page, refresh và offline. Trả items, next, trang và trạng thái nguồn/cache. |
| GET songs, songs/{hash} | Danh sách và chi tiết. Lọc tất cả/MIDI/audio/bản thu/yêu thích/gần đây, tìm và sắp theo sáu trường. |
| POST import | Body là byte của file, name và recording trong query. |
| POST downloads, GET downloads, GET/DELETE downloads/{id} | Tạo, theo dõi, hủy tác vụ. Thử lại bằng một POST mới. |
| GET assets/{hash} | Trả đúng media và MIME đã kiểm tra. |
| PATCH/DELETE songs/{hash}, POST songs/{hash}/play | Đổi tên, đánh dấu yêu thích, xóa và cập nhật lần mở/phát gần nhất. |
| DELETE cache | Xóa catalog đã cache. Thư viện cá nhân có vòng đời riêng. |

Cache theo truy vấn và trang, tối đa 128 mục, thời hạn thông thường 24 giờ, bộ lọc 7 ngày. Mở Studio và Của tôi chỉ đọc localhost. Khi nguồn lỗi, có thể dùng trang cũ hoặc tìm trong các mục từng lưu. Mục chưa tải và bài đã có file trên đĩa được hiển thị riêng. Trong Tải xuống có dung lượng cache và nút dọn cache.

SQLite dùng `PRAGMA user_version=3`. Giao dịch khởi tạo/migrate từ database mới, v1 hoặc v2 bảo toàn preferences và practice_sessions. `library_songs` lưu hash, tiêu đề, định dạng, dung lượng, thời lượng, số track/nốt, đánh dấu bản thu, yêu thích và thời gian. `song_sources` liên kết các URL cùng byte với metadata JSON. `catalog_cache` lưu kết quả truy vấn. `managed_media` ghi nhận file do thư viện quản lý để phục hồi sau gián đoạn. Media đặt ở `library-media/<sha256>.media` bên cạnh SQLite. `PIANO_STUDIO_DATA` đổi thư mục gốc cho cả hai.

## Download Manager và xác thực

Hai worker tải đồng thời, giữ tối đa 64 tác vụ gần nhất trong RAM. UI đọc trạng thái queued, downloading, validating, completed, failed hoặc cancelled. Khi thiếu Content-Length, thanh tiến độ không xác định tổng số byte. Hủy được đến trước lúc công bố giao dịch. Thử lại bắt đầu lượt tải mới. Nếu đóng cả server, hàng đợi hết hiệu lực. Bài đã commit tồn tại trên đĩa.

File tạm dùng UUID. Backend kiểm dung lượng trống, giới hạn byte thực nhận, phát hiện tải bị ngắt, đối chiếu kích thước khi có Content-Length, kiểm cấu trúc rồi tính SHA-256. SMF tối đa 8 MiB. MP3 và WAV tối đa 64 MiB. MIDI đi qua cùng hàm parseMidi TypeScript như trình duyệt. Build xuất hàm này thành bundle backend. Wheel quickjs-ng được pin phiên bản và hash, chạy bundle có giới hạn heap/thời gian. Dữ liệu MIDI đưa vào dưới dạng giá trị, mã JavaScript thực thi chỉ đến từ bundle đã build. [Wheel và giấy phép](https://pypi.org/project/quickjs-ng/0.18.0.2/)

WAV kiểm header PCM, kích thước và frame cuối. MP3 kiểm chuỗi frame Layer III và tính thời lượng theo sample rate. Trình duyệt nghe qua audio element và tạm dừng MIDI trước khi preview. Mở MIDI kiểm lại parser và SHA-256 trước khi thay bài trong transport hiện tại. Game/Practice giữ semantics kết thúc lượt cũ. Không tạo sampler hoặc MIDI transport khác. Bản thu lưu qua exporter hiện có.

Commit metadata dùng khóa ghi SQLite và chuyển file atomically trong cùng volume. Byte giống nhau dùng một file, hai bản cùng tên khác hash vẫn độc lập. Lỗi ghi bị rollback, file tạm được dọn khi tác vụ thoát. Khi khởi động lại, bộ thu hồi chỉ đối chiếu các hash đã ghi nhận là do ứng dụng quản lý. File staging cũ theo quy ước nội bộ được dọn sau 24 giờ. Bản ghi có media bị mất mang trạng thái unavailable và có thể phục hồi bằng việc nhập lại đúng byte.

## Ranh giới mạng

Launcher bind 127.0.0.1. API thư viện kiểm Host loopback, Origin và Fetch Metadata, các phương thức ghi yêu cầu header `X-Studio-Library: 1`. Backend chỉ đưa request HTTPS đến nhà cung cấp xác minh. Mỗi redirect được xét lại, redirect khác host bị chặn. DNS phải trả địa chỉ public, socket nối vào IP đã chọn, kiểm tra peer và xác thực tên host khi bắt tay TLS. Không chuyển cookie hay thông tin xác thực từ trình duyệt. Timeout socket 10 giây, giới hạn redirect, kích thước và thời gian nhận stream. Đường dẫn lưu không dựa trên tên file do người dùng hoặc website cung cấp. React hiển thị metadata dạng text.

## Nghiệm thu

Baseline 0.7.0 đạt 172/172 test. Gate 0.8.0 đạt **188/188**, gồm 133 Vitest, 16 unittest backend và 39 E2E. Live smoke với Internet và smoke launcher là hai phép kiểm riêng, nằm ngoài tổng trên. [Baseline](tests/phase08-baseline.log) · [Red trước triển khai](tests/phase08-red.log) · [Gate trước nâng](tests/phase08-pre-release.log) · [Gate phát hành](tests/phase08-release.log)

| Phạm vi | Kết quả | Bằng chứng |
|---|---|---|
| Tìm, lấy metadata/giấy phép, tải từ Mutopia | PASS | [HTTP thực và hash](tests/phase08-live.json) |
| Phát sampler, reload và phát lại khi chặn Internet | PASS | [Live smoke](tests/phase08-live-release.log), [RMS và request đối chứng](tests/phase08-live.json) |
| Tải trực tiếp MP3 thuộc allowlist | PASS | [Receipt và hash so khớp manifest](tests/phase08-live.json) |
| VI/EN, MIDI, WAV/MP3, preview, bản thu, favorite, recent, đổi bài và history | PASS | [Regression Edge và backend](tests/phase08-release.log) |
| Migration mới/v1/v2, rollback và bảo toàn dữ liệu | PASS | [HistoryTests và LibraryTests](tests/phase08-release.log) |
| Giới hạn file/request, Host/Origin, địa chỉ, redirect, HTTP lỗi, cancel, retry, staging và file ngoài quản lý | PASS | [Các test backend](tests/phase08-release.log) |
| Offline launcher, offline wheel từ venv trống | PASS | [Launcher](tests/phase08-launcher.json), [cài bằng hash](tests/phase08-offline-install.json) |
| Fixture 6.144 nốt trên dist, không thêm AudioContext | PASS | [Falling](tests/phase08-benchmark-falling.json), [Guided](tests/phase08-benchmark-guided.json), [Game](tests/phase08-benchmark-game.json) |
| Độ trễ/phản hồi loa vật lý bản 0.8.0 | UNKNOWN | Phép đo ở Phase này lấy tín hiệu số qua AnalyserNode. |

**Phép thử thật.** l'Arabesque, J. F. F. Burgmüller (1806–1874), Opus 100. Metadata bản phối ghi Public Domain và người đóng góp Bas Wassink. HTTP cho kết quả tìm kiếm, RDF và MIDI đều trả 200. File 2,643 byte, 3 track, 283 nốt, 26.053 giây, hash `9b689a9b3f178e7bb2b5899d0559e223e9d8de7081d83fc087760ac2b4d378e1`. Mẫu RMS lúc phát 0.0001040, sau reload với Internet bị chặn 0.0063441. Truy vấn buộc ra Internet lúc đó trả 503. Môi trường thử chỉ chặn kết nối ngoài của tiến trình test, vẫn cho phép localhost. [Trang bản phối](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=203) · [RDF](https://www.mutopiaproject.org/ftp/BurgmullerJFF/O100/25EF-02/25EF-02.rdf) · [MIDI](https://www.mutopiaproject.org/ftp/BurgmullerJFF/O100/25EF-02/25EF-02.mid)

**Số đo.** Trong lần chạy live, từ nhập truy vấn đến chi tiết 1829 ms, tải và xác thực 2844 ms, parse MIDI trong trình duyệt 2.80 ms, mở bài tới có PCM 515 ms. JS heap lấy mẫu khi duyệt là 6,062,129 byte, payload cache 17,750 byte. Cache tính byte payload SQLite, chưa gồm overhead page của SQLite. Với 6.144 nốt, p95 khoảng cách khung Canvas lần lượt là 7.4 ms ở Falling, 6.8 ms ở Guided và 6.9 ms ở Game. Mỗi lần đo có một AudioContext. Bốn lần mở lại cùng bài và một lượt tải nền trong E2E vẫn giữ một AudioContext và có PCM. Các số là phép đo Edge headless trên máy này.

### Ảnh từ bản build trên Edge

| Khám phá · nguồn thật | Tải xuống |
|---|---|
| ![Kết quả Mutopia](tests/phase08-online.png) | ![Tải MIDI](tests/phase08-downloads.png) |
| ![Thư viện cá nhân](tests/phase08-library.png) | ![MIDI từ thư viện](tests/phase08-playing.png) |

![Nghe thử MP3 trên máy](tests/phase08-audio.png)

## Thành phần thay đổi

- Backend mới gồm `backend/studio/provider.py`, `downloads.py`, `media.py`, `storage.py`, `library.py` và `generated/validate-midi.js`. Tích hợp FastAPI và migration trong app.py, db.py.
- Frontend mới gồm `frontend/src/library/api.ts` và `MusicLibrary.tsx`. App.tsx, studio.css, PracticeControls.tsx, midi/parser.ts và MidiControls.tsx tích hợp mở bài, tính fingerprint, thư viện và lưu bản thu.
- Build thêm `scripts/validate-midi.ts`, script build trong package.json, wheel trong vendor, pin trong requirements.txt và vendor/requirements-windows.lock, cập nhật THIRD_PARTY_NOTICES. Đồng bộ lockfile, phiên bản FastAPI/footer và build dist.
- Test gồm `tests/frontend/library.test.ts`, `tests/test_library.py`, `tests/library_fixture.py`, `tests/live_provider_app.py` và `scripts/live_library.py`. Mở rộng browser_test.py, smoke_launcher.py. Test v1 kiểm đích migration v3. Test điều hướng kiểm trang thư viện thật thay cho thông báo “Phase 08” của placeholder.
- Cập nhật README, ARCHITECTURE, PROGRESS, ROADMAP, CHANGELOG, TEST_REPORT và tài liệu này. Bằng chứng có tiền tố phase08.

## Backup và rollback

Trước Phase 08, ZIP mã nguồn và dist 0.7.0 có SHA-256 `0cd7cee9a3df4e7cbe2b70634003fdc3929f09d29b142e1fcf7281a8b211d4be`, CRC đã kiểm. [ZIP 0.7.0](../AI-Piano-Studio-before-phase08-20261129-204059.zip) · [Biên bản](tests/phase08-backup.json)

Database cá nhân mặc định trên laptop thực tế vẫn ở **schema v1** khi kiểm tra. Đã sao lưu nhất quán bằng SQLite backup từ kết nối read-only vào `%LOCALAPPDATA%\AiPianoStudio\backups\before-phase08-20261130-010608.sqlite3`, kiểm integrity và hash. SQLite v2 có dữ liệu preferences và practice_sessions được dựng trong thư mục tạm để kiểm migration lẫn rollback khi DDL lỗi. Các bài tải thử, lượt Game, MP3 và ảnh minh họa đều từ phiên thử nghiệm. Đã so byte 82 tệp evidence cũ và 60 bản sample trong source/dist với ZIP trước Phase 08. [Đối chiếu sau build](tests/phase08-preservation.json) [Bằng chứng backup cá nhân](tests/phase08-db-backup.json)

Để quay lại 0.7.0, giải nén ZIP vào thư mục mới, sao chép database **trước migration** vào một thư mục dữ liệu riêng với tên studio.sqlite3, đặt PIANO_STUDIO_DATA trỏ đến thư mục đó rồi chạy start.cmd. Code 0.7.0 tự nâng bản sao v1 lên v2 khi cần. Nếu dùng PIANO_STUDIO_DATA tùy chỉnh trên máy khác, sao lưu riêng database v2 của thư mục đó trước khi chạy bản mới. Giữ thư mục dữ liệu v3 và media để có thể quay về 0.8.0.

Phase 08 dừng tại đây để Technical Lead review. MP3/WAV nghe thử được, chưa có dữ liệu nốt để học hoặc chấm điểm. Độ trễ từ bàn phím đến loa vật lý chưa được đo. Phase 09 chưa triển khai.
