"""Model LaMa (ONNX): chạy trên GPU qua DirectML, lỗi thì chuyển sang CPU."""
import logging
import os
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort

MODEL_NAME = "lama_fp32_dml.onnx"
_log = logging.getLogger(__name__)


def find_model():
    """Biến môi trường QTCLEAN_MODEL, thư mục kèm bản đóng gói, rồi models/ của mã nguồn."""
    candidates = [os.environ.get("QTCLEAN_MODEL")]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.append(Path(bundle) / "models" / MODEL_NAME)
    candidates.append(Path(sys.executable).parent / "models" / MODEL_NAME)
    candidates.append(Path(__file__).resolve().parent.parent / "models" / MODEL_NAME)
    for c in candidates:
        if c and Path(c).is_file():
            return Path(c)
    return None


class LamaInpainter:
    """inpaint(rgb 512x512x3 uint8, hole 512x512 bool) -> rgb 512x512x3 uint8."""

    def __init__(self, path, prefer_gpu=True):
        self.path = str(path)
        if prefer_gpu and "DmlExecutionProvider" in ort.get_available_providers():
            try:
                self._open(["DmlExecutionProvider", "CPUExecutionProvider"])
                return
            except Exception:
                _log.exception("Không chạy được trên GPU, chuyển sang CPU")
        self._open(["CPUExecutionProvider"])

    def _open(self, providers):
        options = ort.SessionOptions()
        options.log_severity_level = 3
        options.enable_mem_pattern = False  # bắt buộc với DirectML
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self._session = ort.InferenceSession(self.path, options, providers=providers)
        # chạy thử: lỗi GPU thường chỉ lộ ra khi suy luận, không phải khi nạp
        self(np.zeros((512, 512, 3), np.uint8), np.zeros((512, 512), bool))
        self.device = ("GPU (DirectML)"
                       if self._session.get_providers()[0] == "DmlExecutionProvider" else "CPU")

    def __call__(self, rgb, hole):
        out = self._session.run(None, {
            "image": rgb.astype(np.float32).transpose(2, 0, 1)[None] / 255.0,
            "mask": hole.astype(np.float32)[None, None]})[0][0]
        return np.clip(out.transpose(1, 2, 0) + 0.5, 0, 255).astype(np.uint8)
