# Ôn tập vấn đáp Điện toán đám mây

50 câu hỏi gắn với AI Piano Studio và TOTET Home Lab. Khi trả lời, nêu khái niệm, dẫn một ví dụ từ dự án rồi nói rõ giới hạn của ví dụ.

### 1. Điện toán đám mây là gì?

Theo NIST, đây là cách truy cập qua mạng theo nhu cầu tới một nhóm tài nguyên có thể cấu hình, cấp và thu hồi nhanh với ít công quản trị. Tài nguyên có thể là máy chủ, lưu trữ hoặc phần mềm. Người mở Studio qua 5G đang thấy một khía cạnh của mô hình này là sử dụng ứng dụng từ xa.

### 2. Năm đặc điểm của Cloud Computing là gì?

Đó là tự phục vụ theo nhu cầu, truy cập mạng rộng, gộp tài nguyên, co giãn nhanh và đo lường dịch vụ. Với Studio, có thể chỉ ra bằng chứng cho từng ý: tự đăng ký khi được mở, dùng 5G, chia sẻ CPU và quan sát quota. Chưa có cơ chế tăng hoặc giảm số máy tự động.

### 3. Dự án có phải nền tảng cloud hoàn chỉnh không?

Dự án minh họa cung cấp phần mềm qua Internet trên một host tự quản lý. Người dùng có thể đăng ký và dùng tài nguyên chung, nhưng không tự cấp VM; operator cũng chưa có autoscaling hay hạch toán sử dụng đầy đủ. Đánh giá theo từng đặc điểm NIST chính xác hơn việc phân loại dựa vào URL public.

### 4. IaaS, PaaS và SaaS khác nhau thế nào?

Khác ở lớp trách nhiệm được giao cho nhà cung cấp. Thuê EC2 thì khách quản OS và ứng dụng. Dùng App Engine thì nền tảng quản runtime. Dùng Google Docs thì người dùng thao tác trực tiếp với phần mềm. Học viên Studio có trải nghiệm gần SaaS, còn chủ laptop vẫn vận hành các tầng bên dưới.

### 5. Dự án thuộc mô hình triển khai nào?

Mô tả chính xác là máy chủ tự quản lý đặt tại chỗ, kết hợp dịch vụ ingress của Cloudflare. Mô hình private cloud theo NIST cần các đặc tính cloud và cách cấp tài nguyên cụ thể. Nối laptop tới Cloudflare chưa chứng minh kết hợp được hai hạ tầng cloud để gọi là hybrid cloud.

### 6. Cloudflare có phải máy chủ chạy ứng dụng không?

Cloudflare xử lý kết nối ở edge và chuyển lưu lượng qua connector. React được tải xuống client, FastAPI và Basic Pitch chạy trên laptop, SQLite cũng nằm tại đó. Nếu laptop tắt, edge có thể vẫn nhận kết nối nhưng không thể thực hiện job hay đọc thư viện hộ máy chủ.

### 7. Frontend là gì?

Đây là phần trình bày và tương tác trong trình duyệt. React quản lý component và trạng thái, Canvas vẽ nốt, Web Audio phát âm. Vite đóng gói source thành tài nguyên tĩnh. Máy chủ gửi các tệp đó xuống, còn việc chạy JavaScript xảy ra trên thiết bị của học viên.

### 8. Backend là gì?

Backend quản lý quy tắc và dữ liệu ở phía máy chủ: xác minh phiên, chọn owner, kiểm quota, mở database và xếp job. Studio dùng Python và FastAPI, Uvicorn tiếp nhận request. Ví dụ, ẩn một nút trên giao diện chưa đủ bảo vệ tài khoản khác; backend vẫn phải từ chối yêu cầu trái phép.

### 9. Frontend giao tiếp với backend thế nào?

Frontend dùng fetch gửi HTTP request cùng origin. Method cho biết hành động, path chỉ tài nguyên, cookie giúp xác định phiên. Backend trả JSON, tệp nhị phân hoặc mã lỗi. Khi lưu một bản, client đợi phản hồi để xác nhận kết quả; âm thanh của một phím có thể phát ngay tại client.

