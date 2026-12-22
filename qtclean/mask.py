"""Mặt nạ brush: tô, tẩy, nới mép và neo theo góc để dùng chung cho nhiều ảnh."""
from dataclasses import dataclass

import cv2
import numpy as np

from .pipeline import split_regions

MARGIN = 3  # px nới thêm quanh nét tô: tô ôm sát mép vật sẽ để lại viền


def expand(mask, margin=MARGIN):
    if margin <= 0 or not mask.any():
        return mask.copy()
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1,) * 2)
    return cv2.dilate(mask.astype(np.uint8), k) > 0


def paint(mask, p0, p1, radius, value):
    """Một đoạn nét brush từ p0 đến p1 (toạ độ (x, y)); value=False là tẩy. Sửa trực tiếp mask."""
    radius = max(int(radius), 1)
    xs, ys = (p0[0], p1[0]), (p0[1], p1[1])
    x0, y0 = max(int(min(xs)) - radius - 1, 0), max(int(min(ys)) - radius - 1, 0)
    x1, y1 = min(int(max(xs)) + radius + 2, mask.shape[1]), min(int(max(ys)) + radius + 2, mask.shape[0])
    if x1 <= x0 or y1 <= y0:
        return
    stroke = np.zeros((y1 - y0, x1 - x0), np.uint8)
    a = (int(round(p0[0])) - x0, int(round(p0[1])) - y0)
    b = (int(round(p1[0])) - x0, int(round(p1[1])) - y0)
    cv2.line(stroke, a, b, 1, 2 * radius + 1)
    for point in (a, b):
        cv2.circle(stroke, point, radius, 1, -1)
    mask[y0:y1, x0:x1][stroke > 0] = value


@dataclass(frozen=True)
class Anchored:
    corner: str         # "tl" | "tr" | "bl" | "br"
    dy: int             # khoảng cách từ mép trên/dưới
    dx: int             # khoảng cách từ mép trái/phải
    patch: np.ndarray   # bool, phần mặt nạ trong khung bao


def anchor(mask):
    """Mỗi vùng tô được neo vào góc ảnh gần nó nhất."""
    height, width = mask.shape
    anchors = []
    for part in split_regions(mask):
        ys, xs = np.nonzero(part)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        top = y0 + y1 <= height
        left = x0 + x1 <= width
        anchors.append(Anchored(
            ("t" if top else "b") + ("l" if left else "r"),
            int(y0 if top else height - y1),
            int(x0 if left else width - x1),
            part[y0:y1, x0:x1].copy()))
    return anchors


def place(anchors, shape):
    """Đặt lại các vùng tô lên ảnh cỡ `shape`; phần tràn ra ngoài bị cắt."""
    height, width = shape
    out = np.zeros(shape, bool)
    for a in anchors:
        h, w = a.patch.shape
        y = a.dy if a.corner[0] == "t" else height - a.dy - h
        x = a.dx if a.corner[1] == "l" else width - a.dx - w
        y0, x0, y1, x1 = max(y, 0), max(x, 0), min(y + h, height), min(x + w, width)
        if y1 > y0 and x1 > x0:
            out[y0:y1, x0:x1] |= a.patch[y0 - y:y1 - y, x0 - x:x1 - x]
    return out
