"""Trạng thái của một ảnh đang mở: nét tô, lịch sử hoàn tác, kết quả xem trước."""
from pathlib import Path

import numpy as np

HISTORY_LIMIT = 30


def _pack(mask):
    return mask.shape, np.packbits(mask)


def _unpack(packed):
    shape, bits = packed
    return np.unpackbits(bits, count=shape[0] * shape[1]).reshape(shape).astype(bool)


class Document:
    def __init__(self, path):
        self.path = Path(path)
        self.status = ""            # "" | "painted" | "saved" | "error"
        self.mask = None            # bool HxW khi ảnh đang hiển thị
        self.result = None          # ảnh đã xoá, chưa chắc đã lưu
        self._stored = None
        self._undo, self._redo = [], []

    def open(self, shape):
        """Ảnh được chọn: lấy lại nét tô đã lưu (nếu cùng cỡ)."""
        stored = self._stored
        if stored is not None and stored[0] == shape:
            self.mask = _unpack(stored)
        else:
            self.mask = np.zeros(shape, bool)
            self._undo.clear()
            self._redo.clear()

    def close(self):
        """Ảnh bị bỏ chọn: nén nét tô lại cho đỡ tốn bộ nhớ."""
        if self.mask is not None:
            self._stored = _pack(self.mask) if self.mask.any() else None
        self.mask = self.result = None

    def mask_copy(self):
        """Nét tô hiện có, kể cả khi ảnh không hiển thị; None nếu chưa tô."""
        if self.mask is not None:
            return self.mask.copy() if self.mask.any() else None
        return None if self._stored is None else _unpack(self._stored)

    def has_mask(self):
        if self.mask is not None:
            return bool(self.mask.any())
        return self._stored is not None

    def snapshot(self):
        """Gọi TRƯỚC mỗi thay đổi của mặt nạ."""
        self._undo.append(_pack(self.mask))
        del self._undo[:-HISTORY_LIMIT]
        self._redo.clear()

    def _swap(self, source, target):
        if not source:
            return False
        target.append(_pack(self.mask))
        self.mask[...] = _unpack(source.pop())
        return True

    def undo(self):
        return self._swap(self._undo, self._redo)

    def redo(self):
        return self._swap(self._redo, self._undo)

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)
