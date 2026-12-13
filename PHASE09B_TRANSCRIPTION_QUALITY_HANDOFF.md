# Phase 09B · Chất lượng chuyển piano thành MIDI

**30/11/2026 · Quyết định phát hành: FAIL. Giữ 0.8.0.** Piano Clean giảm 11 nốt thừa xuống 3 trên WAV chuẩn và vẫn bắt đủ 30 nốt. Trên 128 nốt chưa dùng để chọn tham số, số nốt thừa giảm từ 53 xuống 12, số nốt bỏ sót tăng từ 1 lên 3. Có hai điều kiện chất lượng chưa đạt. Sai số trường độ trên WAV chuẩn là 233,9 ms, vượt giới hạn 222,649 ms. Recall nhóm quãng tám thật giảm từ 8/8 xuống 7/8, thấp hơn mức 90% và giảm quá 5 điểm phần trăm. Kết quả này chốt cấu hình đã thử. Phase 10 chưa triển khai. [Tiêu chí đã khóa](tests/phase09b-protocol.md) · [Trạng thái từng điều kiện](tests/phase09b-quality-gate.json)

| Phạm vi | Kết luận |
|---|---|
| WAV chuẩn, onset F1 ≥ 0,90 | PASS · 0,9524 |
| Holdout, micro onset F1 ≥ 0,90 và recall ≥ 0,95 | PASS · 0,9434 và 0,9766 |
| F1 onset+offset tăng trên cả hai tập | PASS · 0 → 0,3175 trên WAV chuẩn, 0,0325 → 0,0906 trên holdout |
| Trường độ cải thiện ≥ 30% | FAIL · giảm 26,5% |
| Hợp âm quãng tám thật và nốt lặp | FAIL ở quãng tám. Nốt lặp đạt 16/16 |
| MIDI, tham chiếu upstream, regression, hủy worker và offline | PASS |
| Hiệu năng CPU 180 giây | PASS · median 3,37 giây, peak lớn nhất 169,3 MiB |
| Nghe trực tiếp loa và chất lượng trên một bài hát bất kỳ | UNKNOWN · đã đo tín hiệu số. Chỉ có nhãn chuẩn cho các tập mô tả dưới đây |

## Nghe và kiểm tra từng nốt

Mở cùng đoạn trong DAW hoặc Studio để so ba MIDI. Biểu đồ đặt cả ba trên cùng trục thời gian và pitch. Các file đầu ra của Phase 09B nằm trong thư mục kiểm thử.

- Đoạn chuẩn 30 nốt: [WAV](tests/phase09-final.wav) · [MIDI chuẩn](tests/phase09-final.mid) · [MIDI Basic Pitch gốc](tests/phase09b-original.mid) · [MIDI Piano Clean](tests/phase09b-pianoClean.mid) · [piano roll](tests/phase09b-piano-roll.svg).
- Holdout khó nhất, seed 39404: [WAV](tests/phase09b-fixtures/39404.wav) · [MIDI chuẩn](tests/phase09b-fixtures/39404.mid) · [lịch phím và pedal](tests/phase09b-fixtures/39404.json).
- Đối chiếu từng TP/FP/FN, frame/onset activation, đường bao phổ và khoảng cách đến nốt thật: [chẩn đoán](tests/phase09b-note-audit.json). Điểm từng đoạn, mảng nốt, trường `mapping` từ chỉ số nốt chuẩn tới nốt suy ra (−1 là bỏ sót), và nhóm cao độ: [kết quả chi tiết](tests/phase09b-scores.json).

## Baseline và quy trình đo

Chạy lại mã Phase 09 từ ZIP trước khi sửa trong cây tạm, với cùng môi trường và weights trên laptop. Regression đạt 195/195, AI kỹ thuật/hệ thống đạt 9/9, tham chiếu đạt. WAV chuẩn cho 30 TP, 11 FP, 0 FN, onset F1 0,8451, onset MAE 11,56 ms, duration MAE 318,07 ms và onset+offset F1 bằng 0. [Điểm tái lập](tests/phase09b-baseline-replay.json) · [Nhật ký hồi quy](tests/phase09b-baseline-regression.log) · [Nhật ký AI](tests/phase09b-baseline-ai.log)

