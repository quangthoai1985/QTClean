# QTClean

Xoá đối tượng nhỏ trong ảnh (logo, dấu, chi tiết thừa) bằng cách tô brush. Chạy hoàn toàn trên máy, không tốn
phí, không gửi ảnh đi đâu. Mã nguồn mở theo giấy phép [MIT](LICENSE).

*QTClean is a free, offline Windows app that removes small objects from photos: paint over them with a brush and
LaMa inpainting fills the gap. The interface is in Vietnamese.*

> **Bản thử nghiệm (beta).** Hãy giữ ảnh gốc và xem lại kết quả trước khi dùng.

![Tô vật cần xoá (trên) và kết quả (dưới)](docs/images/man_hinh.png)

## Tính năng

- **Chỉ sửa đúng vùng tô.** Mọi pixel ngoài vùng tô giữ nguyên như ảnh gốc.
- **Giữ nền trong suốt.** Vùng xoá trên nền trong suốt vẫn trong suốt.
- **Xuất PNG không mất dữ liệu**, giữ hồ sơ màu và DPI. Không ghi đè ảnh gốc.
- **Xử lý hàng loạt:** tô riêng từng ảnh rồi xử lý một lượt, hoặc dùng một vùng tô cho mọi ảnh (logo cùng vị trí).
- **Chạy bằng GPU** qua DirectML (NVIDIA, AMD, Intel); máy không có GPU phù hợp thì chạy bằng CPU.

## Tải và cài

Vào trang [Releases](https://github.com/quangthoai1985/QTClean/releases), chọn một trong hai:

| Tệp | Dùng khi |
|---|---|
| `QTClean-<phiên bản>-setup.exe` | Cài như phần mềm bình thường, không cần quyền quản trị |
| `QTClean-<phiên bản>-win64.zip` | Bản portable: giải nén rồi chạy `QTClean\QTClean.exe` |

Yêu cầu: Windows 10 (1809 trở lên) hoặc 11, 64-bit; khoảng 500 MB đĩa trống.

Ứng dụng chưa ký số nên Windows SmartScreen có thể cảnh báo: bấm **More info → Run anyway**. Có thể đối chiếu
tệp tải về với `SHA256SUMS.txt` kèm theo bản phát hành.

## Dùng nhanh

1. **Mở ảnh** hoặc **Mở thư mục** (hoặc kéo thả vào cửa sổ).
2. Chỉnh cỡ brush (`[` `]`) và tô kín vật cần xoá.
3. Bấm **Xoá đối tượng** (`Enter`), giữ nút **xem ảnh gốc** để so sánh.
4. Bấm **Lưu PNG** (`Ctrl+S`). Mặc định lưu vào thư mục con `QTClean` cạnh ảnh gốc.

Chi tiết, xử lý hàng loạt và mẹo: [docs/HUONG_DAN.md](docs/HUONG_DAN.md).

## Giới hạn

- Làm cho **vật nhỏ**. Vùng xoá rộng từ khoảng 300 px trở lên sẽ bị nhoè vì model làm việc ở 512 px.
- Không tạo nội dung theo mô tả và không tự nhận diện vật cần xoá.
- Chưa hỗ trợ ảnh 16 bit/kênh.
- Ảnh PNG xuất ra không còn nhãn nguồn gốc C2PA nếu ảnh gốc có.
- Chất lượng mới được đo trên ít ảnh; ảnh chụp người và chữ chưa được thử kỹ.

Bạn chịu trách nhiệm về quyền sử dụng ảnh. Đừng dùng công cụ này để gỡ dấu bản quyền của người khác.

## Chạy từ mã nguồn

Cần Python 3.14 (bản 3.15 chưa có ONNX Runtime).

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

```powershell
.venv\Scripts\python tools\get_model.py
```

```powershell
.venv\Scripts\python run_qtclean.py
```

`get_model.py` tải model LaMa (khoảng 200 MB), kiểm SHA-256 và chuyển sang dạng chạy được trên DirectML.

Kiểm thử: `.venv\Scripts\python -m pytest`. Đóng gói: `build.bat` (cần
[Inno Setup 6](https://jrsoftware.org/isinfo.php)) → thư mục `dist\`.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `qtclean/pipeline.py` | Cắt ô quanh vùng tô, chạy model, ghép chỉ vào vùng tô, dựng lại kênh trong suốt |
| `qtclean/engine.py` | LaMa trên ONNX Runtime (DirectML, dự phòng CPU) |
| `qtclean/mask.py`, `batch.py`, `imageio.py` | Brush, xử lý hàng loạt, đọc/ghi ảnh |
| `qtclean/ui/` | Giao diện PySide6 |
| `tools/` | Lấy model, biểu tượng, giấy phép, đóng gói |

Thiết kế và số đo lựa chọn pipeline: [tài liệu thiết kế](docs/superpowers/specs/2026-12-23-qtclean-design.md).

## Ghi công

Lấp nền bằng [LaMa](https://github.com/advimman/lama) (Suvorov và cộng sự, Apache-2.0), bản ONNX của
[Carve](https://huggingface.co/Carve/LaMa-ONNX). Giấy phép các thành phần:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
