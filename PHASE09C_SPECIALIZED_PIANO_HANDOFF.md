# Phase 09C · Đánh giá model piano chuyên dụng

**Quyết định ngày 30/11/2026: FAIL cho phát hành 0.9.0. Giữ 0.8.0 và Basic Pitch Cân bằng làm mặc định.** Model High-resolution của Kong bắt được C4 yếu và nốt quãng tám bị bỏ sót ở Phase 09B. Trên WAV chuẩn, cả 30 nốt khớp đều kết thúc muộn, sai số trường độ trung bình 1.058,5 ms so với trần 222,649 ms. Trên đoạn hoàn toàn không dùng pedal, model lại xuất 10 khoảng nhấn pedal. Nếu lấy trực tiếp MIDI này làm bài luyện, phím có thể hiển thị hoặc ngân lâu hơn người chơi thực sự giữ phím. Piano Clean vẫn là lựa chọn thử nghiệm cho piano solo.

## Nghiệm thu

| Điều kiện | Kết quả High-resolution CPU FP32 |
|---|---|
| WAV chuẩn, onset F1 ≥ 0,90 | **PASS** · 30 TP, 3 FP, 0 FN, F1 0,9524 |
| Holdout mới, micro onset F1 ≥ 0,90 và recall ≥ 0,95 | **PASS** · 107 TP, 14 FP, 1 FN, F1 0,9345, recall 0,9907 |
| Duration MAE WAV chuẩn ≤ 222,649 ms | **FAIL** · 1.058,5 ms |
| F1 onset+offset tăng so với Basic Pitch gốc ở cả hai tập | **FAIL** · WAV chuẩn 0 → 0, holdout mới 0,1215 → 0 |
| Quãng tám thật, lặp ≥ 90%, giảm tối đa 5 điểm phần trăm | **PASS** · holdout mới 24/24 và 16/16. Holdout cũ 8/8 và 16/16 |
| Ca C4 yếu trên bass mạnh ở bộ riêng | **PASS cho C** · A/B vẫn bỏ sót C4. C lại bỏ onset C3 đầu clip trong ca C3 riêng |
| MIDI hợp lệ | **PASS** · parser production đọc đủ MIDI C, các khoảng nốt và CC64. Sai khác serialize dưới 2 ms |
| Regression và tham chiếu Basic Pitch | **PASS** · 196/196 hồi quy, 10/10 kỹ thuật/hệ thống, tham chiếu 28/28. Hai nhóm chất lượng 09B tái hiện đúng trạng thái đỏ |
| Tham chiếu High-resolution | **Gần khớp, chưa trùng tuyệt đối** · đối chiếu MIDI demo công khai của tác giả, 506 TP, 1 FP, 0 FN. F1 onset 0,9990, F1 onset+offset 0,9911 |
| Luồng production của provider C | **Chưa nghiệm thu** · đánh giá ở worker nghiên cứu. Đã thử MIDI của C trong ứng dụng thật. Điều kiện chất lượng để tích hợp provider, UI và cache riêng chưa đạt |

**Nghe và xem trực tiếp.** [WAV chuẩn](tests/phase09-final.wav) · [MIDI chuẩn](tests/phase09-final.mid) · [Basic Pitch gốc](tests/phase09c-output/standard-A.mid) · [Piano Clean](tests/phase09c-output/standard-B.mid) · [High-resolution có CC64](tests/phase09c-output/standard-C/output.mid) · [piano roll bốn hàng](tests/phase09c-piano-roll.svg) · [note/velocity/pedal do model trả về](tests/phase09c-output/standard-C/events.json).

**Quyết định về kiến trúc.** Tiếp tục dùng queue, cache và UI hiện có cho A/B. Tích hợp provider C và nút GPU phụ thuộc vào một cấu hình đạt chất lượng cho nhả phím. Chuyển ONNX chỉ giải quyết chi phí runtime; ở đây lỗi offset xuất hiện ngay trên PyTorch FP32 tham chiếu. Không thực hiện chuyển ONNX, FP16, quantization hay Phase 10. Nếu đánh giá mô hình khác, ưu tiên mô hình có hai nhãn riêng cho nhả phím và sustain, chấm trên bản diễn mới trước khi chọn mặc định.

## Model, bản quyền và môi trường