Mỗi nốt ghép một lần với đúng pitch, sai số onset tối đa 50 ms. Chấm onset+offset bằng sai số offset tối đa giữa 50 ms và 20% trường độ chuẩn. MAE tính trên các cặp khớp onset. Bias có dấu bằng thời điểm kết thúc suy ra trừ thời điểm nhả phím chuẩn. Macro là trung bình F1 từng đoạn, micro gộp số sự kiện trước khi tính. Hàm chấm Phase 09 được dùng cho cả hai cấu hình. Test kiểm tra ghép một-một, dung sai và parser MIDI production. [Protocol](tests/phase09b-protocol.md) · [Kiểm thử](ai/recovery_cases.py)

MIDI ghi thời điểm **nhả phím** và CC64 để suy ra lúc **hết hiệu lực của pedal**. WAV có thêm **đuôi âm học** của sample. Điểm chính dùng nhả phím. Điểm pedal-aware dùng nhãn CC64 riêng. Đường bao phổ cung cấp quan sát về năng lượng còn lại, không xác định duy nhất lúc người chơi đã nhả phím. MIDI suy ra chỉ chứa các sự kiện nốt, không suy đoán CC64.

| Tập | Seed | Đoạn × số nốt | Vai trò |
|---|---|---:|---|
| Development | 17101–17104 | 4 × 32 | Tìm vùng tham số |
| Validation | 28301–28304 | 4 × 32 | Chọn cấu hình và phép sửa offset |
| Frozen holdout | 39401–39404 | 4 × 32 | Chỉ chấm sau khi khóa thuật toán |
| Hồi quy Phase 09 | WAV đã lưu | 1 × 30 | Đo mức thay đổi so với phiên trước |

Mỗi seed sinh bản diễn riêng, có nốt đơn, hợp âm rộng, nốt yếu, nốt lặp, pedal và nốt qua biên chunk. Ba tập dùng cùng sampler Salamander của Studio. Chúng kiểm tra khả năng khái quát sang đoạn nhạc mới trên cùng âm sắc. Tạo manifest trước khi tuning, khóa mã nguồn, protocol và cấu hình trước khi mở holdout. Kết quả nghiệm thu dùng WAV đóng băng. Khi render lại bằng Edge, WAV chuẩn khác tối đa 1 đơn vị PCM int16, đoạn tuning trùng từng mẫu. Kiểm tra bổ sung về tái render cho phép sai khác 1 đơn vị này. Ground truth, WAV dùng để chấm và dung sai ghép nốt của Phase 09 vẫn nguyên byte. [Manifest và SHA-256](tests/phase09b-fixtures/manifest.json) · [Khóa ứng viên](tests/phase09b-locked.json) · [Kiểm tra tái tạo](tests/phase09b-fixture.log)

## Từ 11 nốt thừa tới lựa chọn hậu xử lý

Bảng dùng nốt chuẩn gần nhất theo thời gian onset. Δt là onset dự đoán trừ onset chuẩn gần nhất. Khoảng cách bán âm và độ gần thời gian chỉ mô tả quan hệ. Amplitude là cường độ activation của candidate. Hai cột frame là activation ở đầu và cuối nốt.

| Pitch | Onset s | Offset s | Dur. s | Amp. | Onset act. | Frame đầu/cuối | Pitch thật, quãng | Δt ms | Nguồn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 48 | 0.360 | 0.998 | 0.639 | 0.407 | 0.775 | 0.332/0.721 | 36, +12 | +9.9 | predicted |
| 72 | 2.927 | 3.461 | 0.534 | 0.358 | 0.514 | 0.220/0.286 | 84, -12 | +17.0 | predicted |
| 77 | 4.054 | 4.229 | 0.174 | 0.308 | 0.566 | 0.256/0.290 | 65, +12 | +14.4 | predicted |
| 67 | 5.239 | 5.610 | 0.372 | 0.605 | 0.524 | 0.665/0.285 | 64, +3 | +28.7 | predicted |
| 72 | 5.995 | 6.308 | 0.313 | 0.316 | 0.757 | 0.258/0.300 | 60, +12 | +4.6 | predicted |
| 71 | 6.389 | 6.958 | 0.569 | 0.314 | 0.887 | 0.343/0.297 | 59, +12 | +9.3 | predicted |
| 60 | 7.666 | 7.852 | 0.186 | 0.348 | 0.099 | 0.306/0.307 | 50, +10 | -353.6 | melodia |
| 38 | 8.283 | 8.434 | 0.151 | 0.350 | 0.108 | 0.303/0.301 | 50, -12 | +263.0 | melodia |
| 50 | 9.177 | 9.456 | 0.279 | 0.375 | 0.505 | 0.399/0.297 | 55, -5 | +17.0 | predicted |
| 74 | 10.537 | 11.291 | 0.755 | 0.347 | 0.599 | 0.258/0.295 | 71, +3 | +6.7 | predicted |
| 72 | 13.127 | 13.893 | 0.766 | 0.322 | 0.741 | 0.265/0.291 | 60, +12 | +27.0 | predicted |

