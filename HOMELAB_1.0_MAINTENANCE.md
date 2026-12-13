# Bảo trì Home Lab 1.0

Kết quả chạy trên laptop ngày 02/12 nằm trong [biên bản bảo trì](HOMELAB_MAINTENANCE_2026-12-02.md). Các thời gian gián đoạn bên dưới là ước tính cho từng dịch vụ.

## Cửa sổ 1 · TLS riêng và backup Piano Docker

Chờ chủ dự án duyệt trước khi thay leaf hoặc dừng một listener. Chạy từng dòng trong kế hoạch, đợi health qua TLS và kiểm dashboard trước khi chuyển sang dịch vụ kế tiếp. Nên gộp backup Piano Docker vào lượt bảo trì 9448. Portainer, staging, private preview và public dev có vòng đời riêng.

| Listener | Cách áp dụng | Gián đoạn dự kiến |
|---|---|---|
| 9446 Portainer | Thay đúng cặp `localhost.pem/key` trong `management-tls`. Recreate riêng service `portainer` để Docker bind lại inode mới. | 10–45 giây |
| 9448 Piano Docker | Dừng stack Piano nếu gộp backup. Sao lưu qua v5. Thay cặp `localhost.pem/key` trong `piano-leaf`, owner UID/GID 10001 và mode 0600. Recreate proxy để đọc leaf mới. | 10–45 giây cho TLS riêng hoặc 1–3 phút khi gộp backup |
| 9443 HTTPS staging | Dừng quy trình đúng phiên native bằng wrapper `scripts/https_staging.sh` trong worktree đang phục vụ. Thay cặp `localhost.pem/key` trong `tls` rồi start cùng cấu hình. | 15–60 giây |
| 9445 Private preview | Wrapper `scripts/private_server.sh` trong worktree đang phục vụ, cùng `PIANO_TLS_ORIGIN`, data, bind và port. Dừng, thay `private.pem/key` trong `tls-lan`, rồi start lại. | 15–60 giây |

`python3 -IB deploy/homelab/scripts/tls_maintenance.py inventory` ghi chi tiết leaf live qua handshake xác minh. `stage` tạo một thư mục Linux riêng trong `~/.local/share/piano-homelab-tls-maintenance/`. Dùng thư mục in từ kết quả mới nhất. Trước cutover, đọc lại fingerprint live, so với evidence, rồi kiểm leaf dự tuyển chưa hết hạn, đúng chain/SAN và key. Giữ nguyên token IPC. Sao lưu cặp leaf cũ trong thư mục mode 0700, file mode 0600. Copy cặp staged về thư mục TLS đang dùng, theo đúng ownership cũ. Dùng file tạm cùng thư mục và rename từng file khi listener đã dừng hoặc trước khi recreate Docker. Archive rollback chứa private key nên lưu trong state Linux riêng.

Chạy Compose từ repo với env-file đã được `lab.sh` dùng. Các lệnh dưới đây thực thi cutover nên chỉ dùng sau duyệt.

```bash
state="$HOME/.local/share/ai-piano-studio-phase15c1"
sudo docker --context default compose --env-file "$state/management.env" \
  -f deploy/homelab/management/compose.yaml up -d --no-deps --force-recreate portainer
bash deploy/homelab/scripts/lab.sh management-start

# Trong lượt 9448 đã duyệt, kiểm queue và bundle trước khi dừng.
bash deploy/homelab/scripts/lab.sh piano-stop
bash deploy/homelab/scripts/home_lab.sh backup-piano
# Thay cặp leaf khi proxy đã dừng. Khởi động backend trước proxy.
sudo docker --context default compose --env-file "$state/piano.env" \
  -f compose.yaml -f compose.https.yaml -f deploy/homelab/piano/compose.override.yaml up -d --wait --no-build studio
sudo docker --context default compose --env-file "$state/piano.env" \
  -f compose.yaml -f compose.https.yaml -f deploy/homelab/piano/compose.override.yaml up -d --no-deps --force-recreate --no-build proxy
bash deploy/homelab/scripts/lab.sh piano-start
```

Hai phiên native hiện chạy từ `.release-build/phase15a-work` và `.release-build/phase15b-work`. Private preview dùng `PIANO_TLS_ORIGIN=https://192.0.2.249:9444`, `PIANO_PRIVATE_BIND=127.0.0.1`, `PIANO_PRIVATE_PORT=9445`, `PIANO_TLS_BUNDLE=$HOME/.local/share/ai-piano-studio-phase15b/tls-lan` và `PIANO_STUDIO_DATA=$HOME/.local/share/ai-piano-studio-phase15b/data`. Giữ exact origin khi kiểm thử qua relay. Recheck thông số nếu runtime thay đổi giữa cửa sổ lập kế hoạch và thực thi.

