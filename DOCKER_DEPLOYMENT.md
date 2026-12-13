# AI Piano Studio · Docker Linux amd64


**Home Lab Phase 15C.1:** Docker Engine 29.10.1 và Compose 5.8.1 đã được nghiệm thu trên Ubuntu 24.04 WSL2. Studio production chạy qua proxy tại `https://localhost:9448`; Portainer chạy local tại `https://localhost:9446`. Kết quả và các lệnh mới nằm trong tài liệu Home Lab. Các đoạn mô tả thiếu Engine bên dưới ghi trạng thái trước Phase 15C.1. [Bàn giao](PHASE15C1_DOCKER_PORTAINER_HANDOFF.md) · [Vận hành](HOMELAB_OPERATIONS.md)

Dockerfile và Compose dành cho Linux amd64. Máy nghiệm thu hiện thiếu Docker Engine, Docker socket và Compose plugin. Kiểm tra tĩnh cấu hình với Compose CLI chạy riêng và rà soát cấu trúc image. Build, healthcheck container, WSL/Docker port forwarding, đo tài nguyên container và volume qua recreate còn **UNKNOWN**. Cần Docker Engine từ v28 và Compose plugin từ 2.24.4, được chủ dự án cho phép thiết lập, để chạy nghiệm thu. Docker ghi nhận các bản Engine cũ hơn v28 từng cho truy cập cổng localhost từ cùng phân đoạn mạng. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/) · [Compose services](https://docs.docker.com/reference/compose-file/services/)

## Cấu trúc

Node build React/Vite và production MIDI validator. Image Python chạy bằng UID/GID 10001, cài wheel Linux khóa hash và tải một lần model từ nguồn đã ghim khi build. Base image Node và Python được ghim theo digest amd64 từ registry chính thức. Code và model read-only, SQLite và media dùng `studio_data`. Compose đặt init, SIGTERM/grace 45 giây, log xoay vòng và healthcheck bằng SQLite thực. Mặc định container có 2 CPU và 1.536 MiB RAM. Trong container, worker có giới hạn địa chỉ ảo riêng và app dùng một Uvicorn process.

```bash
docker version
docker compose version
cp -n .env.example .env
docker compose -p piano-studio-server-local -f compose.yaml config
bash scripts/compose_server.sh build
bash scripts/compose_server.sh start
bash scripts/compose_server.sh status
bash scripts/compose_server.sh logs
```

Compose publish trên loopback của Docker host ở `127.0.0.1:8766` theo cấu hình. Chọn `PIANO_HOST_PORT` khác nếu native đang chạy. `PIANO_DOCKER_VOLUME` chọn named volume với tên riêng cho lần thử. Tệp cấu hình không có secret. Trong gói, worker có sẵn model sau khi build và inference dùng CPU.

## Proxy tùy chọn

Đặt `PIANO_USE_PROXY=1` cho tất cả lệnh wrapper, dùng `compose.proxy.yaml` để chuyển publish sang Caddy. Backend chỉ lưu thông nội bộ. Caddy phục vụ cùng origin ở root, giới hạn body import/restore, đặt timeout và yêu cầu API không cache. FastAPI xác thực Host/Origin/Fetch Metadata và bỏ qua forwarded headers. Cấu hình này phục vụ profile server-local qua HTTP loopback. Profile xác thực dùng override HTTPS riêng bên dưới. [Caddy request body](https://caddyserver.com/docs/caddyfile/directives/request_body) · [Caddy global options](https://caddyserver.com/docs/caddyfile/options)

## Nghiệm thu khi có Engine

1. Build image và start với volume/thư mục dữ liệu thử riêng. Kiểm `docker compose ps`, health HTTP và địa chỉ bind từ Ubuntu lẫn Windows.
2. Mở Studio, kiểm PCM, chuyển WAV/MP3 và lưu kết quả, thêm bài MIDI và Game. Đo cold start, image size, cgroup, RAM idle/active và thời gian xử lý clip 30/180 giây.
3. `bash scripts/compose_server.sh restart` rồi kiểm byte và SHA. Recreate bằng `docker compose -p piano-studio-server-local -f compose.yaml up -d --force-recreate --wait` với cùng named volume, rồi kiểm dữ liệu lần nữa.
4. Backup bằng UI để kèm preferences hoặc `bash scripts/compose_server.sh backup ui-test.zip`. Dừng project, chọn named volume khác qua `PIANO_DOCKER_VOLUME`, start, gọi `bash scripts/compose_server.sh restore ui-test.zip` rồi restart. So SQLite, MIDI SHA và lịch sử với nguồn.
5. Kiểm offline sau build trong môi trường thử có mạng cô lập. Dùng `bash scripts/compose_server.sh stop` để kết thúc và giữ volume. [Vận hành native](SERVER_OPERATIONS.md)


## Profile multi-user HTTPS staging

Dùng bundle trên filesystem Linux riêng tư. UID 10001 cần quyền truy cập file leaf certificate, leaf key và proxy token. Giữ CA private key trong kho riêng của operator. Hai service dùng chung named volume socket, chỉ Studio có volume dữ liệu. Caddy publish `127.0.0.1:9443`. URL phía client và Host được backend kiểm là `https://localhost:9443`.

```bash
cp -n deploy/https.env.example "$HOME/piano-https.env"
# Chỉnh PIANO_TLS_BUNDLE_PATH thành đường dẫn Linux của bundle đã chuẩn bị.
docker compose --env-file "$HOME/piano-https.env" -f compose.yaml -f compose.https.yaml config --quiet
docker compose --env-file "$HOME/piano-https.env" -f compose.yaml -f compose.https.yaml build
docker compose --env-file "$HOME/piano-https.env" -f compose.yaml -f compose.https.yaml up -d --wait
# Xác minh trên host bằng CA riêng
curl --noproxy localhost --cacert /path/to/ca.pem https://localhost:9443/api/health
```

Dùng cùng hai file Compose với `ps`, `logs`, `stop` hoặc `up -d --force-recreate --wait`. Vòng đời TLS Compose cần kiểm tra quyền socket của volume, container healthcheck, CA, Argon2, cache owner, audio 180 giây và dữ liệu sau restart/recreate. Dùng volume dùng thử độc lập và giữ volume khi kết thúc. [Backup v5](DISASTER_RECOVERY.md)

## Cài Engine trên Ubuntu WSL2 sau phê duyệt

1. Kiểm distro Ubuntu 24.04 amd64 dùng WSL2, khả năng chạy init/systemd và xung đột với Docker Desktop tích hợp. Nếu cần thay đổi WSL, chốt phạm vi với operator trước.
2. Làm bước **Install using the apt repository** của Docker, gồm thiết lập keyring và apt source Docker theo Ubuntu codename. Sau khi `sudo apt update`, chọn Docker Engine v28 trở lên và Compose plugin có hỗ trợ `!reset`. Cài `docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin` bằng apt. [Hướng dẫn Docker Engine cho Ubuntu](https://docs.docker.com/engine/install/ubuntu/) · [Compose merge](https://docs.docker.com/reference/compose-file/merge/)
3. Dùng `sudo docker version`, `sudo docker compose version` và smoke `sudo docker run --rm hello-world` trên host đã duyệt. Việc cho phép dùng Docker qua nhóm `docker` là quyết định quản trị riêng. Xác minh cổng loopback từ Ubuntu lẫn Windows trước khi thử ứng dụng.
4. Xác minh cấu hình hợp nhất rồi chạy nghiệm thu từng override độc lập. Chụp log, health và SHA của dữ liệu thử sau rebuild/recreate. Chỉ cập nhật Docker runtime thành PASS sau khi có các kết quả đó.
