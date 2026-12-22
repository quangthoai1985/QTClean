# QTClean - thiết kế app xóa đối tượng nhỏ trong ảnh

Trạng thái: **pipeline đã đo và chốt**; phần giao diện là đề xuất, chờ duyệt. Chưa viết app.

## Mục đích

Xóa vật nhỏ (logo, dấu, chi tiết thừa) bằng brush, trên máy, không tốn phí, xử lý hàng loạt.

**Mục tiêu:** chỉ sửa vùng tô; giữ nền trong suốt; xuất PNG không mất dữ liệu; giao diện đơn giản.
**Không làm:** tạo nội dung mới theo mô tả (diffusion); tự nhận diện vật cần xóa; xóa vùng rất lớn.

## Các hướng đã cân nhắc

| Hướng | Kết quả |
|---|---|
| A. LaMa (ONNX) + quy trình tự viết | **Chọn.** Đúng điểm ảnh nhất, giữ được độ nét, nối được đường nét |
| B. Diffusion (SD 1.5 / SDXL) | Không thử: phải tải vài GB, chậm, dễ vẽ thêm vật lạ; vật nhỏ không cần |
| C. Thuật toán cổ điển | Đã thử Telea, Navier-Stokes, ShiftMap, FSR, biharmonic: nhoè hoặc sai cấu trúc |

## Pipeline đã chốt (`spike/pipeline.py`)

1. Đọc ảnh, xoay theo EXIF, giữ ICC và DPI. PNG 16-bit: từ chối, không âm thầm hạ xuống 8-bit.
2. Tách nét brush thành từng vùng (cách nhau dưới khoảng 24 px thì gộp).
3. Mỗi vùng cắt một ô vuông: `max(256, min(512, 3*cỡ_vùng), 1.6*cỡ_vùng + 16)`, đẩy vào trong ảnh.
4. Chỉ khi vùng tô chạm mép vật thể trên nền trong suốt: lan màu viền vào pixel trong suốt (ảnh đưa vào model).
5. Phóng ô lên 512 x 512, che mọi nét brush nằm trong ô, chạy LaMa trên GPU.
   - "Chất lượng cao": chạy 4 hướng lật; tông màu lấy trung bình, chi tiết lấy từ lần gốc (Gaussian sigma 3).
   - "Nhanh": 1 lần.
6. Thu về cỡ ô, **chỉ ghi vào pixel trong vùng tô**, mép cứng (không feather).
7. Kênh trong suốt (chế độ Tự động): xung quanh toàn 0 hoặc toàn 255 thì đặt đúng giá trị đó; còn lại cho LaMa dựng lại.
   Hai chế độ khác: Giữ nguyên, Xóa thành trong suốt.
8. Lưu PNG mức nén 6.

## Số đo

Cách đo: dán đúng dấu sao (cùng hình, cùng độ mờ) lên vùng sạch, xóa, so với ảnh gốc.
PSNR và SSIM càng cao càng tốt; "độ nét" 1,00 là bằng gốc.

| Cấu hình (40 vị trí, ảnh lâu đài) | PSNR | SSIM | Độ nét | Thời gian |
|---|---|---|---|---|
| **Bản chốt, chất lượng cao** | 27,91 | 0,705 | 0,93 | 1,0 s |
| **Bản chốt, nhanh** | 27,59 | 0,694 | 0,94 | 0,28 s |

So sánh giữa các engine (brush rộng 6 px, feather 2 - khác điều kiện với bảng trên):

| Engine | PSNR | SSIM | Độ nét |
|---|---|---|---|
| LaMa ô 256 | 27,09 | 0,672 | 0,92 |
| LaMa ô 512 | 26,33 | 0,638 | 0,97 |
| LaMa ô 768 (phải thu nhỏ) | 26,08 | 0,610 | 0,62 |
| FSR | 25,84 | 0,602 | 0,40 |
| MI-GAN ô 256 | 25,19 | 0,560 | 1,03 |
| Telea | 24,22 | 0,500 | 0,26 |
| ShiftMap | 23,31 | 0,457 | 0,90 |

Kênh trong suốt (30 vị trí, sai số alpha trên thang 255): LaMa 8,8; Telea 19,0; giữ nguyên 39,1.

Đã thử và loại:
- **Feather:** giúp trên lỗ khoét giả nhưng không giúp khi có logo thật.
- **Nới mask chỉ cho model:** kém hơn khoảng 1 dB.
- **TTA trung bình thuần:** độ nét còn 0,68.
- **Thêm hạt nhiễu, chỉnh màu:** không cải thiện PSNR.
- **Gộp mọi vùng vào một ô:** độ nét còn 0,16 khi hai vùng ở xa nhau.

Số liệu gốc: `Test/results/bench_*.json`. Kết quả trên ảnh thật: `Test/results/final/`.

## Model và GPU

- `models/lama_fp32.onnx` (Carve/LaMa-ONNX, Apache-2.0) **lỗi trên DirectML**.
  `spike/make_lama_dml.py` viết lại 144 node MatMul rank-5, tạo `lama_fp32_dml.onnx`:
  lệch bản gốc tối đa 0,01/255; GTX 1660 mất 0,27 s mỗi ô, CPU mất 2,4 s. App chỉ cần file này.
- Lần nạp model đầu tiên mất khoảng 10 s: app nạp nền khi khởi động.
- MI-GAN không dùng trong app.

## Giới hạn đã biết

- Brush ôm sát đúng mép vật sẽ để lại viền. App tự nới 3 px và **hiển thị phần nới** trong lớp tô đỏ.
- Vùng lớn (khoảng 300 px trở lên) bị nhoè vì model làm việc ở 512 px.
- PNG xuất ra không còn nhãn C2PA (`caBX`) của ảnh gốc.
- Pixel trong suốt vẫn mang màu ẩn; phần ngoài nét brush không bị đụng tới.
- Số đo lấy từ hai ảnh test; loại ảnh khác (ảnh chụp người, chữ) chưa được thử.

## Đề xuất app (chờ duyệt)

- Python 3.14 (3.15 chưa có ONNX Runtime), PySide6, onnxruntime-directml, OpenCV, NumPy, Pillow; đóng gói PyInstaller.
- Một cửa sổ: danh sách ảnh bên trái; canvas nền caro ở giữa; thanh brush / tẩy / hoàn tác;
  chọn chế độ nền trong suốt và chất lượng (mặc định: Cao).
- Hàng loạt: (a) một mặt nạ cho cả thư mục, neo theo góc ảnh - hợp với logo cố định;
  (b) tô từng ảnh rồi "Xử lý tất cả" chạy nền.
- Xuất vào thư mục riêng, không ghi đè ảnh gốc theo mặc định.
- Người làm tự quyết: bố cục chi tiết, phím tắt, cách lưu mặt nạ.
