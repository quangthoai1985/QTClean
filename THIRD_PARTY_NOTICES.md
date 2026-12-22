# Thông báo giấy phép của thành phần bên thứ ba

Mã nguồn QTClean phát hành theo giấy phép [MIT](LICENSE). Bản đóng gói có kèm các thành phần dưới đây, mỗi thành
phần giữ giấy phép riêng; văn bản đầy đủ nằm trong thư mục [`licenses/`](licenses/).

| Thành phần | Phiên bản | Giấy phép | Văn bản | Nguồn |
|---|---|---|---|---|
| LaMa (big-lama), bản ONNX của Carve | lama_fp32 | Apache-2.0 | `Apache-2.0.txt` | https://github.com/advimman/lama · https://huggingface.co/Carve/LaMa-ONNX |
| Qt 6 và Qt for Python (PySide6, Shiboken6) | 6.12.1 | LGPL-3.0 | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://download.qt.io/official_releases/QtForPython/ · https://download.qt.io/official_releases/qt/ |
| ONNX Runtime (DirectML) | 1.24.4 | MIT | `onnxruntime-MIT.txt`, `onnxruntime-third-party.txt` | https://github.com/microsoft/onnxruntime |
| Microsoft DirectML (`DirectML.dll`) | kèm ONNX Runtime | Microsoft Software License Terms | [xem trên NuGet](https://www.nuget.org/packages/Microsoft.AI.DirectML/1.15.4/License) | https://www.nuget.org/packages/Microsoft.AI.DirectML |
| OpenCV | 5.1.0.95 | Apache-2.0 (gói opencv-python: MIT) | `Apache-2.0.txt`, `opencv-python-MIT.txt`, `OpenCV-third-party.txt` | https://github.com/opencv/opencv-python |
| NumPy | 2.5.5 | BSD-3-Clause | `numpy.txt` | https://github.com/numpy/numpy |
| Pillow | 13.0.0 | MIT-CMU | `Pillow-MIT-CMU.txt` | https://github.com/python-pillow/Pillow |
| Python (trình thông dịch và thư viện chuẩn) | 3.14 | PSF-2.0 | `Python-PSF-2.0.txt` | https://www.python.org/downloads/source/ |
| PyInstaller (trình khởi động) | 6.22.3 | GPL-2.0 kèm ngoại lệ cho phép phân phối | `PyInstaller-bootloader.txt` | https://github.com/pyinstaller/pyinstaller |

## Thay đổi đối với model

Tệp `lama_fp32_dml.onnx` là bản `lama_fp32.onnx` của Carve đã được viết lại 144 phép MatMul (rank 5) thành
Squeeze – Transpose – MatMul – Unsqueeze để chạy được trên DirectML. Trọng số không đổi. Cách tạo lại:
`python tools/get_model.py`.

## Ghi chú về Qt / PySide6 (LGPL-3.0)

QTClean dùng Qt và PySide6 nguyên bản, không sửa đổi, liên kết động: các tệp `Qt6*.dll` và `pyside6*.dll` trong
`_internal\PySide6` có thể được thay bằng bản bạn tự build. FFmpeg đi kèm OpenCV đã được gỡ khỏi bản đóng gói.