Sau từng lượt, chạy kiểm kê TLS, xác minh fingerprint staging đã lên listener, kiểm health HTTPS qua CA đúng, thử endpoint xác thực của đúng dịch vụ và đăng nhập với tài khoản hiện có do owner nhập local. Kiểm Kuma nhận heartbeat mới. Nếu fail trước khi leaf cũ hết hạn, cài lại cặp cũ với đúng quyền rồi recreate/restart riêng dịch vụ đó. Kiểm health lần nữa và dừng chuỗi để chẩn đoán. Khi cả bốn dịch vụ đã đạt, đợi lượt poll TLS tiếp theo (tối đa khoảng 5 phút) hoặc reload probe để xác nhận Up thật.

Bốn CA hiện tại hết hạn ngày 31/12/2026. Leaf đã staged dùng 27 ngày và hết hạn ngày 28/12, có đệm hơn hai ngày trước hạn CA. Đây là cách gia hạn với trust hiện hành. [Evidence](tests/phase15c4-closeout-tls.json)

### Kế hoạch CA dài hạn chờ duyệt

Đề xuất CA nội bộ 5 năm, leaf 90 ngày với key riêng cho từng dịch vụ. Giữ khóa CA mã hóa, lưu riêng ngoại tuyến. Lên lịch rà soát leaf mỗi 60 ngày và giữ cảnh báo 14 ngày hiện tại. Rà soát CA trước hạn 6 tháng. Với CA thử nghiệm hiện hành, nên chuẩn bị chuyển trust trước 14/12/2026.

1. Sau khi duyệt, tạo CA trong môi trường cô lập và ghi fingerprint SHA-256. Ký bốn leaf đã kiểm chính xác DNS/IP SAN và lịch hết hạn.
2. Xác minh fingerprint theo kênh đã thống nhất. Thêm CA mới cạnh CA hiện hành vào đúng hồ sơ hoặc trust bundle của operator và của probe, rồi kiểm trên dịch vụ thử.
3. Chuyển một listener mỗi lượt. Xác minh chain, SAN, fingerprint, health, đăng nhập và Kuma. Trong thời gian chồng lấp, rollback bằng cặp leaf cũ còn hiệu lực và trust hiện hành.
4. Khi bốn listener và các client đã đạt, bỏ trust cũ trong cửa sổ riêng. Ghi nơi lưu khóa, ngày hết hạn và người phụ trách theo dõi.

Với leaf 90 ngày, operator có thể chuẩn bị CSR và key riêng từng dịch vụ vào ngày 60, ký theo lô trên máy ngoại tuyến và chuyển về host chỉ leaf đã ký cùng chain công khai. Kiểm SAN, EKU serverAuth, fingerprint, thời hạn và khớp key trước cửa sổ triển khai. Giữ cảnh báo Kuma ở 14 ngày, đặt lịch rà soát khi còn 30 ngày để có thời gian ký lại. Khóa CA mã hóa và bản sao phục hồi nằm trên thiết bị ngoại tuyến riêng. Việc kiểm hạn, sinh CSR và kiểm leaf có thể tự động hóa trên host. Việc ký vẫn cần operator mở khóa CA ngoại tuyến. Phương án này dùng OpenSSL hiện có và bốn listener hiện hành. Chủ dự án duyệt fingerprint, nơi lưu khóa, phạm vi client tin CA và cửa sổ chuyển trust trước khi tạo hoặc triển khai CA mới.

### Chuẩn bị trước 14/12/2026

Ngày 03/12, bốn leaf live qua kiểm chain và SAN, hết hạn **28/12/2026 lúc 21:28:26 giờ Việt Nam**. Root tương ứng hết hạn 31/12/2026 lúc **16:20:35** (Portainer, Piano Docker), **11:10:41** (staging) và **11:38:59** (private preview). Root có thể trùng tên issuer. Dùng fingerprint riêng theo từng listener. [Kiểm kê live và fingerprint](tests/phase161-ca-inventory.json)

Bốn CSR từ 02/12 đã kiểm lại chữ ký, SAN, khóa khớp và quyền lưu thư mục 0700, key 0600. Host lưu key leaf trong state Linux. Chỉ chuyển CSR và hash sang máy ký khi đã chọn thiết bị. Diễn tập QA đã ký bốn leaf 90 ngày bằng CA tạm, kiểm trust chồng lấp với CA hiện hành và handshake loopback. Trust sai hoặc fingerprint sai đều bị từ chối. [Đường dẫn CSR và SHA-256](tests/phase161-ca-csr.json)

