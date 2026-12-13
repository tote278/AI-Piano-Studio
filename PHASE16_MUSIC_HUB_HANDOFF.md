# Phase 16 · Tài khoản, Music Hub và AI Creator

Thông tin bản đang vận hành từ Phase 16.1, receipt backup hiện hành và mốc CA nằm trong [biên bản chốt Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành). Phần bên dưới ghi nghiệm thu Phase 16.

Ngày 03/12/2026, giờ Việt Nam. Docker Dev đang phục vụ bản ứng dụng `f87e2fa`. Người dùng có thể đăng ký, lưu tác phẩm vào thư viện cá nhân và gửi bản MIDI để operator duyệt chia sẻ. URL dưới đây thuộc phiên Quick Tunnel đã kiểm. Khi connector thay phiên, lấy URL mới trên Control Center. Mở Piano Studio

## Sử dụng

1. Bấm **Đăng ký**, nhập tên đăng nhập, tên hiển thị và mật khẩu, rồi **Vào Studio**. **Tài khoản** hiển thị lượt luyện, bài đã lưu, bản phối, dung lượng và các phiên. Người dùng có thể đổi mật khẩu, thu hồi phiên hoặc xuất dữ liệu cá nhân.
2. Mở **Thư viện → Khám phá**, tìm tên bài, tác giả hoặc thể loại rồi lưu một bản vào **Của tôi**. Tại đây có nhóm bài, độ khó, sắp xếp, yêu thích và lần chơi gần nhất. Chọn chế độ **Chờ đánh**, **Tự phát** hoặc **Chỉnh sửa MIDI** từ chi tiết bài. **Nhập từ máy** nhận MIDI, WAV và MP3.
3. Mở **AI Creator**, chọn phong cách, giọng, tempo, tay đàn, độ khó, mức đệm, thời lượng và seed. Nút **Tạo biến thể** thay seed. Có thể phát, sửa, xuất MIDI hoặc lưu bài. Bộ sinh dùng mô-típ, tiến trình hợp âm, cadence và nhịp đệm, rồi xuất qua bộ ghi MIDI Phase 10. Basic Pitch phục vụ luồng **Audio → MIDI** riêng.
4. Để chia sẻ, mở bài MIDI trong thư viện, điền tác giả, thể loại, độ khó, giấy phép và xác nhận quyền phân phối. Tác phẩm chờ duyệt trước khi người khác có thể tải hoặc sao chép. Chủ sở hữu có thể hủy chia sẻ. Người đã lưu bản sao tiếp tục dùng bản của họ.

[Ảnh AI Creator](tests/phase16-creator.png) · [Ảnh Music Hub](tests/phase16-hub.png)

## Tài khoản, lưu trữ và nguồn nhạc

Registry SQLite v5 bổ sung `users.last_login` và hai bảng `community_scores`, `community_marks`. Mỗi owner tiếp tục dùng DB và media riêng. Catalog cộng đồng lưu MIDI đã đối chiếu SHA-256, metadata, tác giả, giấy phép, trạng thái và thời điểm chia sẻ. Giới hạn mỗi owner là 16 bản chia sẻ, tối đa 2 MiB mỗi bản. Trạng thái hiển thị phát sinh từ trạng thái duyệt và quyền của người đọc. Thêm cột và bảng trên registry hiện hữu giữ nguyên ID, tài khoản và thư viện.

Dev cho phép 12 tài khoản, mặc định 256 MiB/owner và một worker AI. Registry có 4 tài khoản sau nghiệm thu, gồm hai tài khoản QA mới. Người tự đăng ký nhận role `user`. Argon2id xử lý tối đa hai lần hash đồng thời trong tiến trình. Đăng ký giới hạn 6 lượt/10 phút trên khóa nguồn quan sát được tại backend. Người dùng qua proxy có thể dùng chung giới hạn. Cookie HTTPS là Secure, HttpOnly, SameSite=Strict. Phiên mặc định phía server là 4 giờ, tùy chọn ghi nhớ là 7 ngày. Registry lưu hash token và hạn của phiên.