| Thành phần | Đã xác minh |
|---|---|
| Code inference | `piano-transcription-inference` 0.0.6, commit `566057930a8423aa31b91296e7002c513269446d`. License MIT, giữ thông báo tác giả và bản quyền khi phân phối. |
| Code training | Repo ByteDance đã lưu trữ, commit `1ade7dcd4348add669a67c6e6282456c8c6633bd`. Không thấy file license ở cây nguồn bản ghim. Dùng để đối chiếu cách tạo nhãn. |
| Weights | Zenodo 4034264, `CRNN_note_F1=0.9677_pedal_F1=0.9186.pth`, 171.966.578 byte. Zenodo công bố MD5 `22b961b77c1878239fec963362097045`. SHA-256 sau tải `c3fa9730725bf4a762f1c14bc80cd5986eacda01b026f5a4a2525cd607876141`. CC BY 4.0 cho phép chia sẻ nếu ghi công, dẫn license và chỉ rõ thay đổi. Checkpoint nằm ngoài dist. |
| CPU | Windows x64, Python 3.12, PyTorch 2.8.0+cpu, FP32, 2 intra-op threads và 1 inter-op. Librosa, torchlibrosa, NumPy, mido, SoundFile cùng các phụ thuộc trong `.ai-piano-env`. 47 wheel, tổng dung lượng file theo HTTP 759.555.495 byte, dung lượng file cài tại lúc kiểm kê 3.802.699.292 byte, ngoài checkpoint. Tổng kích thước wheel có tính cả wheel pip lấy từ cache. |
| An toàn và offline | So MD5 của tác giả khi tải, kiểm lại SHA-256 trước mỗi lần dùng. PyTorch ép `weights_only=True` qua `TORCH_FORCE_WEIGHTS_ONLY_LOAD`. Worker chặn socket mạng, xác minh tệp trước hàm khởi tạo upstream. Windows Job Object giới hạn private commit 1.536 MiB; watchdog 900 giây. |

