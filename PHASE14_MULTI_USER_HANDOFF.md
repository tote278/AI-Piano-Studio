# AI Piano Studio · Bàn giao Phase 14

**Server-auth 1.1.0-server-preview.2** mở tại **http://127.0.0.1:8767** trên Ubuntu 24.04 WSL2. Edge từ Windows truy cập qua loopback. Bản preview dùng thư mục dữ liệu Linux riêng. Đăng ký mặc định tắt và chưa có admin trong dữ liệu preview. Admin tạo bằng CLI tương tác. Cổng 8766 đã không có listener khi kiểm kê đầu phase. Dữ liệu và bản dựng Phase 13 được bảo toàn. [Trạng thái thực tế](tests/phase14-serving.log) · [Tạo admin và vận hành](ADMIN_GUIDE.md) · [Dùng tài khoản](USER_MANAGEMENT.md)

## Kiến trúc

Schema v5 là registry tài khoản và owner. `accounts.sqlite3` lưu người dùng, role, session hash, quota, preferences và audit. Mỗi owner có SQLite v4 và media riêng tại `owners/<id>/`. Gateway phân quyền trước khi gọi FastAPI nghiệp vụ. Legacy Windows và server-local tiếp tục đọc v4 riêng. Migration v4 qua ZIP đã xác minh, nhập vào owner được chỉ định bằng CLI lúc tắt phiên server-auth. [Kiến trúc bảo mật](SECURITY_ARCHITECTURE.md)

- **Account API.** Đăng ký tùy cấu hình, đăng nhập, đăng xuất, đổi mật khẩu, quản lý phiên, cài đặt, thống kê và export. Cookie HttpOnly / SameSite Strict / Path=/ / 8 giờ. HTTP loopback dùng Secure=false. Secure trên HTTPS có code path và chưa kiểm thử TLS cuối.
- **Studio API.** Thư viện, media/Range, audio, bản phối, bản ghi, AI jobs/cache và lịch sử truy xuất trên tenant đã xác thực. Guest dùng piano và MIDI local. Khi đổi tài khoản, UI dừng phiên cũ và tải lại trang. Requests đã nhận có thể hoàn thành trong dữ liệu của owner cũ. Job nền thuộc owner và admin có thể hủy.
- **Admin API.** Role được kiểm cho tổng quan, users, quota, session, queue và audit. Admin thao tác vận hành và xác thực bằng tài khoản đã tạo qua CLI. Web backup/restore toàn server bị từ chối. Các tác vụ này đi qua CLI và lease offline.
- **Quota và AI.** Mặc định 500 MiB/owner, 3 queued/owner, 12 toàn queue, 1 worker toàn server. Dung lượng đang ghi và đã lưu được kiểm với reservation. Rate limit cho login/registration/upload/AI. Worker giữ timeout, process group, giới hạn tài nguyên và crash recovery Phase 13.
- **Mã và model.** Basic Pitch 1.20.1 CPU, model, preset và thuật toán giữ từ Phase 13. Runtime auth bổ sung hai wheel Argon2 khóa SHA-256 và bootstrap riêng trong WSL. [Khóa Argon2](vendor/requirements-auth-linux.lock) · [Bootstrap online và offline](tests/phase14-bootstrap.log)

## Nghiệm thu

| Hạng mục | Trạng thái |
|---|---|
| Auth và phiên | PASS. Argon2id, lưu hash, xoay cookie, hết hạn, đăng xuất, đổi mật khẩu, revoke, khóa và mở khóa. |
| Guest và quyền admin | PASS. Guest piano/MIDI local và API riêng bị từ chối. Edge chạy admin dashboard, tạo user, khóa/mở, chỉnh quota và revoke. CLI nhập mật khẩu qua terminal và test xác minh không echo. |
| Tenant isolation | PASS. Metadata, tài sản MIDI/audio, Range, bản phối, lịch sử, trạng thái/kết quả/hủy AI và cache được đối chiếu giữa hai tài khoản. Admin cũng dùng thư viện của chính mình. |
| CSRF, origin và rate limit | PASS. HTTP origin khác, thiếu CSRF, Host ngoài allowlist, Fetch Metadata chéo nguồn và login vượt ngưỡng bị chặn. Forwarded IP không đổi giới hạn. |
| Quota và queue | PASS. Chạy đồng thời hai upload sát quota, hai lượt lưu cùng bản phối và nhiều lần gửi AI. Hàng đợi giữ 1 active, 3 queued/owner và giới hạn toàn server. |
| Browser Edge | PASS hai context độc lập, hai tab cùng cookie, chuyển tài khoản, ẩn dữ liệu cũ, hai job CPU, PCM, bản phối và Game. |
| Persistence và backup | PASS. Restart giữ dữ liệu và phiên còn hiệu lực. User export không chứa registry. Backup v5 phục hồi sang vị trí mới và yêu cầu đăng nhập lại. Migrate v4 dùng owner chỉ định. |
| Hồi quy cũ | PASS Windows 216/216 hồi quy, 5/5 E2E Phase 10–11, 4 technical và 6 system AI, launcher và portable nguyên bản. Linux Native v4 cùng Edge→WSL v4 đạt. |
| Docker/HTTPS/proxy public | UNKNOWN. Host thiếu Docker Engine. Phase 14 dùng HTTP loopback cho nghiệm thu. |
| Chất lượng nghiên cứu 09B | Hai gate `frozen-quality` và `quality-cases` giữ trạng thái FAIL đã chấp nhận từ Phase 12. |

