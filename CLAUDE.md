# QTClean - bàn giao cho lập trình viên / Agent

App Windows (Python 3.14 + PySide6) xoá đối tượng nhỏ bằng LaMa. Giao diện và tài liệu viết tiếng Việt.

## Lệnh

- Kiểm thử: `python -m pytest` (kiểm thử model thật tự bỏ qua nếu thiếu `models/`)
- Chạy: `python run_qtclean.py`
- Đóng gói: `build.bat [thư-mục]`; kiểm tra bản đóng gói: `QTClean.exe --selftest ketqua.json`

## Quy tắc không được phá

- Chỉ pixel trong mặt nạ được ghi (`qtclean/pipeline.py`); có kiểm thử.
- Không ghi đè tệp có sẵn (`qtclean/imageio.py: output_path`).
- Model chạy trên một luồng duy nhất (`qtclean/ui/worker.py`): DirectML không cho chạy song song.
- Đổi tham số pipeline (cỡ ô, cách ghép, feather...) phải đo lại; số đo hiện tại ở tài liệu thiết kế.

## Phát hành

1. Sửa `__version__` trong `qtclean/__init__.py`, ghi `CHANGELOG.md`.
2. `python -m pytest`, rồi `build.bat`.
3. Chạy `--selftest` từ bản đóng gói.
4. `gh release create v<phiên bản>` kèm bộ cài, zip, `SHA256SUMS.txt` (bản beta thêm `--prerelease`).

`Test/`, `spike/`, `models/` chỉ nằm trên máy, không đưa lên git.
