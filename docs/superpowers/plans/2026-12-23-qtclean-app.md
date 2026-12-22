# QTClean App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ứng dụng Windows xóa đối tượng nhỏ bằng brush, giữ nền trong suốt, xử lý hàng loạt, phát hành `v0.1.0-beta.1` trên GitHub.

**Architecture:** Lõi thuần Python (`imageio`, `mask`, `pipeline`, `batch`) không phụ thuộc giao diện; hàm inpaint được truyền vào nên kiểm thử chạy không cần model. Giao diện PySide6 gọi lõi trên một luồng nền duy nhất (model không chạy song song).

**Tech Stack:** Python 3.14, PySide6 6.12, onnxruntime-directml 1.24.4, NumPy, OpenCV headless, Pillow, pytest, PyInstaller 6.22, Inno Setup 6.

**Spec:** `docs/superpowers/specs/2026-12-23-qtclean-design.md`

**Phương thức thực hiện:** Native (tự làm trong phiên này). Người dùng đã yêu cầu làm trọn đến bản phát hành.

## Global Constraints

- Chỉ pixel trong mask được ghi; pixel ngoài giống hệt ảnh gốc.
- Giữ nền trong suốt; xuất PNG không mất dữ liệu (compress_level=6); giữ ICC, DPI; xoay theo EXIF.
- Ảnh trên 8 bit/kênh: từ chối, không âm thầm hạ xuống.
- Không bao giờ ghi đè ảnh gốc hay tệp đã có.
- Brush tự nới 3 px và hiển thị phần nới.
- Chữ trên giao diện và tài liệu: tiếng Việt.
- Không đưa lên git: `Test/`, `spike/`, `models/`, bản build.
- Repo công khai, giấy phép MIT.

## Review Focus

- Ảnh CMYK hoặc xám-có-alpha: PNG ra không mang hồ sơ màu lệch hệ.
- Chạy lại trên cùng thư mục, hoặc thư mục xuất trùng thư mục nguồn: không ghi đè.
- Tệp hỏng nằm giữa lô: báo lỗi tệp đó, các tệp khác vẫn xong.
- "Một vùng tô cho mọi ảnh" trên ảnh nhỏ hơn: cắt theo mép; không còn pixel nào thì báo bỏ qua.
- Máy không có GPU phù hợp: tự chạy bằng CPU.

---

### Task 1: Đọc/ghi ảnh và pipeline

**Files:** Create `qtclean/__init__.py`, `qtclean/imageio.py`, `qtclean/pipeline.py`, `tests/test_imageio.py`, `tests/test_pipeline.py`

**Interfaces (Produces):**
- `qtclean.__version__ = "0.1.0-beta.1"`
- `ImageInfo(icc_profile: bytes | None, dpi: tuple | None, gray: bool)`
- `load_image(path) -> tuple[np.ndarray, ImageInfo]` (uint8 HxWx3 hoặc HxWx4; `ValueError` nếu >8 bit)
- `save_png(path, img, info) -> None` (ghi qua tệp tạm rồi đổi tên)
- `output_path(src, out_dir) -> Path` (`<tên>.png`, trùng thì `<tên> (2).png`)
- `remove_objects(img, mask, inpaint, quality="high", alpha_mode="auto", should_stop=None) -> np.ndarray`, `inpaint(rgb512, hole512) -> rgb512`; `class Cancelled(Exception)`

- [ ] Viết kiểm thử chuyển từ `spike/test_pipeline.py` (inpaint giả tô một màu), thêm: `test_cmyk_drops_icc`, `test_output_path_never_reuses_existing_file`, `test_unicode_path_roundtrip`, `test_stop_raises_cancelled`
- [ ] Chạy `pytest tests -q` → FAIL (chưa có module)
- [ ] Chuyển `spike/pipeline.py` + `_cut`, `_ring`, `bleed` từ `spike/core.py`
- [ ] `pytest tests -q` → PASS
- [ ] Commit

### Task 2: Mask, lô ảnh, engine

**Files:** Create `qtclean/mask.py`, `qtclean/batch.py`, `qtclean/engine.py`, `tools/get_model.py`, `tests/test_mask.py`, `tests/test_batch.py`, `tests/test_engine.py`

