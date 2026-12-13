# Phase 16.1 · Music Hub và bàn giao vận hành

Ngày 03/12/2026, giờ Việt Nam. Docker Dev đang chạy image `ai-piano-studio:phase161-5a07a2bb1247` từ commit `5a07a2b`. Phiên Quick Tunnel được giữ trong lúc thay riêng container Studio. Mở Piano Studio

## Chốt vận hành

Đối chiếu ngày **03/12/2026**, giờ Việt Nam. Checkpoint phát hành `af263cd` và tag `phase161-music-hub-20261203`. App đang chạy `5a07a2b`. Checkpoint chốt bổ sung tài liệu và bằng chứng vận hành.

| Hạng mục | Trạng thái |
| --- | --- |
| Public và Kuma | **PASS.** HTTPS trang chủ từ điều hướng khác origin với UTM trả 200, health `ok`. Kuma 8 Up, 0 Down, 2 Paused với heartbeat đúng hostname. [Snapshot](tests/phase161-closeout-status.json) |
| Đăng ký trên iPhone thật | **UNKNOWN.** Chủ dự án chưa thể thử trong đợt này. Đăng ký và đăng nhập ở Chromium 390 px trên candidate đã đạt. |
| Tải MIDI và mở Editor trên iPhone thật | **UNKNOWN.** Chromium đã tải MIDI hợp lệ và mở được piano roll. Safari iPhone đã xác nhận tìm và nghe *Für Elise* từ lần nghiệm thu trước. |
| Cooldown 429 trên EXE | **PASS** với test mô phỏng. EXE đang chạy khớp SHA-256 bản phát hành, worker WSL và hồi quy `local_origin` đạt. **UNKNOWN** cho sự kiện 429 thật, vì journal không ghi lỗi này từ khi mở EXE mới. [Cách ghi nhận khi có sự kiện](HOMELAB_CONTROL_CENTER_HANDOFF.md#kiểm-tra-nhanh-và-xử-lý-429) |
| Backup production mới | **PENDING**, chờ chủ dự án duyệt cửa sổ và xác nhận mở lại demo. Hai unit đang sẵn sàng, filesystem Ubuntu báo còn khoảng 918 GiB và ổ C: chứa VHDX còn 44,1 GiB lúc đo. Bản mới cần gồm registry tài khoản, cơ sở dữ liệu và media thư viện, catalog cộng đồng. Receipt cũ từ 11:56 ngày 03/12 vẫn kiểm được qua Control Center. [Quy trình backup và restore](HOMELAB_BACKUP_RUNBOOK.md#backup-production-dev-từ-control-center) |
| Chuẩn bị CA trước 14/12 | **PASS** cho kiểm live, bốn CSR và diễn tập QA. **PENDING** cho nơi cất khóa ngoại tuyến, phạm vi trust, ký CA mới và cửa sổ chuyển từng listener. Bốn leaf live hết hạn 28/12 lúc 21:28:26. [Kế hoạch CA có mốc](HOMELAB_1.0_MAINTENANCE.md#chuẩn-bị-trước-14122026) |

### Chuẩn bị cửa sổ bảo trì gộp

- **PASS** cho Control Center đã cập nhật. Hạn TLS, thời điểm backup và dòng trạng thái thực tế hiển thị `dd/MM/yyyy, HH:mm:ss`. Khởi động lại EXE qua khay giữ connector đang phục vụ.
- **PASS** cho bản dựng Studio `73d46b2` ở máy kiểm thử. Định dạng áp dụng cho hồ sơ, phiên đăng nhập và lịch sử luyện trong giao diện tiếng Việt. TypeScript, lint, build, hai test định dạng và phép kiểm browser lịch sử luyện đều đạt. Một ca đo thời gian phản hồi khi luyện ghi 0 ms ở cả baseline `f7351f4` và bản đã sửa. App production vẫn ở `5a07a2b` cho đến lúc triển khai.
- **PASS** cho kiểm tra trước bảo trì. Hai tài khoản QA hiện có đăng nhập qua Cloudflare và đọc được hai thư viện riêng. Trang chủ và health trả 200, Kuma có heartbeat đúng hostname và monitor TLS vượt ngưỡng 14 ngày.
- **PENDING** cho backup production, triển khai bản Studio mới và CA thật. Quy trình backup mã hóa và restore riêng đã chuẩn bị sẵn. Cửa sổ gián đoạn và mở lại demo chờ chủ dự án duyệt. Nơi lưu khóa CA ngoại tuyến và phạm vi trust cần được xác nhận trước khi ký và chuyển trust. [Thứ tự cửa sổ gộp](HOMELAB_1.0_MAINTENANCE.md#cửa-sổ-gộp-sau-phase-161)

## Tuyển tập và trải nghiệm

- **60 MIDI của 23 tác giả**, gồm *Für Elise*, *Clair de Lune*, ba bản *Gymnopédie*, *Maple Leaf Rag* và *The Entertainer*. 49 bản Public Domain và 11 bản CC BY-SA 4.0. Manifest lưu tựa, tác giả, người chuẩn bị bản MIDI, nguồn RDF, đường dẫn giấy phép và SHA-256. Đã đọc lại RDF và đối chiếu hash của cả 60 tệp. MIDI nguyên bản chiếm 684.855 byte. [Manifest từng bản](backend/studio/editions/catalog.json) · [Điều khoản Mutopia](https://www.mutopiaproject.org/legal.html)
- **Độ khó ước tính** từ số nốt trên giây của parser hiện có. Có 12 bài dễ, 40 trung bình và 8 khó. Ngưỡng dễ dưới 5 nốt/giây, ngưỡng khó từ 11 nốt/giây. Các mức này giúp lọc nhanh và không thay cho đánh giá kỹ thuật ngón.
- **Thư viện → Khám phá** tìm kiếm bỏ dấu và lọc theo tác giả, thể loại, độ khó. Mỗi bài có nguồn, credit, tải MIDI, lưu và yêu thích. Chọn Tự phát, Chờ đánh, Nốt rơi hoặc MIDI Editor trên thanh **Mở bằng**. Nghe hoặc mở bài dùng transport và parser của Studio. Thư viện cá nhân ghi nguồn bài AI Creator hoặc cộng đồng khi có.
- Màn hình đăng ký có hướng dẫn sau khi tạo tài khoản. Form trên điện thoại dùng cỡ chữ 16 px, vùng chạm lớn và các trường username tắt tự viết hoa. Hồ sơ hiển thị dung lượng đã dùng và giới hạn. Dev tiếp tục áp dụng 256 MiB/owner, 12 tài khoản, SQLite và Argon2id.
- **AI Creator** dùng bộ sinh theo quy tắc và seed với các preset hiện hành. Bản tạo có thể lưu, xuất MIDI, sửa trong Editor và chuyển thẳng sang Chờ đánh.

[Ảnh tuyển tập trên website public](tests/phase161-live-catalog.png) · [Ảnh bố cục điện thoại trong candidate](tests/phase161-mobile.png) · [Ảnh form đăng ký](tests/phase161-signup.png) · [Ảnh AI Creator](tests/phase161-creator.png)

## Đồng bộ và Control Center

Chạy `python scripts/sync_mutopia_editions.py --target 60` trên máy operator trước khi build. Công cụ dùng provider Mutopia hiện có, tải tệp mới theo URL nguồn, kiểm định dạng bằng parser và đối chiếu SHA-256. Các tệp hợp lệ đã lưu được dùng lại. Chạy lại với tuyển tập đủ 60 bài thành công khi chặn kết nối mạng trong bài test. Container Studio Dev dùng `network_mode: none`.

Khi Cloudflare trả 429, Control Center hiển thị lý do, đếm ngược **120 giây** rồi bật nút **Thử mở lại demo**. Mốc chờ được lưu trong Settings. Nút và lệnh trong khay cùng áp dụng mốc chờ. Worker chỉ cho phép một thao tác tại một thời điểm. Lượt thử lại vẫn dùng xác nhận, receipt và security gate hiện có.

Shortcut Desktop mở `release/HomeLab/TOTET Home Lab/TOTET Home Lab.exe`. EXE đã build, thay vào thư mục cũ và mở trên laptop. SHA-256 `679b378c0a3140294eda43d3aa22b0cc65c68b66f1811dc5d6141dadff6bb9bb`. Thư mục bản EXE trước đó nằm tại `.release-build/phase161-before-desktop`.

## Nghiệm thu

| Hạng mục | Kết quả |
| --- | --- |
| Docker candidate qua Caddy HTTPS loopback | **PASS.** Dùng project và dữ liệu QA riêng. Chromium ở 390 px và desktop đạt đăng ký, đăng nhập, phân trang, lọc, tải MIDI, lưu yêu thích, Nốt rơi, MIDI Editor và AI Creator sang Chờ đánh. |
| Docker candidate không có mạng | **PASS.** API kiểm tài khoản trùng, rate limit, giới hạn tài khoản bằng fixture 3 user, quota 413, owner isolation, Range, cache, copy/withdraw, backup/restore và MP3 → Basic Pitch → MIDI. Đăng nhập và dữ liệu thư viện tồn tại sau restart. |
| Cộng đồng và restore | **PASS** trên dữ liệu tạm. Xác minh submit, duyệt, report, yêu thích, copy và hủy chia sẻ. Sau restore, MIDI bản sao khớp SHA-256 nguồn, bản đã hủy trả 404 và các phiên cũ đã được thu hồi. |
| HTTPS public | **PASS.** Sau maintenance 503, backend mới đạt gate và trả HTTPS 200 với cùng hostname. Edge bấm liên kết từ origin khác có UTM, nhận HTML, tìm Gymnopédie, tải MIDI, mở Chờ đánh, rồi chạy MP3 → MIDI. |
| Safari iPhone | **PASS** cho đăng nhập, mở tuyển tập, tìm *Für Elise* và nghe thử theo xác nhận của chủ dự án. **UNKNOWN** cho đăng ký, tải MIDI và Editor trên iPhone thật. |
| 429 trên Control Center | **PASS** với lỗi 429 mô phỏng và test worker WSL. Kiểm lưu thời hạn, từ chối thao tác trong 120 giây, bật lại nút và khóa bấm lặp khi có worker. **UNKNOWN** cho lần nhận 429 thật trên bản EXE này. |
| Dịch vụ đang chạy | **PASS.** Kuma 8 Up, 0 Down, 2 Paused và đúng hostname. Portainer, Piano Docker và các preview tiếp tục trả health. SHA-256 ZIP Windows Stable 1.0.0 khớp manifest đã bàn giao. |
| Hồi quy | **PASS.** Build, lint, mypy, TypeScript, 151 Vitest, 44 test Python trên Windows, 1 test riêng WSL, 39 browser Edge, 4 AI technical và 6 AI system. Phase 09B giữ kết quả nghiên cứu trước đó. |

[Biên bản Edge public](tests/phase161-browser.json) · [Chromium candidate](tests/phase161_candidate.py) · [API/restore candidate](tests/phase16_dev.py) · [Test thời gian chờ](tests/phase161_cooldown.py)

## Backup, rollback và Git

- **Backup v5 và restore có dữ liệu mới đạt trên candidate.** Backup chứa tài khoản, bài Mutopia từ tuyển tập mở rộng và bản sao cộng đồng. Restore chạy vào thư mục riêng. Đợt này không tạo archive production mới. Bản mã hóa đã kiểm của Dev vẫn là `/var/lib/piano-home-backups/dev/home-lab-dev-20261203T045609198682413Z.zip.gpg`. Snapshot code trước Phase 16.1 là commit `447af76`. [Runbook backup](HOMELAB_BACKUP_RUNBOOK.md)
- **Rollback backend** dùng image Phase 16 trước đó và cùng cơ chế đổi image. Trong cửa sổ bảo trì, nếu phiên public đã xác minh vẫn hoạt động, chạy lệnh dưới đây. Helper kiểm queue trước và sau khi đóng ingress, rồi chạy lại security gate. Dữ liệu hiện hành nằm trong volume Dev. **UNKNOWN** cho lượt rollback thủ công trên bản live.

  ```bash
  sudo /usr/bin/python3 -IB /var/lib/totet-phase16-rollback/f87e2fa2ac8d/refresh_image.py sha256:7bcd549100b0b5ad2b1b5b41c71567cbb13cd1d3c424d8d0199fa6f15ef00908
  ```

- **Rollback Control Center** thoát ứng dụng từ khay, lưu thư mục EXE hiện tại và đưa thư mục `.release-build/phase161-before-desktop` về vị trí dự kiến của shortcut, rồi mở lại ứng dụng.
- **Git** commit ứng dụng đang chạy `5a07a2b`. Tag `phase161-music-hub-20261203` bao gồm test và biên bản bàn giao.