Ba unit test mới và ba luồng nghiệm thu chính cho Linux offline, Edge đa người dùng và Edge quản trị đã đạt. Các ca đọc trực tiếp gồm `/api/library/songs/:hash`, `/api/library/assets/:hash` với Range, sửa/xóa theo hash, gắn arrangement vào parent của người khác, `/api/sessions/:id`, nguồn audio trái owner, job ID, tải MIDI/report, retry, save và cancel. B upload cùng một MP3 với A và nhận job/cache riêng. [Linux offline và owner isolation](tests/phase14-offline-final.json) · [Edge hai tài khoản](tests/phase14-browser-verified.json) · [Admin CLI và dashboard](tests/phase14-admin.json) · [Hồ sơ](tests/phase14-profile.png) · [Dashboard](tests/phase14-admin.png)

### Số đo trên laptop

- Hash Argon2id trung vị khoảng 94 ms qua 7 lượt, tăng peak RSS khoảng 64,3 MiB trong tiến trình đo. Ba lượt login API trong phép đo offline cuối khoảng 85–92 ms. Hai login đồng thời trong phép đo riêng khoảng 105 ms.
- API thống kê trung bình 1,66 ms qua 20 lượt trong WSL. Hai clip 180 giây có thời gian chờ queue xấp xỉ 70 ms và 4,02 giây, với polling 75 ms. Lần đo dùng tối đa một worker. Backend đạt khoảng 57,6 MiB, worker 238,4 MiB RSS, dữ liệu đã lưu 60,8 MiB. Mỗi clip dùng khoảng 5,3–5,5 giây CPU.
- Edge đo PCM khách và PCM lúc hai tài khoản có AI active/queued khoảng 0,00631. Preview AI khoảng 0,000328. Hai clip 180 giây xử lý lần lượt trong tổng 8,38 giây kể từ submit. Không có lỗi trang hay request Internet trong phép đo Edge.
- Luồng native offline chạy trong network namespace chỉ có loopback. Các số đo dùng workload nhỏ. [Argon2](tests/phase14-argon2.json) · [Native](tests/phase14-offline-final.json) · [Queue](tests/phase14-queue.json) · [Edge](tests/phase14-browser-verified.json)

## Bảo toàn, Git và rollback

Source đã sao lưu tại `C:/work/AI-Piano-Studio-before-phase14-20261201-101538.zip`. Snapshot SQLite/media Windows và snapshot WSL v4 lưu riêng, không đưa vào test. ZIP Windows Stable 1.0.0 giữ SHA-256 `65ca8f6e9682c85c1b8118572879b330029f1286717d6027189ba8201d829066`. Dist nguồn phục vụ Phase 13 giữ riêng với bản preview build tại `.release-build/phase14-work`. [Backup Windows và source](tests/phase14-backup.json) · [Backup Linux](tests/phase14-linux-backup.json) · [Portable](tests/phase14-windows-portable.json) · [Đối chiếu checksum và dist](tests/phase14-preservation.json)

Git local được khởi tạo và gắn tag `phase13-checkpoint` tại `41f78c8c58aa4c5093e390e65e615ab2ac0d4c07`. Venv, node_modules, model cache, DB/media, backup, release và cấu hình local được loại khỏi checkpoint. Dừng đúng server-auth trước khi rollback. Giữ lại thư mục v5, phục hồi checkout/dist tương ứng và dùng đúng thư mục v4 để chạy server-local hoặc Standalone. [Checkpoint](tests/phase14-checkpoint.txt) · [Các thao tác offline và khôi phục](ADMIN_GUIDE.md)

## Các nhóm tệp thay đổi

| Phần | Tệp |
|---|---|
| Account và phân quyền | `backend/studio/accounts.py`, `auth_app.py`, `auth_ops.py`, `app.py`, `history.py`. |
| Dữ liệu và job | `backend/studio/storage.py`, `library.py`, `downloads.py`, `transcription.py`, `ai_runtime.py`. |
| UI | `frontend/src/AccountStudio.tsx`, `account.css`, `studioFetch.ts`, `App.tsx`, `main.tsx` và các module API, thư viện, AI, lịch sử, cài đặt. |
| Runtime và CLI | `backend/studio/server.py`, `scripts/auth_admin.sh`, `scripts/bootstrap_linux.sh`, `scripts/linux_server.sh`, `vendor/requirements-auth-linux.lock`, `.gitignore`, `.gitattributes`. |
| Kiểm thử | `tests/phase14_native.py`, `phase14_browser.py`, `phase14_admin_browser.py`, `phase14_cli_fixture.py`, `phase14_queue.py`, `test_auth_boundaries.py` và evidence tiền tố `phase14-`. |
| Bàn giao | Bốn tài liệu Phase 14, README, ROADMAP, PROGRESS, ARCHITECTURE, SERVER_READINESS, DEPLOYMENT_PLAN và TEST_REPORT. |

Phase 15 cần nghiệm thu Engine/volume, TLS với Secure cookie, proxy/Host policy, drill backup, giám sát và vận hành trước khi mở public. [Checklist bảo mật](SECURITY_ARCHITECTURE.md) · [Docker](DOCKER_DEPLOYMENT.md)