**Interfaces (Produces):**
- `MARGIN = 3`; `expand(mask, margin=MARGIN)`; `paint(mask, p0, p1, radius, value)` (điểm là `(x, y)`)
- `Anchored(corner, dy, dx, patch)`; `anchor(mask) -> Anchored`; `place(anchored, shape) -> mask`
- `Job(path: Path, mask_for: Callable[[tuple[int, int]], np.ndarray])`
- `Result(path, ok: bool, output: Path | None, message: str)`
- `run_batch(jobs, inpaint, out_dir, quality, alpha_mode, on_progress=None, should_stop=None) -> list[Result]` (mask đã gồm phần nới ở trong `run_batch`)
- `find_model() -> Path`; `LamaInpainter(path, prefer_gpu=True)` với `.device` và `__call__`

- [ ] Kiểm thử: `test_anchor_place_keeps_corner_offset`, `test_place_on_smaller_image_clips`, `test_batch_continues_after_corrupt_file`, `test_batch_skips_when_mask_outside_image`, `test_batch_never_overwrites_source`, `test_engine_falls_back_to_cpu`, `test_real_model_only_changes_mask` (bỏ qua nếu thiếu model)
- [ ] FAIL → viết mã → PASS → commit

### Task 3: Giao diện

**Files:** Create `qtclean/ui/{__init__,canvas,main_window,worker}.py`, `qtclean/__main__.py`, `run_qtclean.py`, `run.bat`, `tests/test_ui.py`

**Interfaces:** `main(argv=None) -> int`; `--selftest <tệp.json>` nạp model, xóa thử trên ảnh tổng hợp, ghi kết quả, thoát 0/1. `MainWindow(inpaint_factory=None)`.

**Bố cục:** thanh công cụ (Mở ảnh, Mở thư mục, Tô, Tẩy, cỡ brush, Hoàn tác, Làm lại, Xóa vùng tô); danh sách ảnh trái; canvas giữa; thanh dưới (Nền trong suốt, Chất lượng, "Dùng vùng tô này cho mọi ảnh", thư mục xuất, Xem ảnh gốc, Xóa ảnh này, Lưu, Xử lý tất cả, Dừng). Phím: `[` `]` cỡ brush, `E`/`B`, `Ctrl+Z/Y`, lăn chuột thu phóng, giữ Space hoặc chuột giữa để kéo.

- [ ] Kiểm thử (offscreen, inpaint giả): `test_paint_preview_save_flow`, `test_undo_restores_mask`, `test_process_all_with_shared_mask`
- [ ] FAIL → viết mã → PASS
- [ ] Chạy app thật trên hai ảnh trong `Test/` bằng sự kiện chuột giả lập, chụp màn hình, kiểm tra pixel ngoài vùng tô không đổi
- [ ] Commit

### Task 4: Đóng gói

**Files:** Create `tools/{make_icon,collect_licenses,build_release}.py`, `build.bat`, `installer.iss`, `installer/Vietnamese.isl`, `requirements.txt`, `requirements-dev.txt`

- [ ] `build_release.py --out <dir>`: PyInstaller (kèm `lama_fp32_dml.onnx` và `licenses/`), zip portable, Inno Setup, `SHA256SUMS.txt`
- [ ] Chạy `QTClean.exe --selftest` từ bản portable và bản cài → `ok: true`
- [ ] Commit

### Task 5: Tài liệu

**Files:** Create `README.md`, `docs/HUONG_DAN.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CLAUDE.md`, `docs/images/man_hinh.png`, `.gitignore`, `.gitattributes`; Modify tài liệu thiết kế (trạng thái, đường dẫn mã)

- [ ] Ảnh minh họa tạo bằng hình vẽ tổng hợp, không dùng ảnh trong `Test/`
- [ ] Commit

### Task 6: GitHub và phát hành

- [ ] `gh repo create QTClean --public --source . --push`
- [ ] `gh release create v0.1.0-beta.1 --prerelease` kèm bộ cài, zip, `SHA256SUMS.txt`
- [ ] Tải lại asset, đối chiếu SHA-256, chạy selftest; xem lại danh sách tệp trên repo
