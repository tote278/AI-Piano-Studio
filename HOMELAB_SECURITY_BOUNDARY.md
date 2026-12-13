# Ranh giới bảo mật Home Lab

| Đường | Giới hạn |
|---|---|
| Portainer local | Windows/WSL loopback TCP 9446 vào Portainer HTTPS. Docker Unix socket chỉ mount ở management. Portainer có quyền tương đương quản trị Docker host. |
| Bridge | Dự kiến spin-up theo yêu cầu, WSL loopback 9456 với Host cố định và Origin chính xác. Caddy bỏ danh tính Tailscale và forwarded headers không dùng, đặt forwarded host/proto từ cấu hình. Upstream TLS xác minh CA riêng và hostname localhost. |
| Serve | Dự kiến Windows Tailscale TCP 10446. Chính sách phải thông qua cả test allow/deny trước khi activate. Portainer vẫn đòi login vì danh tính mạng chỉ kiểm soát reachability. |
| Piano Studio | App Docker 9448 và preview native có endpoint/volume riêng. Cloudflare demo dự kiến route tới Caddy của dev riêng. |
| SSH, Docker API và public | Docker Unix socket. TCP 2375/2376 và 22 không quan sát thấy listener ở các phép kiểm. Funnel/public và SSH chưa triển khai. |

## Điểm duyệt policy

**Quan sát thực tế.** Windows tự báo MagicDNS bật, Serve/Funnel trống và chưa báo chứng chỉ HTTPS. Policy logic có hiệu lực của tailnet gồm ACL cũ và Grants, cộng gộp mọi rule cho phép. CLI trạng thái chỉ xác nhận nút và tính năng cục bộ. Policy nguồn vẫn cần đọc trong admin console. [Grants explained](https://tailscale.com/docs/features/access-control/grants/grants-explained)

**Tập thay đổi dự kiến.** Đích là node Windows `100.127.160.69` và `fd7a:115c:a1e0::33a:a046`, dịch vụ `tcp:10446`. Nguồn sẽ là đúng thiết bị do chủ dự án xác nhận. Đây là cấu trúc review, chưa phải diff policy có thể áp dụng:

```jsonc
// Một phần tử trong grants. Dùng IP đầu cuối đã xác nhận của thiết bị quản trị.
{
  "src": ["<approved-device-tailnet-address>"],
  "dst": ["100.127.160.69", "fd7a:115c:a1e0::33a:a046"],
  "ip": ["tcp:10446"]
}
```

Nếu mọi nguồn hoặc dải địa chỉ trước đó đã được cấp tới các IP đó với port wildcard, không đưa Serve lên cho đến khi test deny ngoài danh sách đạt. Không thay nguyên cả policy. Diff cuối cần kèm các test giữ quyền Robotics từ bản trước, danh sách thiết bị, TCP đích và đoạn rollback đảo ngược đúng thay đổi.

## Bằng chứng local

Caddy thử thật với Portainer 2.45.4 qua upstream TLS. Host lạ trả 421, Origin lạ 403 và CA sai hoặc hostname TLS upstream sai khiến bridge trả 502. Endpoint quản trị chưa đăng nhập trả 401 qua bridge. WebSocket Upgrade 101 và stripping danh tính đã kiểm với fixture TLS độc lập. Windows loopback relay và hai lượt start/stop bridge PASS. Đánh giá phiên Portainer qua đường Serve thật vẫn cần thiết bị đã duyệt.
