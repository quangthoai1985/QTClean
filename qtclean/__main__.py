"""Điểm vào: python -m qtclean [ảnh hoặc thư mục...]

--selftest <tệp.json>  nạp model, xoá thử trên ảnh tổng hợp, ghi kết quả (để kiểm tra bản đóng gói).
"""
import json
import logging
import os
import sys
import time
import traceback
from pathlib import Path

from qtclean import APP_NAME, __version__


def data_dir():
    path = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def selftest(report):
    import numpy as np

    from qtclean.engine import LamaInpainter, find_model
    from qtclean.pipeline import remove_objects

    data = {"ok": False, "version": __version__}
    try:
        start = time.time()
        inpainter = LamaInpainter(find_model())
        data.update(device=inpainter.device, load_seconds=round(time.time() - start, 2))
        y, x = np.mgrid[0:400, 0:600]
        img = np.dstack([x % 256, y % 256, (x + y) % 256, np.full_like(x, 255)]).astype(np.uint8)
        mask = np.zeros((400, 600), bool)
        mask[180:220, 280:320] = True
        dirty = img.copy()
        dirty[mask, :3] = 255
        start = time.time()
        out = remove_objects(dirty, mask, inpainter, "high")
        data["seconds"] = round(time.time() - start, 2)
        data["error_inside"] = round(float(np.abs(out[mask].astype(int) - img[mask]).mean()), 2)
        data["ok"] = bool(np.array_equal(out[~mask], dirty[~mask]) and data["error_inside"] < 25)
    except Exception:
        data["error"] = traceback.format_exc()
    Path(report).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if data["ok"] else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--selftest"]:
        return selftest(argv[1] if len(argv) > 1 else "selftest.json")

    logging.basicConfig(filename=data_dir() / "qtclean.log", level=logging.WARNING, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    from qtclean.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    icon = Path(__file__).resolve().parent / "assets" / "qtclean.ico"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))

    def report_crash(kind, value, tb):
        logging.getLogger(APP_NAME).error("Lỗi không lường trước", exc_info=(kind, value, tb))
        QMessageBox.critical(None, APP_NAME, f"{kind.__name__}: {value}\n\nChi tiết: {data_dir() / 'qtclean.log'}")

    sys.excepthook = report_crash
    window = MainWindow()
    window.show()
    window.add_paths(argv)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