### 10. API và REST API là gì?

API là hợp đồng giữa các thành phần. REST tổ chức giao tiếp theo tài nguyên và ngữ nghĩa của HTTP. Trong Studio, GET /api/library/songs đọc danh sách của owner còn PATCH cập nhật thuộc tính bài. Một số endpoint như login là hành động cụ thể, nên “có JSON” tự nó chưa mô tả được phong cách thiết kế.

### 11. HTTP và HTTPS khác nhau thế nào?

HTTP định nghĩa request và response. HTTPS bảo vệ HTTP qua TLS để xác thực server và bảo vệ dữ liệu trên chặng truyền đó. Trong Studio, browser xác minh edge; connector có kênh mã hóa riêng và Caddy nói chuyện với backend qua Unix socket. Phải chỉ rõ đang phân tích chặng nào.

### 12. SQL là gì?

SQL là ngôn ngữ định nghĩa schema và làm việc với dữ liệu quan hệ. SELECT đọc, INSERT thêm, UPDATE sửa và DELETE xóa. SQLite là phần mềm thực hiện các lệnh đó. Chẳng hạn truy vấn COUNT trên sessions cho biết số bản ghi phiên, chưa chắc cho biết bao nhiêu người đang chơi đàn.

### 13. SQLite khác MySQL và PostgreSQL như thế nào?

SQLite là RDBMS nhúng, backend mở trực tiếp tệp. MySQL và PostgreSQL thường có server riêng, ứng dụng kết nối qua mạng hoặc socket. Cả ba dùng SQL. Cách triển khai khác nhau làm thay đổi việc backup, phân quyền, chi phí quản trị và khả năng phối hợp nhiều tiến trình ghi.

### 14. Vì sao chọn SQLite?

Một host và một backend khiến database nhúng dễ đóng gói và khôi phục. Tách DB nghiệp vụ theo owner thuận tiện cho cô lập và quản lý media. Đổi lại mỗi database có một writer tại một thời điểm. Khi có nhiều replica hoặc yêu cầu dự phòng đa máy, lựa chọn này cần được đánh giá lại.

### 15. Khóa chính và khóa ngoại là gì?

Khóa chính nhận diện duy nhất một hàng, như users.id. Khóa ngoại ràng buộc cột tham chiếu đến hàng tồn tại, như sessions.user_id trong registry. Unique trên username ngăn trùng tên theo chính sách lưu. Ánh xạ từ user đến tệp studio.sqlite3 riêng do backend quản lý; đó là liên kết logic giữa các kho.

### 16. CRUD là gì?

CRUD là tạo, đọc, cập nhật và xóa. Một bài thư viện có thể được tạo từ tuyển tập, đọc bằng GET, đánh dấu yêu thích qua PATCH, xóa bằng DELETE. Các thao tác nhìn giống nhau trên giao diện nhưng cần quyền, xử lý lỗi và giao dịch phù hợp ở phía server.

### 17. SQL injection là gì?

Lỗi xuất hiện khi input bị ghép vào cú pháp SQL làm thay đổi câu lệnh dự kiến. Query có placeholder chuyển giá trị riêng cho driver, ví dụ WHERE user_id=?. Biện pháp này bảo vệ ngữ nghĩa câu SQL. Chọn đúng database owner và phân quyền từng thao tác vẫn là công việc riêng của backend.

### 18. Mật khẩu được lưu như thế nào?

Khi đăng ký, backend dùng Argon2id với salt và tham số chi phí. Khi đăng nhập, nó kiểm mật khẩu bằng giá trị hash. Hệ thống không cần phục hồi mật khẩu rõ để so khớp. Khác với mật khẩu, archive backup cần có thể khôi phục nội dung nên được mã hóa bằng khóa thích hợp.

### 19. Authentication khác authorization thế nào?

Authentication xác minh người gọi là ai, ví dụ kiểm phiên hợp lệ. Authorization quyết định người ấy được thực hiện hành động nào. Một user đã đăng nhập có quyền mở thư viện riêng nhưng không vì thế được đọc kho người khác hoặc gọi API quản trị qua tunnel public.