Dev tìm trong **ba bản đã đồng bộ** từ Mutopia. Bản dựng có sẵn MIDI, credit, URL nguồn, giấy phép và SHA-256. Danh mục đầy đủ mở trên trang Mutopia. Có thể nhập tệp hợp pháp từ máy. Operator cập nhật tuyển tập ở bước chuẩn bị bản dựng bằng `scripts/sync_mutopia_editions.py`. Dev giữ `network_mode: none`. [Manifest và nguồn từng bản](backend/studio/editions/catalog.json) · [Giấy phép Mutopia](https://www.mutopiaproject.org/legal.html)

| Tác phẩm | Người chuẩn bị bản MIDI | Giấy phép nguồn |
| --- | --- | --- |
| Burgmüller · l’Arabesque | Bas Wassink | Public Domain |
| Debussy · Première Arabesque | Keith OHara | Public Domain |
| Debussy · Deuxième Arabesque | Knute Snortum | CC BY-SA 4.0 |

## Sự cố và nghiệm thu

| Hạng mục | Kết quả và phạm vi |
| --- | --- |
| Mở public lúc 11:36 | **PASS sau sửa.** Journal của `totet-homelab-public.service` ghi connector thoát mã 1 khi đăng ký, HTTP 429, trước khi có hostname. Control Center chỉ hiển thị `failed` từ systemctl. Test worker tái hiện mất chi tiết, sau sửa đọc journal đúng unit, boot và thời điểm gọi, trả nguyên nhân 429. Lượt mở có phê duyệt sau đó qua gate. Cloudflare vẫn quyết định thời điểm chấp nhận yêu cầu đăng ký. |
| Build Docker | **PASS sau sửa.** Candidate đầu tiên không đọc được source dưới UID 10001 do quyền file khi giải nén. Kiểm tra trước khi đóng demo đã bắt lỗi. Candidate kế tiếp chạy bằng UID ứng dụng với filesystem read-only, dữ liệu tạm và mạng tắt. |
| Nhóm bài và độ khó | **PASS sau sửa.** 5 ca khi ô tìm kiếm trống nhận HTTP 503 do truy vấn đếm tham chiếu metadata ngoài bảng nguồn. Truy vấn tổng và danh sách hiện dùng cùng nguồn và điều kiện. Đã thử lại qua API, candidate và giao diện public. |
| Tài khoản và cách ly | **PASS.** Tạo hai tài khoản thật bằng Edge, đăng nhập lại sau khi thay container và truy cập đúng thư viện. Candidate kiểm trùng username, rate limit, hash Argon2id, owner, Range, cache, dữ liệu sau restart và restore độc lập. |
| Cloudflare và điện thoại | **PASS.** Edge bấm liên kết từ trang khác origin với UTM, nhận HTML qua TLS và tải ứng dụng. Chủ dự án xác nhận Safari iPhone trên 5G mở cùng URL và phát tiếng. **UNKNOWN** cho quy trình sáng tác và quản lý tài khoản đầy đủ trên iPhone thật. |
| Quy trình âm nhạc | **PASS.** Edge tạo biến thể, tải MIDI, mở editor, tìm/lưu Mutopia và luyện ở chế độ chờ đánh. Upload MP3 thực, chạy Basic Pitch và tải MIDI hợp lệ qua Cloudflare. |
| Cộng đồng | **PASS.** Hai phiên Edge trên Dev thật. Owner A gửi bản Public Domain, operator duyệt tại CLI, owner B lưu bản sao. A hủy chia sẻ, endpoint của bản chia sẻ trả 404. Candidate cũng kiểm giữ bản sao qua restore, quyền truy cập theo ID, Range và trạng thái báo cáo/yêu thích. |
| Giám sát | **PASS.** Kuma có 8 Up và 2 Paused khi đo, monitor public Up đúng hostname. Portainer 9446, Piano Docker 9448 và ba native preview đều hoạt động. |
| Hồi quy | **PASS.** Windows build, Ruff, ESLint, TypeScript, mypy, 151 Vitest, 44 unit Python đạt trên Windows và 39 Edge. Một test worker đặc thù WSL được skip trên Windows và chạy đạt trên Ubuntu. AI technical/system đạt 4 + 6. CLI quản trị đạt kiểm thử trên registry tạm. |
| Phase 09B | **FAIL đã chấp nhận** từ đợt nghiên cứu. Đợt này chỉ chạy gate kỹ thuật của AI. |
| Tài liệu tham chiếu | **UNKNOWN** cho bản có tên chính xác `TOTET_HOMELAB_HANDOFF_2026-12-02.md`. Tài liệu bàn giao tương ứng sử dụng tại máy là HOMELAB_MASTER_HANDOFF, HOMELAB_CONTROL_CENTER_HANDOFF và Quick Start ngày 02/12. |

[Bằng chứng giao diện sau rollout](tests/phase16-browser.json) · [Bằng chứng duyệt và hủy chia sẻ](tests/phase16-community.json) · [Kiểm thử candidate](tests/phase16_dev.py)

## Vận hành trên laptop

Lấy URL đang phục vụ bằng **TOTET Home Lab → Kiểm tra**. CLI tương đương từ thư mục dự án trong Ubuntu là `python3 -IB deploy/homelab/control/host.py status`. Khi lỗi 429, đợi rồi chọn **Mở demo public**. Control Center dùng lại URL có receipt hợp lệ.

Lệnh sau chạy từ checkout trong Ubuntu. `operator.sh` chỉ chọn container Dev đang chạy theo hai label Compose và chạy Python bằng UID 10001. Quyền truy cập Docker vẫn yêu cầu sudo của operator. Dashboard quản trị bị chặn trên public.

```bash
bash deploy/homelab/dev/operator.sh status
bash deploy/homelab/dev/operator.sh users
bash deploy/homelab/dev/operator.sh community list
bash deploy/homelab/dev/operator.sh community approve --id SHARE_ID
bash deploy/homelab/dev/operator.sh community hide --id SHARE_ID
bash deploy/homelab/dev/operator.sh quota USERNAME 256
bash deploy/homelab/dev/operator.sh revoke USERNAME
bash deploy/homelab/dev/operator.sh lock USERNAME
bash deploy/homelab/dev/operator.sh unlock USERNAME
```

Bật tự đăng ký bằng marker root `/var/lib/piano-studio-dev/registration-enabled` (0600). Để đổi, trong cửa sổ bảo trì dùng **Đóng demo public**, operator thêm hoặc bỏ riêng marker, sau đó chạy lại **Mở demo public**. Gate đối chiếu `/api/account/status` với marker trước khi mở. Quota mặc định, số tài khoản, hàng đợi và CPU/RAM lấy từ Compose Dev trong bản triển khai đã duyệt.

## Backup và rollback

- Source trước thay đổi ở `.release-build/phase16-preflight/source-daca1a8.zip`, SHA-256 `16d71a737fb63a4f58a495225bfac7299671c937ec96269d7428ec477ec15b4f`. Patch các thay đổi đã có trong checkout nằm cùng thư mục.
- Archive Dev ngay trước migration là `/var/lib/piano-home-backups/dev/home-lab-dev-20261203T045609198682413Z.zip.gpg`. Unit hoàn tất lúc 11:56:12. Runbook kiểm SHA-256 ciphertext, giải mã đối chiếu, restore sang volume `piano-backup-qa-home-lab-dev-20261203T045609198682413Z`, kiểm integrity và thu hồi session trong bản restore. Hai tài khoản QA tạo sau mốc này. Candidate đã thử backup/restore dữ liệu có bản chia sẻ.
- Ảnh ứng dụng cuối `ai-piano-studio:phase16-f87e2fa2ac8d`. Đợt sửa bộ lọc giữ connector và volume, kiểm queue hai lần, dùng 503 maintenance bên ngoài, thay riêng studio-dev, kiểm lại security gate, HTML và HTTPS 200 cùng hostname. Lượt cuối ghi nhận 4 accounts, 0 running/queued AI.
- Rollback riêng bản sửa bộ lọc trong cửa sổ đã duyệt dùng bản helper đã cài thuộc root và image Phase 16 trước đó. Lệnh trong Ubuntu là `sudo /usr/bin/python3 -IB /var/lib/totet-phase16-rollback/f87e2fa2ac8d/refresh_image.py sha256:f780ef03c45e537373ba57e329bdd3ceb76b2205955cd009663f36aed1139aa7`. Helper chỉ áp dụng khi phiên public hiện tại còn hợp lệ. Nó kiểm queue và chạy lại maintenance, candidate gate, nhận dạng connector và HTTPS. **UNKNOWN** cho diễn tập rollback thủ công trên demo đang phục vụ.
- Để quay về trước Phase 16, đóng demo theo Control Center, backup dữ liệu hiện hành theo runbook, sau đó operator phục hồi ba file Dev dưới `/opt/totet-homelab` từ snapshot `/var/lib/totet-phase16-rollback/0ba31d6f067c/opt/totet-homelab`, bỏ marker đăng ký và gắn lại tag live từ `ai-piano-studio:before-phase16-0ba31d6f067c`. Khi cần quay lại dữ liệu cũ, restore sang volume độc lập và đối chiếu trước khi chuyển. Mở lại demo qua gate. [Runbook backup](HOMELAB_BACKUP_RUNBOOK.md)
- ZIP Windows Stable 1.0.0 đối chiếu manifest đạt SHA-256 `65ca8f6e9682c85c1b8118572879b330029f1286717d6027189ba8201d829066`. Checkpoint ứng dụng `f87e2fa`, tag bàn giao gồm tài liệu và ảnh `phase16-music-hub-20261203`.