Năm nốt thừa nằm cao hơn một quãng tám sát onset thật. Nốt 72 ở 2,927 s nằm thấp hơn nốt 84 một quãng tám. Hai candidate 67 và 50 có cùng pitch với nốt vừa xuất hiện trước đó. Hai candidate được phục hồi bởi Melodia có onset activation thấp. Nhóm này có nhiều cơ chế khả dĩ. WAV chuẩn không có FN ở cả hai cấu hình. Hồ sơ cũng ghi toàn bộ 30 sai số offset và từng FN thật trên holdout. [Tín hiệu và nốt chuẩn lân cận](tests/phase09b-diagnostic.json) · [Đường bao và nguồn từng candidate](tests/phase09b-note-audit.json)

| Giả thuyết | Phép thử và kết quả |
|---|---|
| H1 · Bồi âm | Ghép theo 12/19/24 bán âm, onset trong 45 ms, so thêm tỷ lệ amplitude và attack với nốt dưới. Năm trường hợp +12 trên WAV chuẩn phù hợp giả thuyết. Bật bộ lọc trên ngưỡng đã tuning không cải thiện validation nên bỏ khỏi preset. Lưu nốt bị loại và lý do trong `prototypeRemovals`. |
| H2 · Inferred onset | Tắt riêng inferred onsets vẫn được 30 TP, 11 FP và cùng duration MAE. Không giải thích 11 FP trên đoạn này. |
| H3 · Melodia | Tắt riêng Melodia còn 30 TP, 9 FP. Hai FP tại 7,666 và 8,283 s có nguồn Melodia. Cấu hình tổng hợp thắng validation vẫn dùng Melodia. |
| H4 · Frame threshold | Tăng riêng frame lên 0,55 còn 29 TP, 5 FP và 282,6 ms. Ít đuôi dài hơn nhưng mất một nốt thật. |
| H5 · Kết thúc nốt | Giảm riêng energy tolerance từ 11 xuống 3 frame cho 30 TP, 16 FP và 295,7 ms. Với ngưỡng đã chọn, thêm adaptive release đưa duration MAE từ 269,0 xuống 233,9 ms trên WAV chuẩn. |
| H6 · Pedal/lặp | Trên holdout, cả hai cấu hình giữ 12/12 nốt pedal và 16/16 nốt lặp. MAE offset nhả phím nhóm pedal giảm khoảng 1.249 → 730 ms, nhóm lặp 280 → 244 ms. Đếm đúng onset chưa đủ để xác nhận nhả phím đúng. |
| H7 · Biên chunk | Thêm 420 ms im lặng ở đầu WAV và dịch nhãn tương ứng cho 30 TP, 15 FP, duration MAE 310,6 ms. Cả hai cấu hình nhận đủ 4/4 nốt dài qua biên holdout, nhưng MAE offset của nhóm tăng khoảng 658 → 746 ms. Vị trí cửa sổ có tác động, chưa giải thích hết sai số cuối nốt. |

## Chọn preset trên development và validation

