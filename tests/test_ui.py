import os
import time

import numpy as np
import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from qtclean.imageio import load_image  # noqa: E402
from qtclean.mask import expand  # noqa: E402
from qtclean.ui.main_window import MainWindow  # noqa: E402


def fill_white(rgb, hole):
    out = rgb.copy()
    out[hole] = 255
    return out


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def wait(condition, timeout=10):
    end = time.time() + timeout
    while not condition():
        assert time.time() < end, "quá thời gian chờ"
        QApplication.processEvents()
        time.sleep(0.01)


@pytest.fixture
def window(app):
    w = MainWindow(inpaint_factory=lambda: (fill_white, "giả lập"))
    w.resize(1100, 760)
    w.show()
    wait(lambda: w.ready)
    yield w
    w.close()


def make(path, size):
    Image.new("RGB", size, (10, 20, 30)).save(path)
    return path


def stroke(window, start, end):
    """Kéo chuột trên canvas, toạ độ theo pixel ảnh."""
    canvas = window.canvas
    a, b = (canvas.to_widget(*p).toPoint() for p in (start, end))
    QTest.mousePress(canvas, Qt.LeftButton, Qt.NoModifier, a)
    QTest.mouseMove(canvas, QPoint((a.x() + b.x()) // 2, (a.y() + b.y()) // 2))
    QTest.mouseMove(canvas, b)
    QTest.mouseRelease(canvas, Qt.LeftButton, Qt.NoModifier, b)


def test_paint_preview_save_flow(window, tmp_path):
    src = make(tmp_path / "a.png", (400, 300))
    window.add_paths([src])
    window.brush.setValue(20)
    stroke(window, (100, 100), (200, 100))
    mask = window.current.mask.copy()
    assert mask[100, 150] and not mask[200, 150]
    assert not window.save_button.isEnabled()
    window.remove_current()
    wait(lambda: window.current.result is not None and not window.busy)
    changed = (window.current.result != load_image(src)[0]).any(axis=2)
    assert changed.any() and not changed[~expand(mask)].any()
    window.save_current()
    saved = tmp_path / "QTClean" / "a.png"
    assert saved.is_file() and load_image(saved)[0][100, 150, 0] >= 245


def test_undo_restores_mask(window, tmp_path):
    window.add_paths([make(tmp_path / "a.png", (400, 300))])
    stroke(window, (50, 50), (60, 50))
    first = window.current.mask.copy()
    stroke(window, (300, 200), (310, 200))
    both = window.current.mask.copy()
    window.undo()
    assert np.array_equal(window.current.mask, first)
    window.redo()
    assert np.array_equal(window.current.mask, both)
    window.clear_mask()
    assert not window.current.mask.any()


def test_process_all_with_shared_mask(window, tmp_path):
    a, b = make(tmp_path / "a.png", (400, 300)), make(tmp_path / "b.png", (800, 500))
    window.out_dir = tmp_path / "ra"
    window.add_paths([tmp_path])  # mở cả thư mục
    assert [d.path for d in window.documents] == [a, b]
    window.brush.setValue(20)
    stroke(window, (380, 280), (385, 280))
    window.shared.setChecked(True)
    window.process_all()
    wait(lambda: not window.busy)
    assert load_image(tmp_path / "ra" / "a.png")[0][280, 382, 0] >= 245
    assert load_image(tmp_path / "ra" / "b.png")[0][480, 782, 0] >= 245
    assert load_image(tmp_path / "ra" / "b.png")[0][280, 382, 0] == 10


def test_overlay_returns_after_switching_image(window, tmp_path):
    window.add_paths([make(tmp_path / "a.png", (400, 300)), make(tmp_path / "b.png", (400, 300))])
    stroke(window, (100, 100), (120, 100))
    window.remove_current()
    wait(lambda: not window.busy)
    assert not window.canvas.show_overlay  # đang xem kết quả
    window.list.setCurrentRow(1)
    assert window.canvas.show_overlay


def test_click_outside_image_keeps_result(window, tmp_path):
    window.add_paths([make(tmp_path / "a.png", (400, 300))])
    stroke(window, (100, 100), (120, 100))
    window.remove_current()
    wait(lambda: not window.busy)
    stroke(window, (-60, 150), (-55, 150))  # vùng xám ngoài ảnh
    assert window.current.result is not None
