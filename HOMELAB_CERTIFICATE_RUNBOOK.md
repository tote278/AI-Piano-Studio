# Gia hạn chứng chỉ TLS Home Lab

Chạy trong Ubuntu-24.04 từ repository bằng tài khoản operator. Bốn tên service hợp lệ là `portainer`, `piano`, `staging`, `preview`. Ghi lại SHA-256 qua kênh của người ký. Khóa CA chỉ sử dụng tại thiết bị ký ngoại tuyến.

```bash
tls=deploy/homelab/scripts/tls_maintenance.py
python3 -IB "$tls" inventory
python3 -IB "$tls" status
python3 -IB "$tls" plan
python3 -IB "$tls" csr --service piano
```

`plan` tính mốc 30 ngày trước hạn. `csr` tạo thư mục Linux 0700 mới và key riêng mode 0600. Ghi lại đường dẫn. Chỉ chuyển CSR ra máy ký. Kiểm SAN từ bảng dưới ngay tại máy ký. Người ký tự lập file extension từ chính sách đã duyệt, kiểm chữ ký CSR và xác minh public key sau ký.

| Service | SAN duy nhất | Tên file trả về | Đường vào |
|---|---|---|---|
| portainer | DNS:localhost | localhost.pem | 9446 |
| piano | DNS:localhost | localhost.pem | 9448 |
| staging | DNS:localhost | localhost.pem | 9443 |
| preview | IP:192.0.2.249 | private.pem | relay 9445, origin https://192.0.2.249:9444 |

### Ký ngoại tuyến sau khi có thiết bị

Trên máy ký ngoại tuyến, trong thư mục mới của thiết bị đã chọn, đặt `umask 077`. Chỉ tạo root một lần sau duyệt. OpenSSL hỏi passphrase trực tiếp qua terminal. Giữ bản khôi phục khóa mã hóa ngoại tuyến và thông tin mở khóa ở vị trí riêng. Kiểm ngày thực tế sau khi cấp. Ví dụ bên dưới dùng 1.826 ngày cho chu kỳ năm năm bắt đầu tháng 12/2026.

```bash
umask 077
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 -aes-256-cbc -out root.key
openssl req -x509 -new -sha384 -key root.key -days 1826 -subj '/CN=TOTET Home Lab Private CA' -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' -addext 'keyUsage=critical,keyCertSign,cRLSign' -out root.pem
openssl x509 -in root.pem -noout -dates -fingerprint -sha256
```

Mỗi lần ký, dùng thư mục riêng cho từng service để giữ đúng cặp file. Ví dụ cho Piano, tự tạo `approved.ext` gồm bốn dòng `subjectAltName=DNS:localhost`, `basicConstraints=critical,CA:FALSE`, `extendedKeyUsage=serverAuth` và `keyUsage=critical,digitalSignature`. Với preview thay đúng SAN IP. Kiểm hết hạn CA đủ bao trọn 90 ngày. Chuyển leaf, cert CA công khai và fingerprint đã xác minh về host.

```bash
openssl req -in localhost.csr -noout -verify -text
openssl x509 -req -in localhost.csr -CA root.pem -CAkey root.key -days 90 -sha256 -set_serial "0x$(openssl rand -hex 16)" -extfile approved.ext -out localhost.pem
openssl x509 -in localhost.pem -noout -dates -ext subjectAltName -fingerprint -sha256
```

### Trust và triển khai có kiểm soát

1. Đặt leaf đã ký bên cạnh key trong đúng thư mục CSR. Gán `pair`, `public_ca`, `service`, `pin` bằng đường dẫn và SHA-256 thực. Chạy `python3 -IB "$tls" verify --service "$service" --pair "$pair" --ca "$public_ca" --fingerprint "$pin"`. Kiểm QA trên listener loopback riêng với trust ứng viên, đúng hostname, không dùng cờ bỏ kiểm TLS.
2. Chỉ sau khi duyệt chuyển trust, sao lưu các bundle công khai cũ và thêm root mới cạnh CA cũ tại cả file trust của probe dưới `.release-build` và file `ca.pem` trong bundle của service (Piano là `piano-tls`). Xem mapping `SERVICES` trong script. Đối chiếu fingerprint trước và sau. Nhập public root vào đúng profile trình duyệt được duyệt. Chạy `bash deploy/homelab/scripts/home_lab.sh reload-probe` để nạp các bundle. Kiểm dịch vụ với leaf cũ.
3. Chọn cửa sổ vắng người dùng, kiểm queue và xác nhận tại terminal. Chạy một service mỗi lượt. `python3 -IB "$tls" deploy --service "$service" --pair "$pair" --fingerprint "$pin"`. Công cụ lưu cặp cũ dưới state Linux 0700, in thư mục rollback và pin trước khi dừng riêng listener. Với 9448 chỉ proxy được recreate. Công cụ so pin live, CA/SAN, health và guest 401 rồi khôi phục cặp cũ nếu thao tác lỗi.
4. Sau từng lượt kiểm login bằng tài khoản đã cấp, endpoint cần auth, PCM của Piano và heartbeat mới của đúng monitor trong Kuma. Nếu các phép kiểm bổ sung lỗi, dùng `python3 -IB "$tls" rollback --service "$service" --pair "$old_pair" --fingerprint "$old_pin"`. Giữ trust chồng lấp đến khi tất cả client được kiểm. Dọn CA cũ ở cửa sổ được duyệt riêng. Gỡ khỏi các bundle đúng phạm vi, reload probe và kiểm lại.
5. Đặt lịch kiểm `plan` khi leaf còn 30 ngày. Monitor cảnh báo 14 ngày. Việc tạo CSR và kiểm cert dùng host. Việc ký cần người giữ khóa ngoại tuyến. Dùng `stage` cũ chỉ trong quy trình CA thử nghiệm một root còn hợp lệ.

### Export bản backup đã nghiệm thu

`sudo python3 -IB deploy/homelab/scripts/export_verified_backups.py` kiểm bốn ciphertext theo evidence đã nghiệm thu, checksum và receipt tương ứng của Piano/Dev. Công cụ chọn đúng bốn archive của đợt này. Khi có đợt backup mới, đối chiếu lại danh sách archive đã restore trước khi xuất. Sau khi chủ dự án **chọn ổ USB/SSD**, thêm `--usb-drive E` với đúng ký tự ổ. Công cụ đối chiếu Windows BusType và mount WSL, tạo thư mục mới, đọc lại bản đích, ghi manifest và SHA256SUMS. Chỉ mang ciphertext cùng checksum và manifest. Khóa giải mã nằm riêng. Tháo an toàn, cắm lại và chạy `sha256sum -c SHA256SUMS` trong thư mục đích để kiểm lại sau tháo lắp.

