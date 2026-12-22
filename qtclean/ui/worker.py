"""Một luồng nền duy nhất cho model: DirectML không cho chạy song song trên một phiên."""
import logging
import threading

from PySide6.QtCore import QObject, Signal, Slot

from ..batch import run_batch
from ..engine import LamaInpainter, find_model
from ..mask import expand
from ..pipeline import Cancelled, remove_objects

_log = logging.getLogger(__name__)


def default_inpaint():
    """Trả về (hàm inpaint, tên thiết bị)."""
    path = find_model()
    if path is None:
        raise FileNotFoundError("Không tìm thấy tệp model. Chạy: python tools/get_model.py")
    inpainter = LamaInpainter(path)
    return inpainter, inpainter.device


class Worker(QObject):
    ready = Signal(str)                 # tên thiết bị
    load_failed = Signal(str)
    processed = Signal(object, object)  # document, ảnh kết quả
    failed = Signal(object, str)        # document, thông báo
    progress = Signal(int, int, object)
    finished = Signal()                 # hết một tác vụ (đơn lẻ hoặc cả lô)

    def __init__(self, factory=None):
        super().__init__()
        self._factory = factory or default_inpaint
        self._inpaint = None
        self.stop = threading.Event()

    @Slot()
    def load(self):
        try:
            self._inpaint, device = self._factory()
        except Exception as error:
            _log.exception("Không nạp được model")
            self.load_failed.emit(str(error))
        else:
            self.ready.emit(device)

    @Slot(object, object, object, str, str)
    def process(self, document, image, mask, quality, alpha_mode):
        try:
            out = remove_objects(image, expand(mask), self._inpaint, quality, alpha_mode, self.stop.is_set)
            self.processed.emit(document, out)
        except Cancelled:
            pass
        except Exception as error:
            _log.exception("Lỗi xử lý %s", document.path)
            self.failed.emit(document, str(error))
        finally:
            self.finished.emit()

    @Slot(object, object, str, str)
    def batch(self, jobs, out_dir, quality, alpha_mode):
        try:
            run_batch(jobs, self._inpaint, out_dir, quality, alpha_mode,
                      on_progress=self.progress.emit, should_stop=self.stop.is_set)
        finally:
            self.finished.emit()