Nguồn và khả năng tái lập: [repo inference ghim và MIT](https://github.com/qiuqiangkong/piano_transcription_inference/tree/566057930a8423aa31b91296e7002c513269446d) · [checkpoint của tác giả](https://zenodo.org/records/4034264) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [bài báo](https://arxiv.org/abs/2010.01815) · [metadata đã xác minh](tests/phase09c-source.json) · [lock wheel CPU có hash](tests/phase09c-cpu-windows.lock) · [dung lượng và phiên bản từng wheel](tests/phase09c-cpu-install.json).

## Tín hiệu, giải mã và ý nghĩa offset

Chuỗi tham chiếu chạy đúng model `Note_pedal` và decoder của tác giả. Librosa tải mono 16 kHz như ví dụ chính thức. Mỗi cửa sổ 10 s (160.000 mẫu), bước 5 s, zero-pad tới bội 10 s. Model trả 100 frame/s, 88 cao độ từ MIDI 21, cùng ba đầu ra pedal. Khi nối nhiều cửa sổ, code bỏ frame dư do STFT center và giữ vùng giữa các đoạn chồng lấn. Dùng ngưỡng mặc định onset/offset/frame/pedal-offset 0,3/0,3/0,1/0,2. Upstream cắt tensor sau ghép bằng số mẫu audio ở chỉ số frame. Vì vậy bộ tham chiếu không bảo đảm cắt hết mọi frame padding. Đã giữ hành vi gốc và kiểm thời điểm thực trên MIDI. [Pipeline chính thức](https://github.com/qiuqiangkong/piano_transcription_inference/blob/566057930a8423aa31b91296e7002c513269446d/piano_transcription_inference/inference.py) · [Log tensor thật](tests/phase09c-reference.log)

**Nhãn huấn luyện giải thích một phần chênh lệch.** Data generator của tác giả gọi `extend_pedal=True`. Những nốt được nhả trong lúc đạp pedal có thể được kéo dài đến lúc nhả pedal hoặc đến lần đánh kế tiếp cùng pitch. Vì vậy output note-off đã có thể bao gồm sustain. Ghi thêm CC64 không khôi phục được thời điểm nhả phím đã mất. Trên ba đoạn piano cơ, C đạt F1 onset+offset **0,2126 theo phím**, **0,6850 theo sounding end**. Trên WAV chuẩn không có CC64, C vẫn kéo dài nốt và suy ra pedal. Khác biệt nhãn huấn luyện chỉ giải thích được một phần sai số; đuôi sample, âm sắc và nhầm pedal là các yếu tố cần phân biệt trong thử nghiệm mới. Chưa đủ bằng chứng để hiệu chỉnh bằng một hằng số. [Code tạo batch](https://github.com/bytedance/piano_transcription/blob/1ade7dcd4348add669a67c6e6282456c8c6633bd/utils/data_generator.py#L108) · [Quy tắc kéo dài nốt](https://github.com/bytedance/piano_transcription/blob/1ade7dcd4348add669a67c6e6282456c8c6633bd/utils/utilities.py#L467)

**MIDI.** Encoder upstream dùng 384 PPQ, 120 BPM, CC64=127 khi down, CC64=0 khi up. Các kết quả A/B chỉ có nốt. Chấm pitch/onset/offset trên MIDI serialize rồi parse lại cho cả ba cấu hình. Điểm A/B vì vậy có thể lệch dưới một tick so với số trực tiếp từ tensor của 09B. MIDI chuẩn vẫn cố định. Với CC64, phân biệt note-off vật lý (`keyEnd`) và note ngừng hiệu lực (`end`) của parser production; tính sounding trên cả hai phía. Trên WAV chuẩn, raw offset và note-off MIDI của C cùng cho sai số lớn. [Kiểm tra từng MIDI](tests/phase09c-midi-audit.json)

## Dữ liệu, phương pháp và giới hạn

Bốn màn trình diễn Salamander mới, seed 57111–57114, có 108 nốt và 8 khoảng pedal. Độ mạnh nốt cao lần lượt lấy từ 35/52/76/98 trên bass 105; có onset đồng thời và lệch nhau, lặp staccato, hợp âm rộng, chuyển legato, hai khoảng pedal ngắn/dài, nốt ngân qua biên 10 s và giai điệu chồng phần đệm. Mỗi đoạn có WAV, MIDI, thời điểm nhả phím và sounding end riêng. Cùng sampler với 09B, khác bản diễn. 128 nốt từ holdout 09B chỉ dùng làm hồi quy. [Protocol](tests/phase09c-protocol.md) · [Khóa cấu hình/mã](tests/phase09c-locked.json) · [Manifest bốn đoạn](tests/phase09c-fixtures/manifest.json)

Ba đoạn piano cơ gồm 15 giây đầu của **ba bản diễn riêng tác phẩm Sonata số 9 của Scriabin**. Tên file khác các bản diễn đã đo ở 09/09B. Đã đối chiếu từng định danh ở cả CSV v2 (đời dataset được repo training hướng dẫn) lẫn v3 và chọn bản thuộc test ở cả hai. Sự trùng tác phẩm giới hạn khả năng khái quát sang tiết mục khác. Không có manifest từng batch của lần training checkpoint để xác minh độc lập lịch sử của từng tệp. Nguồn raw được tải theo HTTP range vào thư mục tạm; bản phân phối Studio không chứa corpus. [MAESTRO và license CC BY-NC-SA 4.0](https://magenta.tensorflow.org/datasets/maestro) · [Manifest nguồn và hash](tests/phase09c-acoustic-manifest.json)

Các điểm sau dùng cùng evaluator. Ghép một-một, đúng pitch, onset ≤50 ms, offset ≤max(50 ms, 20% trường độ). MAE và bias tính trên cặp khớp onset. Dấu dương là kết thúc muộn. Velocity là MAE tuyệt đối theo đơn vị MIDI 1–127. Pedal down/up ghép độc lập trong 50 ms. Dùng nguyên bản model, không thêm hậu xử lý D sau khi xem holdout. [Toàn bộ kết quả từng đoạn, nhãn và chỉ số ghép](tests/phase09c-scores.json)

## Điểm số theo tập

A = Basic Pitch gốc, B = Piano Clean, C = High-resolution FP32 CPU. Bốn cột thời gian tính bằng ms. F1 cuối phím và cuối âm yêu cầu ghép cả onset lẫn offset.

| Tập | Model | TP/FP/FN | P | R | F1 micro | F1 macro | F1 cuối phím | F1 cuối âm | Onset MAE | Dur MAE | Offset MAE | Bias | Vel MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WAV chuẩn | A | 30/11/0 | 0.7317 | 1.0000 | 0.8451 | 0.8451 | 0.0000 | 0.0000 | 11.7 | 317.9 | 329.5 | 329.5 | 14.1 |
| WAV chuẩn | B | 30/3/0 | 0.9091 | 1.0000 | 0.9524 | 0.9524 | 0.3175 | 0.3175 | 12.0 | 234.0 | 237.3 | -35.6 | 11.3 |
| WAV chuẩn | C | 30/3/0 | 0.9091 | 1.0000 | 0.9524 | 0.9524 | 0.0000 | 0.0000 | 8.2 | 1058.5 | 1066.7 | 1066.7 | 24.6 |
| Ca riêng | A | 15/4/1 | 0.7895 | 0.9375 | 0.8571 | 0.8571 | 0.0000 | 0.0000 | 13.2 | 655.2 | 663.5 | 542.1 | 15.9 |
| Ca riêng | B | 15/1/1 | 0.9375 | 0.9375 | 0.9375 | 0.9375 | 0.4375 | 0.4375 | 13.9 | 197.2 | 195.6 | -12.2 | 14.5 |
| Ca riêng | C | 15/0/1 | 1.0000 | 0.9375 | 0.9677 | 0.9677 | 0.0000 | 0.0000 | 10.0 | 862.0 | 872.1 | 872.1 | 26.5 |
| 09B cũ | A | 127/53/1 | 0.7056 | 0.9922 | 0.8247 | 0.8256 | 0.0325 | 0.0325 | 12.3 | 503.0 | 513.6 | 480.6 | 12.3 |
| 09B cũ | B | 125/12/3 | 0.9124 | 0.9766 | 0.9434 | 0.9439 | 0.0906 | 0.1057 | 12.5 | 337.8 | 344.4 | 220.1 | 10.8 |
| 09B cũ | C | 127/8/1 | 0.9407 | 0.9922 | 0.9658 | 0.9663 | 0.0076 | 0.0076 | 8.1 | 904.2 | 912.2 | 911.6 | 21.7 |
| Holdout mới | A | 96/43/12 | 0.6906 | 0.8889 | 0.7773 | 0.7795 | 0.1215 | 0.1377 | 12.9 | 425.0 | 435.0 | 402.9 | 13.1 |
| Holdout mới | B | 92/8/16 | 0.9200 | 0.8519 | 0.8846 | 0.8854 | 0.1058 | 0.1058 | 12.8 | 295.3 | 300.8 | 163.6 | 11.1 |
| Holdout mới | C | 107/14/1 | 0.8843 | 0.9907 | 0.9345 | 0.9363 | 0.0000 | 0.0000 | 9.1 | 856.7 | 865.2 | 865.2 | 15.8 |
| Piano cơ | A | 110/59/15 | 0.6509 | 0.8800 | 0.7483 | 0.7482 | 0.2381 | 0.3673 | 9.0 | 570.3 | 572.1 | 62.4 | 40.0 |
| Piano cơ | B | 112/7/13 | 0.9412 | 0.8960 | 0.9180 | 0.9178 | 0.2049 | 0.2295 | 8.2 | 519.6 | 520.9 | -165.3 | 41.8 |
| Piano cơ | C | 125/4/0 | 0.9690 | 1.0000 | 0.9843 | 0.9831 | 0.2126 | 0.6850 | 3.5 | 1261.5 | 1261.9 | 1062.9 | 2.4 |

| Tập | Đoạn | F1 A | F1 B | F1 C | C · cuối phím | C · cuối âm | C · dur MAE ms | C · vel MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 09B cũ | 39401 | 0.8052 | 0.9538 | 0.9846 | 0.0308 | 0.0308 | 1189.5 | 26.4 |
| 09B cũ | 39402 | 0.8649 | 0.9697 | 0.9412 | 0.0000 | 0.0000 | 751.7 | 21.3 |
| 09B cũ | 39403 | 0.8421 | 0.9697 | 1.0000 | 0.0000 | 0.0000 | 952.5 | 19.4 |
| 09B cũ | 39404 | 0.7901 | 0.8824 | 0.9394 | 0.0000 | 0.0000 | 717.2 | 19.5 |
| Holdout mới | 57111 | 0.7812 | 0.8571 | 0.9153 | 0.0000 | 0.0000 | 746.4 | 14.4 |
| Holdout mới | 57112 | 0.7869 | 0.9020 | 0.9818 | 0.0000 | 0.0000 | 889.8 | 15.6 |
| Holdout mới | 57113 | 0.7077 | 0.8846 | 0.9630 | 0.0000 | 0.0000 | 804.2 | 17.4 |
| Holdout mới | 57114 | 0.8421 | 0.8980 | 0.8852 | 0.0000 | 0.0000 | 984.4 | 16.0 |
| Piano cơ | acoustic0 | 0.7273 | 0.9213 | 0.9892 | 0.1075 | 0.7527 | 1039.9 | 2.7 |
| Piano cơ | acoustic1 | 0.7767 | 0.9176 | 1.0000 | 0.1163 | 0.6977 | 1669.2 | 2.3 |
| Piano cơ | acoustic2 | 0.7407 | 0.9143 | 0.9600 | 0.4533 | 0.5867 | 1057.8 | 2.1 |

### Nốt khó và pedal

| Nốt chuẩn | A | B | C |
|---|---|---|---|
| Seed 39404 · MIDI 58, 12,701–13,141 s | 12,709–12,872 s | Bỏ sót | 12,708–13,990 s |
| Ca C4 yếu · MIDI 60 velocity 53, 13,000–13,620 s | Bỏ sót | Bỏ sót | 13,013–14,576 s, velocity 67 |
| Ca riêng C3 · MIDI 48 velocity 99, 0,000–0,550 s | 0,011–1,370 s | 0,011–0,661 s | Bỏ sót |

Cả hai nốt được khôi phục đều có offset muộn hơn nhãn. [MIDI quãng tám của C](tests/phase09c-output/39404-C/output.mid) · [MIDI ca C4 yếu](tests/phase09c-output/challenge-C/output.mid) · [Matching theo nốt](tests/phase09c-scores.json)


| Tập | Nhóm nốt theo lịch MIDI | A khớp | B khớp | C khớp |
| --- | --- | --- | --- | --- |
| Holdout mới | accompaniment | 4/4 | 4/4 | 4/4 |
| Holdout mới | boundary | 4/4 | 4/4 | 4/4 |
| Holdout mới | legato | 19/20 | 20/20 | 20/20 |
| Holdout mới | octave | 23/24 | 23/24 | 24/24 |
| Holdout mới | pedal | 16/16 | 16/16 | 16/16 |
| Holdout mới | repeat | 16/16 | 16/16 | 16/16 |
| Holdout mới | weak | 4/8 | 0/8 | 7/8 |
| Holdout mới | wide | 10/16 | 9/16 | 16/16 |
| 09B cũ | octave | 8/8 | 7/8 | 8/8 |
| 09B cũ | repeat | 16/16 | 16/16 | 16/16 |
| Ca riêng | octave | 2/2 | 2/2 | 2/2 |
| Ca riêng | repeated | 3/3 | 3/3 | 3/3 |
| Ca riêng | singleC3 | 1/1 | 1/1 | 0/1 |
| Ca riêng | softUpper | 1/2 | 1/2 | 2/2 |

| Tập | Model | Down TP/FP/FN | Down P/R/F1 | Up TP/FP/FN | Up P/R/F1 |
| --- | --- | --- | --- | --- | --- |
| WAV chuẩn | A | 0/0/0 | — / — / — | 0/0/0 | — / — / — |
| WAV chuẩn | B | 0/0/0 | — / — / — | 0/0/0 | — / — / — |
| WAV chuẩn | C | 0/10/0 | 0.000 / — / 0.000 | 0/10/0 | 0.000 / — / 0.000 |
| Holdout mới | A | 0/0/8 | — / 0.000 / 0.000 | 0/0/8 | — / 0.000 / 0.000 |
| Holdout mới | B | 0/0/8 | — / 0.000 / 0.000 | 0/0/8 | — / 0.000 / 0.000 |
| Holdout mới | C | 0/35/8 | 0.000 / 0.000 / 0.000 | 0/35/8 | 0.000 / 0.000 / 0.000 |
| Piano cơ | A | 0/0/36 | — / 0.000 / 0.000 | 0/0/35 | — / 0.000 / 0.000 |
| Piano cơ | B | 0/0/36 | — / 0.000 / 0.000 | 0/0/35 | — / 0.000 / 0.000 |
| Piano cơ | C | 23/12/13 | 0.657 / 0.639 / 0.648 | 28/7/7 | 0.800 / 0.800 / 0.800 |

Dấu — chỉ mẫu số bằng 0. C khớp pedal trên piano cơ tốt hơn trên sample Salamander. Trên WAV chuẩn 30 nốt không có CC64, cả 10 cặp down/up của C đều là FP. Nốt bị thiếu trong ca riêng của C là MIDI 48, onset đúng 0,000 s. Kiểm định này xác định mất onset ở đầu bản, chưa đủ để quy kết cho padding. Nhóm “weak” ở holdout mới chỉ đếm tiếng cao yếu; nhóm “octave” chứa các nốt còn lại của những hợp âm đó. Nốt giữ qua biên 10 s đã được phát hiện ở cả bốn seed.

## Thử trên ứng dụng thật

Baseline chạy trong bản sao trước 09C với môi trường và model Basic Pitch đã cài. 133 test frontend, 24 backend và 39 browser đều đạt. Bộ AI có 4 test kỹ thuật và 6 hệ thống. Có thêm 10/11 ca chất lượng của 09B đạt; ca C4 yếu trên bass mạnh vẫn đỏ với Piano Clean. Smoke trực tiếp start.cmd, PCM, kiểm thử timeout/crash/cache, seek, stop, nốt lặp và held note khi pedal-up, pedal mở cuối bài, manual/playback sustain độc lập đều có trong bộ hồi quy. [Hồi quy cuối 196/196](tests/phase09c-final-regression.log) · [Baseline](tests/phase09c-baseline-regression.log) · [AI](tests/phase09c-baseline-ai.log) · [Launcher](tests/phase09c-baseline-launcher.log)

Ba kiểm thử mới đạt 3/3. Đã thử thiếu checkpoint, checkpoint sai hash, chọn CUDA trong môi trường CPU, cùng luồng nhập MIDI có CC64 từ model C vào thư viện → Falling → Wait → Game. Trong lúc một tiến trình High-resolution thực đang suy luận, Edge vẫn phát PCM khi chơi thủ công. Hủy tiến trình trước khi công bố MIDI và lưu Game theo đúng SHA-256 của MIDI đã nhập. RMS Falling 0,002293, manual 0,009945, không có page error. Đã đo tín hiệu số trên dist, chưa đánh giá bằng nghe loa. Chế độ thử nghiệm C chưa có job production nên chưa thể xác nhận cache, progress, resume hay crash recovery dành riêng cho C. [Log 3 test](tests/phase09c-final-system.log) · [PCM và định danh MIDI](tests/phase09c-playback.json)

<!-- measured-performance -->
## Hiệu năng trên laptop

Intel Core i5-12500H, 31,7 GiB RAM, RTX 3060 Laptop 6 GiB, driver 610.62. Mỗi lượt chạy nguội tạo tiến trình mới. Lượt warm tái dùng model trong cùng tiến trình. Peak RAM là working set lớn nhất trong tiến trình. Số liệu commit dùng để áp trần 1.536 MiB được ghi riêng trong JSON. Thời gian tính bằng giây; RTF là wall chia thời lượng audio. N là số phép đo hoàn thành ở từng chế độ. Wall nguội tính cả tạo và kết thúc tiến trình, vì vậy có thể lớn hơn tổng thời gian của các công đoạn. Với A/B, CPU là thời gian CPU cho decode, inference và xuất MIDI sau bước nạp model. Với C, CPU nguội bao gồm cả nạp model.

| Model | Audio s | Mode | N | Wall median (min–max) s | Load | Decode | Inference | Post | CPU s | Max MiB | RTF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 10 | cold | 3 | 0.75 (0.75–0.83) | 0.108 | 0.013 | 0.142 | 0.007 | 0.234 | 116.7 | 0.075 |
| A | 10 | warm | 3 | 0.16 (0.16–0.16) | 0.000 | 0.010 | 0.140 | 0.006 | 0.250 | 121.7 | 0.016 |
| B | 10 | cold | 3 | 0.76 (0.74–0.77) | 0.110 | 0.012 | 0.141 | 0.005 | 0.250 | 113.4 | 0.076 |
| B | 10 | warm | 3 | 0.15 (0.15–0.16) | 0.000 | 0.010 | 0.141 | 0.004 | 0.250 | 121.1 | 0.015 |
| A | 30 | cold | 3 | 1.05 (1.05–1.08) | 0.117 | 0.033 | 0.380 | 0.021 | 0.641 | 127.7 | 0.035 |
| A | 30 | warm | 3 | 0.43 (0.43–0.44) | 0.000 | 0.031 | 0.377 | 0.021 | 0.656 | 141.4 | 0.014 |
| B | 30 | cold | 3 | 1.12 (1.03–1.12) | 0.118 | 0.033 | 0.392 | 0.015 | 0.672 | 127.6 | 0.037 |
| B | 30 | warm | 3 | 0.43 (0.42–0.44) | 0.000 | 0.030 | 0.389 | 0.015 | 0.672 | 140.6 | 0.014 |
| A | 60 | cold | 3 | 1.52 (1.48–1.57) | 0.110 | 0.064 | 0.759 | 0.053 | 1.328 | 157.8 | 0.025 |
| A | 60 | warm | 3 | 0.85 (0.85–0.86) | 0.000 | 0.062 | 0.741 | 0.052 | 1.312 | 172.0 | 0.014 |
| B | 60 | cold | 3 | 1.50 (1.44–1.50) | 0.106 | 0.063 | 0.756 | 0.040 | 1.328 | 157.8 | 0.025 |
| B | 60 | warm | 3 | 0.91 (0.85–0.92) | 0.000 | 0.062 | 0.810 | 0.039 | 1.344 | 171.7 | 0.015 |
| A | 180 | cold | 3 | 3.70 (3.66–3.77) | 0.116 | 0.198 | 2.337 | 0.502 | 4.500 | 279.2 | 0.021 |
| A | 180 | warm | 3 | 3.80 (3.41–3.89) | 0.000 | 0.216 | 2.997 | 0.468 | 5.453 | 300.8 | 0.021 |
| B | 180 | cold | 3 | 3.64 (3.54–3.83) | 0.116 | 0.195 | 2.364 | 0.430 | 4.469 | 278.9 | 0.020 |
| B | 180 | warm | 3 | 3.58 (2.89–3.68) | 0.000 | 0.224 | 2.962 | 0.368 | 5.312 | 300.7 | 0.020 |
| A | 300 | cold | 3 | 6.38 (6.03–6.49) | 0.124 | 0.303 | 3.963 | 1.409 | 8.047 | 400.1 | 0.021 |
| A | 300 | warm | 3 | 5.77 (5.71–5.90) | 0.000 | 0.306 | 4.198 | 1.307 | 8.297 | 434.5 | 0.019 |
| B | 300 | cold | 3 | 6.17 (6.06–6.73) | 0.122 | 0.309 | 4.037 | 1.243 | 7.922 | 400.1 | 0.021 |
| B | 300 | warm | 3 | 5.66 (5.61–5.94) | 0.000 | 0.305 | 4.119 | 1.269 | 8.203 | 434.3 | 0.019 |
| C-cpu | 10 | cold | 3 | 10.70 (10.44–14.27) | 4.362 | 0.256 | 5.259 | 0.264 | 12.312 | 847.8 | 1.070 |
| C-cpu | 10 | warm | 3 | 6.79 (6.33–7.19) | 0.000 | 0.008 | 6.473 | 0.286 | 9.484 | 847.9 | 0.679 |
| C-cpu | 30 | cold | 3 | 37.13 (31.29–43.66) | 4.227 | 0.311 | 31.216 | 0.809 | 49.391 | 855.6 | 1.238 |
| C-cpu | 30 | warm | 3 | 34.55 (29.28–37.15) | 0.000 | 0.022 | 33.633 | 0.858 | 47.531 | 856.1 | 1.152 |
| C-cpu | 60 | cold | 3 | 73.72 (66.94–84.33) | 4.097 | 0.277 | 67.310 | 1.624 | 101.844 | 877.9 | 1.229 |
| C-cpu | 60 | warm | 3 | 61.86 (60.88–83.08) | 0.000 | 0.046 | 60.144 | 1.667 | 88.562 | 877.9 | 1.031 |
| C-cpu | 180 | cold | 3 | 182.28 (179.68–214.52) | 4.003 | 0.365 | 172.414 | 4.828 | 265.406 | 1029.3 | 1.013 |
| C-cpu | 180 | warm | 3 | 174.11 (174.03–180.49) | 0.000 | 0.134 | 169.341 | 4.649 | 257.312 | 1031.4 | 0.967 |

[A/B từng lượt](tests/phase09c-basic-bench.json) · [C CPU từng lượt và peak commit](tests/phase09c-cpu-bench.json) · [Min/median/max từng công đoạn](tests/phase09c-benchmark-summary.json)
<!-- end-performance -->

Tại lần kiểm tra sau khi phiên bị ngắt, CPU đã có đủ ba lượt nguội và ba lượt warm cho mỗi mốc 10, 30, 60 và 180 giây. Tiến trình CPU 300 giây và thiết lập môi trường CUDA còn chạy nền. Chưa có kết quả xác nhận cho mốc CPU 300 giây, tốc độ CUDA hoặc peak VRAM. Các phép đo này không ảnh hưởng quyết định giữ 0.8.0.

## Tái hiện trên Windows

Các lệnh dưới đây chạy từ gốc dự án. Lệnh đầu xác minh nguồn pinned, checkpoint, PyTorch và phụ thuộc đã cài. Trên máy mới, thêm `--install` vào lệnh đầu để tải file theo manifest và cài wheel có hash vào môi trường CPU riêng. Model chỉ được tải khi gọi rõ thao tác cài. Chạy inference mẫu sang thư mục tạm để giữ riêng evidence đã bàn giao. Phép chấm lại MAESTRO cần ba đoạn nguồn trong thư mục tạm ghi ở manifest; có thể lấy lại đúng ba bản bằng `ai/specialized_corpus.py` trong môi trường Basic Pitch có kết nối mạng.

```powershell
.venv\Scripts\python.exe ai\specialized_setup.py
.ai-piano-env\Scripts\python.exe ai\specialized_reference.py tests\phase09-final.wav "$env:TEMP\phase09c-replay" --device cpu
```

Bản mã tạo fixture tại thời điểm đóng băng được lưu cùng manifest. Sau khi tạo dữ liệu, file gọi lại bộ sinh chỉ đổi thứ tự import theo Ruff. Mã nguồn thuật toán, tham số, WAV, MIDI và ground truth dùng để chấm giữ nguyên. [Bản sinh đã khóa](tests/phase09c-fixtures/generator.py.txt) · [Digest mã inference gốc](tests/phase09c-inference-source-hashes.json) · [Điều kiện nghiệm thu máy đọc được](tests/phase09c-gate.json)

## Phạm vi mã nguồn và rollback

Thử nghiệm nằm ở ai/specialized_reference.py, specialized_cuda.py, specialized_trials.py, specialized_bench.py, specialized_score.py, specialized_audit.py, specialized_corpus.py và specialized_plot.py. tests/specialized_fixture.py sinh nhãn và audio; tests/specialized_midi.mjs dùng parser/TempoMap của Studio; tests/specialized_system.py kiểm tra worker và playback. Các thư mục runtime tùy chọn được liệt kê trong .gitignore. Không nạp PyTorch hoặc checkpoint từ đường mở ứng dụng. Model, lockfile và runtime Basic Pitch được kiểm hash. Dữ liệu người dùng dùng SQLite v4. Có 0 hàng managed_media và 0 tệp media trong thư mục cá nhân lúc sao lưu.

ZIP trước 09C: `C:/work/AI-Piano-Studio-before-phase09c-20261130-154851.zip`, SHA-256 `3769f4e7b17990acabc373259dde9e04b228df877c993a487228155c0052d570`. DB: `C:/Users/operator\AppData\Local\AiPianoStudio\backups\before-phase09c-20261130-154851\studio.sqlite3`, SHA-256 `455aa51f1d554d8a731d3262cf3eb5a1340331e70ff679674946f77f4a863593`. SQLite quick_check đạt và 118 file evidence 09/09B còn nguyên. Để rollback, giải nén ZIP sang thư mục mới cạnh workspace. Nếu cần dùng snapshot DB, sao chép snapshot vào thư mục dữ liệu riêng, đặt PIANO_STUDIO_DATA tới đó và dùng start.cmd của bản khôi phục. Giữ riêng dữ liệu hiện hành để tránh mất các thay đổi sau backup. [Bản kê trước thử](tests/phase09c-backup.json) · [Kiểm tra sau thử](tests/phase09c-preservation.json)