### 20. Session và cookie là gì?

Session là trạng thái phiên được backend quản lý. Cookie là cách browser giữ và gửi token của phiên. Registry lưu hash token cùng thời hạn. Secure, HttpOnly và SameSite thu hẹp các cách token bị lộ hoặc gửi ngoài ngữ cảnh mong đợi. Khi thu hồi phiên, cookie cũ mất giá trị ở server.

### 21. Multi-tenancy là gì?

Nhiều người dùng chia sẻ cùng dịch vụ và phần cứng nhưng có ranh giới dữ liệu. Studio dùng chung backend và worker, còn mỗi owner có database và thư mục media riêng. Catalog cộng đồng nằm trong registry chung có luật duyệt và sao chép. Tách dữ liệu không đồng nghĩa mỗi người có một máy ảo.

### 22. Virtualization là gì?

Ảo hóa cho phép tạo môi trường hệ thống trên cùng phần cứng. Hypervisor quản lý tài nguyên để máy khách chạy kernel của mình. Trên laptop, Windows giữ vai trò host, Ubuntu chạy trong môi trường WSL2. Lớp này cho phép dùng công cụ và hành vi Linux cho phần server.

### 23. WSL2 hoạt động thế nào?

WSL2 chạy Linux kernel trong máy ảo nhẹ tích hợp với Windows. Distro Ubuntu cung cấp user space, systemd và Docker Engine trong dự án. Các lệnh từ Control Center được chuyển xuống WSL. Một lệnh tắt toàn WSL có thể ảnh hưởng dự án khác nên không phải thao tác tắt Home Lab mặc định.

### 24. VM và container khác nhau thế nào?

VM có kernel khách và hạ tầng phần cứng ảo. Container chạy tiến trình dùng chung kernel của host Linux, với namespace và cgroups để cô lập và giới hạn. Trong dự án, WSL2 cung cấp môi trường VM, bên trong đó nhiều container chạy trên cùng kernel Linux.

### 25. Docker image và container khác nhau thế nào?

Image là gói các tầng filesystem cùng cấu hình chạy. Container là một phiên được tạo từ image, có process, mount và mạng cụ thể. Có thể thay container Studio để đổi phiên bản mà vẫn gắn lại volume dữ liệu. Commit source, digest image và trạng thái container là ba định danh khác nhau.

### 26. Dockerfile dùng để làm gì?

Dockerfile mô tả cách build image tái lập. Dự án dùng Node để build frontend rồi copy dist vào runtime Python có dependency và model CPU. USER chọn UID 10001, CMD gọi server, HEALTHCHECK kiểm trạng thái. Khi build xong, máy khách chỉ cần trình duyệt để dùng Studio.

### 27. Docker Compose là gì?

Compose khai báo các service, network, volume, cổng và giới hạn trong YAML. Một project Dev có Studio, Caddy và cloudflared với profile phù hợp. Dựa vào khai báo có thể giải thích phụ thuộc khi deploy. Muốn biết một service đang chạy hay không vẫn phải đọc trạng thái runtime.

### 28. Docker volume dùng làm gì?

Volume giữ dữ liệu bền qua lần recreate container. studio_dev_data chứa trạng thái Dev, còn volume IPC phục vụ socket giữa backend và proxy. Volume khác RAM và khác backup. Một dữ liệu trên volume vẫn có thể mất khi lỗi ổ hoặc thao tác xóa nhầm.

### 29. Xóa container có mất dữ liệu không?

Phần nằm trong layer riêng của container có thể mất khi xóa; dữ liệu ở named volume vẫn còn nếu volume được giữ và gắn lại đúng nơi. Bind mount theo đường dẫn host có vòng đời riêng. Khi vận hành phải kiểm tên mount và receipt backup trước thay đổi thay vì suy từ tên container.

### 30. Docker network dùng để làm gì?

Network xác định kết nối được phép giữa các service. cloudflared có bridge edge để ra ngoài và ingress để tới Caddy. Studio Dev dùng network_mode: none nhưng vẫn nhận dữ liệu qua Unix socket dùng chung với Caddy. Vì vậy không cần tạo cổng TCP public cho backend.