| Mốc đề xuất (UTC+7) | Việc còn lại | Điều kiện |
| --- | --- | --- |
| Đến 10/12 | Chọn nơi cất khóa CA ngoại tuyến, nơi giữ bản phục hồi mã hóa và phạm vi trust từng client | Laptop hiện chỉ thấy hai ổ NVMe nội bộ. Cần chủ dự án chọn thiết bị và phê duyệt phạm vi. |
| 11–12/12 | Tạo CA nội bộ 5 năm trên thiết bị ký đã duyệt. Ký bốn CSR với leaf 90 ngày, đối chiếu fingerprint qua kênh riêng và kiểm CA, SAN, serverAuth, expiry và cặp key trên staging | Chủ dự án duyệt chính sách và nơi lưu khóa. Giữ CA cũ trong giai đoạn kiểm trust chồng lấp. |
| 13/12 | Chốt cửa sổ áp trust và bốn lượt chuyển riêng, rollback theo từng listener. Chốt kết quả QA rồi mới triển khai | Cần chủ dự án duyệt thay trust và downtime. Giữ ngưỡng cảnh báo Kuma 14 ngày. |

CA, leaf và trust store production chưa đổi trong lần chuẩn bị này. Quick Tunnel dùng HTTPS công khai độc lập với bốn listener trên. Sau khi chuyển, lên lịch chuẩn bị lô CSR tiếp theo khi leaf còn 30 ngày và rà hạn root trước sáu tháng.

### Cửa sổ gộp sau Phase 16.1

Chuẩn bị bản dựng Studio, bộ leaf đã ký và QA TLS trước giờ cắt dịch vụ. Bắt đầu khi chủ dự án duyệt giờ, phạm vi trust và việc mở lại Quick Tunnel. USB/SSD hoặc máy ký ngoại tuyến phải sẵn sàng để giữ khóa CA mã hóa. Chỉ chuyển CSR, leaf đã ký và CA công khai giữa host và máy ký.

1. Ghi trạng thái Control Center, URL và heartbeat Kuma. Kiểm queue AI, dung lượng và đăng nhập bằng hai tài khoản đã cấp. Chụp image ID Dev và bảo lưu các cặp leaf/trust cũ để rollback.
2. Đóng riêng Dev, chạy unit backup v5 hiện hành. Đối chiếu ciphertext, SHA-256 và receipt restore. Đối chiếu số tài khoản, bài cá nhân, bài AI Creator và mục cộng đồng giữa dữ liệu nguội và volume restore riêng. Sau đó đưa bản Studio đã kiểm vào phiên mới qua security gate nếu đã được duyệt. Lấy URL mới từ receipt.
3. Xác minh bind mount live trước khi đưa leaf lên. Portainer và Piano Docker có thể dùng snapshot root tại `/opt/totet-homelab/management-tls` và `/opt/totet-homelab/piano-tls`. Cập nhật đúng bundle của runtime, trust của probe root và trust của Control Center theo phạm vi đã duyệt. Giữ trust cũ trong thời gian chuyển. Chuyển từng listener, xác minh fingerprint, SAN, HTTPS, xác thực và heartbeat trước lượt tiếp theo. Nếu lỗi, rollback riêng lượt đó.
4. Kết thúc bằng kiểm tra đăng nhập và thư viện qua Cloudflare, Control Center, trạng thái backup, monitor TLS và hostname trong heartbeat thật. Ghi lại ngày cấp và hạn của leaf mới, cảnh báo 14 ngày của Kuma, mốc chuẩn bị CSR khi còn 30 ngày và mốc rà root trước sáu tháng.

## Cửa sổ 2 · Backup Dev

Kiểm queue AI và file dung lượng lần nữa ngay trước mỗi backup. Khi owner duyệt, Pause monitor public trên Kuma, đóng ingress bằng `sudo python3 deploy/homelab/dev/dev.py stop`, kiểm trạng thái rồi chạy `bash deploy/homelab/scripts/home_lab.sh backup-dev`. Lượt capture ước tính 1–3 phút. URL Quick Tunnel cũ sẽ mất khi đóng. Mở phiên mới qua `dev.py enable-public` và xác nhận tại terminal, đợi security gate và health 200, kiểm auth/tenant và Resume monitor. Thông báo URL mới qua kênh do owner chọn.

Hai lệnh `backup-piano` và `backup-dev` dùng cơ chế v5, mã hóa GPG AES-256, checksum cho ciphertext, giải mã khớp byte, restore sang Docker volume mới bằng image đúng profile, kiểm SQLite và xác nhận sessions trống. Chỉ xuất receipt `.verified` sau khi hoàn tất. Trong trường hợp lỗi mã hóa/restore, giữ ZIP nguồn mode 0600 trong state Ubuntu riêng để thử lại. Khởi động lại Piano hoặc áp dụng quy trình mở demo theo phê duyệt rồi xử lý lỗi backup. Lưu archive dưới `/var/lib/piano-home-backups/{piano,dev}` và khóa trong `/var/lib/piano-home-backups/keys`. Chép ciphertext và checksum sang ổ USB/SSD độc lập khi chủ dự án chọn thiết bị. Bảo quản khóa ở vị trí riêng và kiểm lại checksum trên thiết bị nhận. [Runbook backup](HOMELAB_BACKUP_RUNBOOK.md)
