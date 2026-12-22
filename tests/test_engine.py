import numpy as np
import pytest

from qtclean import engine
from qtclean.mask import expand
from qtclean.pipeline import remove_objects


class FakeSession:
    """Giả lập máy có DirectML nhưng model chạy trên GPU bị lỗi."""

    def __init__(self, path, options=None, providers=()):
        self.providers = list(providers)

    def run(self, outputs, feeds):
        if self.providers[0] == "DmlExecutionProvider":
            raise RuntimeError("GPU khong chay duoc")
        return [feeds["image"] * 255]

    def get_providers(self):
        return self.providers


def test_engine_falls_back_to_cpu(monkeypatch, tmp_path):
    monkeypatch.setattr(engine.ort, "InferenceSession", FakeSession)
    monkeypatch.setattr(engine.ort, "get_available_providers",
                        lambda: ["DmlExecutionProvider", "CPUExecutionProvider"])
    inpainter = engine.LamaInpainter(tmp_path / "m.onnx")
    assert inpainter.device == "CPU"
    rgb = np.full((512, 512, 3), 100, np.uint8)
    assert np.array_equal(inpainter(rgb, np.zeros((512, 512), bool)), rgb)


def test_find_model_uses_environment(monkeypatch, tmp_path):
    p = tmp_path / engine.MODEL_NAME
    p.write_bytes(b"x")
    monkeypatch.setenv("QTCLEAN_MODEL", str(p))
    assert engine.find_model() == p


@pytest.mark.skipif(engine.find_model() is None, reason="chưa có model (python tools/get_model.py)")
def test_real_model_only_changes_mask():
    inpainter = engine.LamaInpainter(engine.find_model())
    y, x = np.mgrid[0:400, 0:600]
    img = np.dstack([x % 256, y % 256, (x + y) % 256]).astype(np.uint8)
    m = np.zeros((400, 600), bool)
    m[180:220, 280:320] = True
    dirty = img.copy()
    dirty[m] = 255
    out = remove_objects(dirty, m, inpainter, "fast")
    assert np.array_equal(out[~m], dirty[~m])
    assert np.abs(out[m].astype(int) - img[m]).mean() < 25  # vật trắng được thay bằng nền


@pytest.mark.skipif(engine.find_model() is None, reason="chưa có model (python tools/get_model.py)")
def test_real_model_fills_flat_background_when_mask_has_margin():
    """Mặt nạ trùng khít mép vật làm màu lấp bị tối; app phải nới mặt nạ (mask.MARGIN)."""
    inpainter = engine.LamaInpainter(engine.find_model())
    img = np.full((400, 600, 3), 90, np.uint8)
    obj = np.zeros((400, 600), bool)
    obj[180:220, 280:320] = True
    dirty = img.copy()
    dirty[obj] = 255
    out = remove_objects(dirty, expand(obj), inpainter, "fast")
    assert np.abs(out[obj].astype(int) - 90).mean() < 3