Sweep có 123 lượt chấm, 116 cấu hình phân biệt. Quét coarse onset 0,40/0,55/0,70/0,85 và frame 0,25/0,40/0,55/0,65, bật/tắt Melodia. Vùng tốt được thử thêm với 60/90/150/200 ms, giá trị gốc 127,7 ms, energy tolerance 3/7/11 frame, bật/tắt inferred onsets. Tensor ONNX chỉ cache trong RAM của công cụ đánh giá. Xếp hạng ưu tiên recall ≥ 0,95, sau đó dùng `onsetF1 + 0,25 × offsetF1 − 0,0002 × durationMAE_ms`. [Tham số, thời gian trích nốt và điểm từng lần](tests/phase09b-sweep.json) · [Mã nguồn Basic Pitch đã ghim](https://github.com/spotify/basic-pitch/tree/fa5997af0a8210982619003269994a1be25eddf3)

**Piano Clean** dùng onset 0,70, frame 0,40, minimum 200 ms, inferred onsets tắt, Melodia bật, energy tolerance 3, toàn dải pitch của model. Thuật toán release tìm ít nhất ba frame liên tiếp dưới 79% phân vị 90 của activation nốt sau attack. Thời điểm kết thúc được giới hạn ở lần đánh tiếp theo cùng pitch. Mẫu thử khác ước lượng điểm đổi dốc của đường bao phổ ba thành phần bằng mô hình suy giảm tự do và giảm chấn. Trên validation, ba phương án ngưỡng / adaptive release / đường bao phổ lần lượt có F1 onset+offset 0,0153 / 0,0920 / 0,1226 và duration MAE 459,4 / 324,8 / 369,8 ms. Adaptive release thắng quy tắc tổng hợp đã khóa. Bộ lọc bồi âm cho kết quả validation bằng cấu hình chỉ tuning ngưỡng. [Quyết định và số đo](tests/phase09b-locked.json) · [Hậu xử lý](ai/piano_post.py)

Trong **Audio → MIDI**, chọn **Piano solo · Piano Clean** cho bản piano độc tấu. **Cân bằng · Basic Pitch gốc** là mặc định đối chứng. Hai preset cũ giảm nhiễu và nhạy hơn đã được đo riêng trên WAV tuning Phase 09. Tùy chỉnh cho phép xem/sửa tham số thực. Giao diện hiển thị số nốt, thời gian, model, pipeline và số candidate bị hậu xử lý loại sau bước trích nốt. Số này có thể bằng 0 khi việc giảm FP đến từ chính ngưỡng trích nốt. F1 chỉ tính trong công cụ có ground truth. [Điểm preset và biến thể](tests/phase09b-variants.json) · [Giao diện thực tế](tests/phase09b-studio.png)

Model `basic-pitch-icassp-2022`, SHA-256 `2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec`, ONNX Runtime 1.20.1, CPUExecutionProvider. Pipeline `bp-onnx-2`, hậu xử lý `piano-release-1`. Fingerprint bao gồm phiên bản thuật toán và tham số ảnh hưởng đầu ra. Job cũ đọc được với giá trị mặc định tương thích. Mỗi job mới có thư mục riêng trong SQLite v4 hiện có. Chỉ bật trace activation khi kiểm thử. [Manifest model](models/basic-pitch/manifest.json) · [Backend và fingerprint](backend/studio/transcription.py)

## Độ chính xác theo tập

P/R là precision và recall onset. Ba cột MAE và bias tính bằng ms. F1 offset yêu cầu khớp cả onset lẫn offset.

| Tập | Cấu hình | TP/FP/FN | P | R | F1 | Macro F1 | F1 offset | Onset MAE | Dur. MAE | Offset MAE | Bias |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| regression | Gốc | 30/11/0 | 0.7317 | 1.0000 | 0.8451 | 0.8451 | 0.0000 | 11.6 | 318.1 | 329.5 | +329.5 |
| regression | Ngưỡng | 30/3/0 | 0.9091 | 1.0000 | 0.9524 | 0.9524 | 0.1270 | 11.8 | 269.0 | 280.4 | +276.5 |
| regression | Ngưỡng + lọc bồi âm | 30/3/0 | 0.9091 | 1.0000 | 0.9524 | 0.9524 | 0.1270 | 11.8 | 269.0 | 280.4 | +276.5 |
| regression | Piano Clean | 30/3/0 | 0.9091 | 1.0000 | 0.9524 | 0.9524 | 0.3175 | 11.8 | 233.9 | 237.3 | -35.6 |
| development | Gốc | 124/47/4 | 0.7251 | 0.9688 | 0.8294 | 0.8296 | 0.0268 | 13.4 | 506.0 | 516.0 | +467.0 |
| development | Piano Clean | 122/8/6 | 0.9385 | 0.9531 | 0.9457 | 0.9458 | 0.1163 | 13.8 | 310.7 | 319.4 | +251.6 |
| validation | Gốc | 126/47/2 | 0.7283 | 0.9844 | 0.8372 | 0.8411 | 0.0465 | 14.5 | 483.3 | 493.7 | +449.4 |
| validation | Ngưỡng | 126/7/2 | 0.9474 | 0.9844 | 0.9655 | 0.9655 | 0.0153 | 14.5 | 459.4 | 470.0 | +445.3 |
| validation | Ngưỡng + lọc bồi âm | 126/7/2 | 0.9474 | 0.9844 | 0.9655 | 0.9655 | 0.0153 | 14.5 | 459.4 | 470.0 | +445.3 |
| validation | Piano Clean | 126/7/2 | 0.9474 | 0.9844 | 0.9655 | 0.9655 | 0.0920 | 14.5 | 324.8 | 330.1 | +210.4 |
| holdout | Gốc | 127/53/1 | 0.7056 | 0.9922 | 0.8247 | 0.8256 | 0.0325 | 12.3 | 503.0 | 513.6 | +480.6 |
| holdout | Piano Clean | 125/12/3 | 0.9124 | 0.9766 | 0.9434 | 0.9439 | 0.0906 | 12.5 | 337.8 | 344.4 | +220.1 |

### Từng đoạn và từng nhóm trên holdout

| Seed | F1 gốc | TP/FP/FN Clean | P | R | F1 Clean | F1 offset phím | F1 offset pedal | Dur. MAE ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 39401 | 0.8052 | 31/2/1 | 0.9394 | 0.9688 | 0.9538 | 0.1231 | 0.1538 | 328.7 |
| 39402 | 0.8649 | 32/2/0 | 0.9412 | 1.0000 | 0.9697 | 0.1212 | 0.1212 | 348.5 |
| 39403 | 0.8421 | 32/2/0 | 0.9412 | 1.0000 | 0.9697 | 0.0606 | 0.0909 | 341.5 |
| 39404 | 0.7901 | 30/6/2 | 0.8333 | 0.9375 | 0.8824 | 0.0588 | 0.0588 | 331.7 |

Seed 39404 có onset F1 0,8824, dưới 0,90. Điều kiện phát hành dùng micro trên cả bốn đoạn. Các nhóm cao độ bên dưới tự bao phủ toàn bộ nốt, vì vậy không cộng chúng vào các nhóm kiểu chơi.

| Nhóm | Khớp gốc | Offset MAE gốc (ms) | Khớp Clean | Offset MAE Clean (ms) |
| --- | --- | --- | --- | --- |
| Qua biên chunk | 4/4 | 657.7 | 4/4 | 745.7 |
| Hợp âm | 36/36 | 456.8 | 36/36 | 297.3 |
| Legato | 16/16 | 441.9 | 16/16 | 217.4 |
| Quãng tám thật | 8/8 | 489.4 | 7/8 | 302.8 |
| Pedal | 12/12 | 1249.4 | 12/12 | 729.5 |
| Lặp | 16/16 | 280.4 | 16/16 | 244.0 |
| Đơn | 12/12 | 556.5 | 12/12 | 305.5 |
| Lệch onset | 8/8 | 398.1 | 8/8 | 338.4 |
| Yếu | 7/8 | 394.4 | 6/8 | 385.4 |
| Quãng rộng | 8/8 | 382.4 | 8/8 | 302.1 |
| MIDI 21–53 | 43/43 | 573.1 | 43/43 | 380.0 |
| MIDI 54–71 | 77/78 | 499.5 | 75/78 | 331.4 |
| MIDI 72–108 | 7/7 | 303.2 | 7/7 | 264.7 |

### Piano cơ và bản trộn

| Bản | Chế độ | TP/FP/FN | P | R | F1 | F1 offset phím | F1 pedal | Onset MAE | Dur. MAE | Offset MAE | Bias |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Entragete, Op.63 | Gốc | 37/24/5 | 0.607 | 0.881 | 0.718 | 0.019 | 0.136 | 8.1 | 990.9 | 988.5 | -579.2 |
| Entragete, Op.63 | Piano Clean | 35/7/7 | 0.833 | 0.833 | 0.833 | 0.095 | 0.024 | 6.6 | 984.9 | 984.3 | -823.0 |
| Etude Op. 42, Nos. 4 & 5 | Gốc | 61/25/14 | 0.709 | 0.813 | 0.758 | 0.186 | 0.062 | 8.9 | 401.4 | 405.6 | +85.9 |
| Etude Op. 42, Nos. 4 & 5 | Piano Clean | 55/11/20 | 0.833 | 0.733 | 0.780 | 0.057 | 0.043 | 9.6 | 404.3 | 406.1 | -188.2 |
| Sonata No. 9 | Gốc | 45/19/1 | 0.703 | 0.978 | 0.818 | 0.309 | 0.382 | 8.6 | 520.7 | 520.2 | -27.8 |
| Sonata No. 9 | Piano Clean | 44/3/2 | 0.936 | 0.957 | 0.946 | 0.258 | 0.280 | 7.8 | 456.1 | 461.2 | -282.5 |
| Piano + âm cao độ xác định | Gốc | 30/28/0 | 0.517 | 1.000 | 0.682 | 0.068 | — | 10.4 | 317.3 | 326.9 | +244.3 |
| Piano + âm cao độ xác định | Piano Clean | 30/16/0 | 0.652 | 1.000 | 0.789 | 0.263 | — | 10.8 | 242.1 | 245.8 | -65.4 |
| Piano + giọng hát cùng RMS | Gốc | 26/61/4 | 0.299 | 0.867 | 0.444 | 0.085 | — | 10.5 | 249.0 | 248.6 | -7.8 |
| Piano + giọng hát cùng RMS | Piano Clean | 27/16/3 | 0.628 | 0.900 | 0.740 | 0.110 | — | 11.9 | 262.5 | 257.5 | -165.9 |

Ba đoạn đầu 15 giây là ba bản diễn riêng thuộc test split MAESTRO v3 theo thứ tự metadata. Đoạn đầu tái dùng để đối chiếu Phase 09. Cả ba được chấm sau khi khóa preset. Onset F1 tăng ở cả ba, F1 offset nhả phím giảm ở hai bản. WAV và MIDI nguồn chỉ lưu tạm, bảng lưu số đo và SHA-256. Hai bản trộn chỉ chấm theo MIDI của phần piano. Dù onset F1 tăng, nốt từ nguồn khác vẫn xuất hiện trong MIDI. Preset chưa tách được stem piano từ bài hát. [Đo piano cơ](tests/phase09b-acoustic.json) · [Đo hai bản trộn](tests/phase09b-mixed.json) · [MAESTRO và điều khoản CC BY-NC-SA 4.0](https://magenta.tensorflow.org/datasets/maestro)

## Hiệu năng trên laptop Windows

Mỗi phép đo khởi tạo tiến trình worker CPU mới. Mỗi độ dài chạy một lượt gốc và ba lượt Piano Clean. Thời gian các công đoạn và CPU tính bằng giây. Wall tính cả khởi động tiến trình. RTF là wall chia độ dài audio. RAM là peak working set của worker, đơn vị MiB. Với Clean, bảng ghi median và khoảng nhỏ nhất–lớn nhất của wall và RAM. Khoảng của từng công đoạn có trong JSON.

| Audio s | Preset | Nạp model | Decode | Inference | Hậu xử lý | Wall | CPU | Peak MiB | RTF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | Gốc | 0.187 | 0.016 | 0.141 | 0.281 | 0.752 | 0.719 | 116.4 | 0.0752 |
| 10 | Clean | 0.187 | 0.016 | 0.156 | 0.282 | 0.743 (0.735–0.802) | 0.688 | 113.6 (113.4–113.7) | 0.0743 |
| 30 | Gốc | 0.172 | 0.031 | 0.407 | 0.296 | 1.005 | 1.141 | 126.8 | 0.0335 |
| 30 | Clean | 0.172 | 0.031 | 0.391 | 0.281 | 0.988 (0.981–1.018) | 1.047 | 119.1 (118.8–119.1) | 0.0329 |
| 60 | Gốc | 0.172 | 0.047 | 0.766 | 0.328 | 1.407 | 1.703 | 143.7 | 0.0235 |
| 60 | Clean | 0.187 | 0.047 | 0.781 | 0.313 | 1.418 (1.395–1.482) | 1.656 | 127.9 (127.7–128.0) | 0.0236 |
| 180 | Gốc | 0.172 | 0.094 | 2.297 | 0.718 | 3.401 | 4.578 | 217.1 | 0.0189 |
| 180 | Clean | 0.187 | 0.094 | 2.297 | 0.656 | 3.369 (3.299–3.388) | 4.375 | 169.0 (168.9–169.3) | 0.0187 |
| 300 | Gốc | 0.172 | 0.156 | 3.860 | 1.781 | 6.095 | 7.781 | 294.9 | 0.0203 |
| 300 | Clean | 0.188 | 0.156 | 3.844 | 1.734 | 6.037 (6.003–6.060) | 8.031 | 215.5 (215.2–215.6) | 0.0201 |

Trên 180 giây, cả ba lượt đều đáp ứng giới hạn 10 giây và 512 MiB. Lần đo gốc Phase 09 là 3,23 giây và 216,5 MiB. Bảng dùng lần đối chứng chạy cùng phiên Phase 09B. [Từng lượt, thời gian worker và min/median/max](tests/phase09b-benchmark.json)

## Kiểm thử ứng dụng và tín hiệu âm thanh

- **196/196 hồi quy đạt** gồm 133 frontend, 24 backend và 39 browser. Build, lint, typecheck và launcher đạt. Launcher thật báo phiên bản 0.8.0, mở bài từ thư viện, hoàn thành hợp âm Wait, lưu Game và đo tín hiệu PCM. [Regression](tests/phase09b-regression.log) · [Launcher](tests/phase09b-launcher.log)
- **10/10 kỹ thuật và hệ thống đạt** gồm 4 kỹ thuật, 4 worker và 2 E2E. Có kiểm tra giới hạn 300 giây, từ chối 301 giây, timeout, crash, cache hỏng, xóa, hủy khi xếp hàng/đang xử lý và hủy trong hậu xử lý. Dừng server rồi khởi động lại thu hồi worker và giữ nguồn. Chạy lại cùng cấu hình cho cùng MIDI. Đổi tham số hoặc phiên bản hậu xử lý tạo cache key khác. [Kỹ thuật](tests/phase09b-technical.log) · [Worker và browser](tests/phase09b-system.log) · [Khởi động lại](tests/phase09b-restart.json)
- **Edge 158 trên dist thật.** Nhập WAV/MP3 → Piano Clean → phân tích → A/B → lưu MIDI → Studio → Auto → Falling → Wait → Game. Có thao tác manual, phát MIDI, Practice và thư viện trong khi worker chạy. Fingerprint trong Game bằng SHA-256 MIDI đã lưu. Có PCM preview, 0 cửa sổ im lặng trong khoảng quan sát có chơi đàn, frame p95 6,8 ms, không có request ngoài. [Số đo và mẫu PCM](tests/phase09b-browser.json) · [Offline launcher](tests/phase09b-offline-launcher.log)
- **Tham chiếu upstream đạt 28/28 nốt** trong chế độ gốc. Khi render lại fixture qua sampler thực, sai khác tối đa 1/32768 ở WAV chuẩn và 0 ở WAV tuning. MIDI do worker thực xuất trùng từng byte với MIDI ứng viên đã chấm. Parser production đọc lại các MIDI gốc/ứng viên của 13 đoạn, đối chiếu pitch và thời điểm tới độ phân giải MIDI, không có cảnh báo. [Upstream](tests/phase09b-reference.json) · [Tính toàn vẹn](tests/phase09b-preservation.json)
- **10/11 ca chất lượng bổ sung đạt.** C3 đơn sạch, quãng tám đồng thời bình thường, quãng tám lệch onset, quãng 12, hai quãng tám, nốt cao có attack riêng, lặp staccato, tái lập và parser đều đạt. Cả chế độ gốc và Piano Clean đều bỏ C4 velocity 0,42 trên bass mạnh trong ca riêng. Đây là ca khác với nốt quãng tám mất thêm trên holdout. Bộ kiểm tra giữ trạng thái đỏ ở cả hai chỗ tương ứng. [Red trước khi triển khai](tests/phase09b-red.log) · [Log 11 ca](tests/phase09b-quality-cases.log) · [Ghép nốt](tests/phase09b-cases.json)

Chạy từ gốc dự án trong PowerShell. Lệnh thứ ba trả mã khác 0 khi kiểm tra chất lượng thất bại. Các log và mã thoát của từng nhóm được giữ riêng. Lần nghiệm thu dùng cấu hình đã khóa. [Mã thoát từng nhóm](tests/phase09b-acceptance.json)

```powershell
.venv\Scripts\python.exe scripts\check.py
.venv\Scripts\python.exe scripts\smoke_launcher.py
.venv\Scripts\python.exe scripts\check_ai.py
```

## Có nên thử model piano chuyên dụng?

**Có, ở một phép thử riêng.** Ứng viên ưu tiên là high-resolution piano transcription vì huấn luyện cả onset, offset và pedal. Mục tiêu so sánh tiếp theo là key-release, pedal-aware offset, nốt cao yếu và quãng tám trên bản diễn mới, đồng thời đo CPU/RAM với giới hạn hiện tại. Hai điều kiện phát hành hôm nay vẫn thất bại. Các kết quả bài báo đo trên bộ dữ liệu và giao thức của tác giả.

| Model | Code / weights | Offline, Windows và CPU/GPU | Chất lượng và chi phí |
|---|---|---|---|
| Spotify Basic Pitch icassp_2022 | Mã và ONNX trong repo Apache-2.0 | Đã chạy offline trên Windows CPU bằng ORT 1.20.1 | ONNX 230.444 byte. Số đo laptop và tập độc lập ở trên. |
| High-resolution piano transcription của Kong và cộng sự | Thư viện inference MIT. Checkpoint tác giả trên Zenodo ghi CC BY 4.0 | Có đường chạy CPU hoặc CUDA với checkpoint local. Môi trường tham chiếu PyTorch cũ. Khả năng cài trên Python 3.12/Windows hiện tại, RAM và RTF cần đo | Checkpoint 171.966.578 byte. Bài báo báo cáo onset F1 96,72% trên MAESTRO và pedal-onset F1 91,86%. |
| Magenta Onsets and Frames | Code Magenta Apache-2.0. Quyền tái phân phối riêng của checkpoint cần xác minh | Checkpoint TensorFlow có thể tải về, có triển khai trình duyệt. Tương thích bản phụ thuộc trên laptop, CPU/GPU, RAM và RTF chưa đo | Gói checkpoint MAESTRO khoảng 263.865.474 byte. Mức tham chiếu onset F1 94,8% trong so sánh MAESTRO của Kong và cộng sự. |

Nguồn cho Basic Pitch và mô hình chuyên dụng: [Spotify và giấy phép](https://github.com/spotify/basic-pitch/tree/fa5997af0a8210982619003269994a1be25eddf3) · [Bài báo high-resolution](https://arxiv.org/abs/2010.01815) · [Inference và cách chọn thiết bị](https://github.com/qiuqiangkong/piano_transcription_inference) · [MIT](https://github.com/qiuqiangkong/piano_transcription_inference/blob/master/LICENSE) · [Checkpoint và giấy phép](https://zenodo.org/records/4034264).

Nguồn cho Onsets and Frames: [Mô tả của Magenta](https://magenta.tensorflow.org/onsets-frames) · [Mã, checkpoint và hướng dẫn offline](https://github.com/magenta/magenta/tree/main/magenta/models/onsets_frames_transcription) · [Giấy phép mã](https://github.com/magenta/magenta/blob/main/LICENSE). Không có model lớn, framework mới hay bộ tách nguồn nào được cài trong Phase 09B.

## File thay đổi và khôi phục

| Phạm vi | File |
|---|---|
| Trích nốt, trace, hậu xử lý | `ai/worker.py`, `ai/note_creation.py`, `ai/piano_post.py`, `models/basic-pitch/manifest.json` |
| Preset, cấu hình, provenance và cache | `backend/studio/transcription.py`, `frontend/src/ai/api.ts`, `frontend/src/ai/TranscriptionStudio.tsx`, dist production |
| Nghiên cứu và phân tích | `ai/evaluate.py`, `ai/reference_check.py`, `ai/quality_recovery.py`, `ai/recovery_acoustic.py`, `ai/recovery_benchmark.py`, `ai/recovery_cases.py`, `ai/recovery_diagnostics.py` |
| Fixture và tích hợp | `tests/quality_fixture.py`, `tests/ai_fixture.py`, `tests/ai_system.py`, `tests/ai_restart.py`, `tests/test_transcription.py`, `scripts/check_ai.py`, bằng chứng `tests/phase09b-*` |
| Tài liệu | Báo cáo này, README, PROGRESS, ARCHITECTURE, ROADMAP, TEST_REPORT, CHANGELOG và THIRD_PARTY_NOTICES |

Bản sao mã nguồn trước Phase 09B nằm ở `C:/work/AI-Piano-Studio-before-phase09b-20261130-094213.zip`. SHA-256 `c764f11fc2689b75204f03b6e611484b068e3a0dd3d4a2d0cb4a651fb81d254e`. Bản sao DB dùng SQLite backup API ở `%LOCALAPPDATA%\AiPianoStudio\backups\before-phase09b-20261130-094213\studio.sqlite3`. SHA-256 `455aa51f1d554d8a731d3262cf3eb5a1340331e70ff679674946f77f4a863593`, schema v4, SQLite quick_check = ok. Đã đối chiếu đủ 34 file bằng chứng Phase 09, 36 file thuộc ba tập và bốn file thuật toán đã khóa. [Đường dẫn và SHA-256 trước khi sửa](tests/phase09b-backup.json) · [Kiểm tra sau nghiệm thu](tests/phase09b-preservation.json)

Để rollback mã, dừng phiên Studio cần khôi phục, giải nén ZIP vào **thư mục mới** cạnh workspace, dùng `start.cmd` của bản khôi phục với môi trường đã thiết lập. Để thử đọc snapshot DB, sao chép DB backup vào một thư mục dữ liệu thử riêng và trỏ `PIANO_STUDIO_DATA` về đó. Media được quản lý ngoài SQLite, nên nếu cần phát bài cá nhân trong bản phục hồi, sao chép thêm thư mục media tương ứng. Trước khi chọn sử dụng một snapshot cũ làm dữ liệu chính, giữ riêng thư mục dữ liệu hiện hành cùng media để bảo toàn những thay đổi kể từ lúc backup. Các bài test của Phase 09B dùng thư mục dữ liệu tạm.