### 31. NAT và localhost là gì?

NAT dịch địa chỉ khi lưu lượng qua các miền mạng. localhost chỉ môi trường nơi chương trình chạy. Trên điện thoại, localhost là điện thoại, không phải laptop. WSL2 có ngữ cảnh mạng riêng; relay loopback và publish port được cấu hình để Windows tới đúng dịch vụ quản trị.

### 32. Cloudflare Tunnel hoạt động thế nào?

Connector ở máy chủ mở kết nối outbound đến Cloudflare. Người dùng truy cập URL HTTPS ở edge, request đi qua tunnel đến connector, tiếp tới Caddy rồi FastAPI. Hostname Quick Tunnel gắn với phiên. Để demo cần lấy URL từ receipt đã xác minh ở Control Center.

### 33. Vì sao không cần mở port router?

Kết nối ban đầu do connector bên trong mạng chủ động mở ra. Lưu lượng public được chuyển qua kênh đã thiết lập, nên router không phải chuyển tiếp cổng public vào dịch vụ laptop. Điều đó chưa thay thế xác thực ứng dụng. Caddy và backend vẫn kiểm hostname, tuyến và quyền.

### 34. Reverse proxy là gì?

Reverse proxy nhận request thay ứng dụng và chuyển tiếp theo chính sách. Caddy ở đây kiểm Host, method, path và trạng thái maintenance. Nó gắn proof cho đường nội bộ tới Uvicorn qua socket. Portainer và Kuma có đường quản trị local riêng, không đi chung allowlist public của Studio.

### 35. Tailscale khác Cloudflare Tunnel thế nào?

Tailscale kết nối các node đã được chấp nhận trong mạng overlay WireGuard, phù hợp cho quản trị riêng. Quick Tunnel cho phép khách Internet đến dịch vụ được công bố. Node đã vào tailnet chưa có nghĩa thiết bị từ xa được phép quản trị Portainer; Serve, chứng chỉ và ACL cần được kiểm riêng.

### 36. Portainer dùng để làm gì?

Portainer cung cấp UI quản lý Docker API, như xem container, image, network, volume, log và mức dùng tài nguyên. Nó có quyền mạnh vì truy cập socket Docker. Trong buổi demo nên mở local, dùng tài khoản được phép và chỉ xem inventory, tránh nhấn restart hoặc xóa.

### 37. Uptime Kuma làm gì?

Kuma giám sát endpoint và heartbeat theo interval. Nó ghi uptime, thời gian đáp ứng và incident. Home Lab còn dùng probe TLS và kiểm tuổi backup. Kuma đặt cùng host nên nếu laptop tắt hẳn, dashboard cũng có thể không tới được; đây là giới hạn của giám sát nội bộ.

### 38. Health check và heartbeat khác nhau thế nào?

Health check chủ động hỏi endpoint có trả lời đúng hay không. Heartbeat là tín hiệu định kỳ do tác nhân gửi tới hệ giám sát. Probe ngừng gửi có thể làm monitor Down dù dịch vụ con còn chạy. Vì vậy phải xem cả journal probe, chu kỳ gửi và kết quả endpoint.

### 39. Backup và restore khác nhau thế nào?

Backup tạo bản sao dữ liệu có thể dùng lại. Restore là quá trình dựng lại trạng thái từ bản sao. Checksum đúng mới xác minh byte của archive. Dự án còn giải mã, restore độc lập, kiểm SQLite và media rồi ghi receipt. Backup cùng laptop vẫn có rủi ro mất cả hai bản.

### 40. Nếu laptop tắt thì website ra sao?

Origin, DB và worker đều ở laptop nên người dùng không tải được chức năng cần server. Edge vẫn tồn tại nhưng không thực hiện nghiệp vụ hộ origin. Sau khi mở lại, URL Quick Tunnel có thể đổi. Operator kiểm health, receipt và monitor trước khi chia sẻ link mới.

### 41. Nếu nhiều người chạy AI cùng lúc thì sao?

Job được xếp hàng dùng chung, một worker CPU xử lý lần lượt. Quota và giới hạn số lượt chờ theo owner giảm tình trạng một tài khoản chiếm hết tài nguyên. Khi nhu cầu tăng phải đo thời gian chờ và đỉnh RAM trước khi tăng worker; thêm tiến trình tùy ý có thể làm API chậm.

### 42. Vertical scaling khác horizontal scaling thế nào?

Vertical scaling cấp thêm tài nguyên cho cùng instance. Horizontal scaling thêm instance và phân phối công việc. Với Studio, tăng RAM cho container là thay đổi theo chiều dọc. Hai backend trên hai máy đòi session, dữ liệu, media và queue nhất quán trước khi cân bằng tải.

### 43. Hệ thống đã có autoscaling chưa?

Chưa. Compose quy định giới hạn tương đối cố định, GUI giúp người vận hành mở các dịch vụ còn thiếu. Việc khởi động dịch vụ hay hạn chế RAM không tạo thêm replica theo tải. Autoscaling cần metric, ngưỡng, chính sách tăng/giảm và workload đủ khả năng chạy nhiều instance.

### 44. Chuyển sang EC2 cần làm gì?

Chọn instance và EBS phù hợp, dựng Docker, chuyển image, khôi phục bản backup đã kiểm và thiết lập VPC, Security Group, HTTPS cùng monitoring. Kiểm lại quyền, login, media và job trước khi chuyển người dùng. Một EC2 duy nhất vẫn là một điểm lỗi đơn nếu chưa có thiết kế dự phòng.

### 45. Khi nào cần RDS hoặc S3?

RDS hữu ích khi muốn database server quản lý tập trung, nhiều writer hay HA theo cấu hình. S3 hợp với audio và MIDI dưới dạng object nếu đổi code đọc ghi. EBS mới là block storage phù hợp cho filesystem của SQLite trên một EC2. Không thể chỉ đổi đường dẫn SQLite thành URL S3.

### 46. Hệ thống có phải microservices không?

Các module nghiệp vụ như account và library cùng chạy dưới backend FastAPI nên mô tả phù hợp là modular monolith kết hợp worker. Caddy, connector, Portainer và Kuma là thành phần hạ tầng độc lập. Số lượng container không tự xác định cách chia miền nghiệp vụ.

### 47. Vì sao không gửi từng nốt đàn về backend?

Mỗi nốt cần được lập lịch liên tục với độ trễ thấp. Nếu chờ một vòng mạng qua 5G và edge thì jitter sẽ ảnh hưởng nhịp. Piano Engine và Web Audio dùng đồng hồ trên thiết bị. Backend chỉ cần cho các tác vụ như tải bài, lưu kết quả hoặc chuyển audio thành MIDI.

### 48. Vì sao Cloudflare có thể trả HTTP 429?

429 báo có quá nhiều yêu cầu theo chính sách ở lớp xử lý tương ứng. Quick Tunnel công bố ngưỡng 200 request đang xử lý. Home Lab từng gặp 429 ngay ở bước đăng ký connector; log không chứng minh nguyên nhân là ngưỡng 200. Control Center chờ 120 giây và không tạo connector song song.

### 49. Dữ liệu của hai người dùng được cô lập thế nào?

Backend lấy principal từ session đã xác thực, chọn database và media theo owner ID rồi kiểm quyền trên route. Các bài công khai chỉ xuất hiện theo workflow catalog. Bản copy vào thư viện khác có danh tính lưu trữ riêng. Candidate đã thử hai owner, kiểm cache và đọc lại sau restore.

### 50. Hạn chế lớn nhất hiện tại là gì?

Toàn bộ compute, storage và phần lớn monitoring cùng ở một laptop. Khi laptop ngủ, hỏng hoặc mất điện, nhiều lớp mất đồng thời. Quick Tunnel còn có URL tạm và một worker hạn chế thông lượng. Ưu tiên thực tế là backup độc lập và đo nhu cầu trước khi đầu tư hạ tầng phức tạp hơn.
