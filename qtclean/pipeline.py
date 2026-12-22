"""Quy trình xoá đối tượng đã đo và chốt (xem docs/superpowers/specs/).

    out = remove_objects(img, mask, inpaint, quality="high")

img     : uint8 HxWx3 (RGB) hoặc HxWx4 (RGBA)
mask    : bool HxW - nét brush; CHỈ pixel trong mask được ghi
inpaint : hàm (rgb 512x512x3, hole 512x512 bool) -> rgb 512x512x3
"""
import cv2
import numpy as np

MODEL_SIDE = 512    # kích thước gốc của LaMa
GROUP_GAP = 12      # hai nét brush cách nhau dưới ~2*GROUP_GAP px thì xử lý chung
MIN_SIDE = 256      # ô cắt tối thiểu: tốt nhất cho vật nhỏ
MAX_SIDE = 512      # lớn hơn là phải thu nhỏ -> nhoè
MERGE_SIGMA = 3.0   # chế độ "high": tần số thấp từ 4 hướng lật, chi tiết từ 1 lần chạy
BLEED_REACH = 400   # px quanh vùng tô được lan màu khi nằm trên nền trong suốt


class Cancelled(Exception):
    """Người dùng bấm dừng."""


def _check(should_stop):
    if should_stop and should_stop():
        raise Cancelled()


def _disk(radius):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2)


def split_regions(mask):
    n, labels = cv2.connectedComponents(cv2.dilate(mask.astype(np.uint8), _disk(GROUP_GAP)))
    return [mask & (labels == i) for i in range(1, n)]


def window(part, shape):
    """Ô vuông (y, x, side) cho một vùng, đẩy vào trong ảnh."""
    ys, xs = np.nonzero(part)
    extent = max(np.ptp(ys), np.ptp(xs)) + 1
    side = int(max(MIN_SIDE, min(MAX_SIDE, 3 * extent), 1.6 * extent + 16))
    h, w = shape
    y = int(np.clip((ys.min() + ys.max() - side) // 2, 0, max(h - side, 0)))
    x = int(np.clip((xs.min() + xs.max() - side) // 2, 0, max(w - side, 0)))
    return y, x, side


def _cut(arr, y, x, side, mode):
    """Cắt ô side x side tại (y, x); chỉ đệm phần tràn ra ngoài ảnh."""
    part = arr[y:y + side, x:x + side]
    pad = [(0, side - part.shape[0]), (0, side - part.shape[1])]
    if not any(map(any, pad)):
        return part.copy()
    return np.pad(part, pad + [(0, 0)] * (arr.ndim - 2), mode=mode)


def _bleed(rgb, alpha, mask):
    """Lan màu pixel nhìn thấy sang pixel trong suốt (chỉ trong ảnh đưa vào model)."""
    ys, xs = np.nonzero(mask)
    y0, y1 = max(ys.min() - BLEED_REACH, 0), ys.max() + BLEED_REACH
    x0, x1 = max(xs.min() - BLEED_REACH, 0), xs.max() + BLEED_REACH
    valid = (alpha[y0:y1, x0:x1] > 16) & ~mask[y0:y1, x0:x1]
    if valid.all() or not valid.any():
        return rgb
    _, labels = cv2.distanceTransformWithLabels(
        (~valid).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    sub = rgb[y0:y1, x0:x1].copy()
    lut = np.zeros((labels.max() + 1, 3), np.uint8)
    lut[labels[valid]] = sub[valid]
    sub[~valid] = lut[labels[~valid]]
    out = rgb.copy()
    out[y0:y1, x0:x1] = sub
    return out


def _run_model(inpaint, rgb, hole, quality, should_stop):
    _check(should_stop)
    one = inpaint(rgb, hole)
    if quality != "high":
        return one
    one = one.astype(np.float32)
    acc = one.copy()
    for axes in ((0,), (1,), (0, 1)):
        _check(should_stop)
        flipped = inpaint(np.flip(rgb, axes).copy(), np.flip(hole, axes).copy())
        acc += np.flip(flipped, axes)
    out = (cv2.GaussianBlur(acc / 4, (0, 0), MERGE_SIGMA)
           + one - cv2.GaussianBlur(one, (0, 0), MERGE_SIGMA))
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _inpaint_window(inpaint, plane, mask, y, x, side, quality, should_stop):
    """Chạy model trên ô cắt của `plane` (HxWx3); trả về ô đã lấp, cùng kích thước ô."""
    crop = _cut(plane, y, x, side, "reflect")
    hole = _cut(mask, y, x, side, "constant")  # che MỌI nét brush trong ô, không chỉ vùng hiện tại
    if side != MODEL_SIDE:
        interp = cv2.INTER_AREA if side > MODEL_SIDE else cv2.INTER_CUBIC
        crop = cv2.resize(crop, (MODEL_SIDE, MODEL_SIDE), interpolation=interp)
        hole = cv2.resize(hole.astype(np.uint8) * 255, (MODEL_SIDE, MODEL_SIDE),
                          interpolation=cv2.INTER_LINEAR) > 0
    out = _run_model(inpaint, crop, hole, quality, should_stop)
    if side != MODEL_SIDE:
        out = cv2.resize(out, (side, side), interpolation=cv2.INTER_LANCZOS4)
    return out


def _ring_alpha(alpha, part, mask):
    """Giá trị alpha trong vành 6 px quanh vùng tô (không tính pixel đang tô)."""
    ring = (cv2.dilate(part.astype(np.uint8), _disk(6)) > 0) & ~mask
    return alpha[ring]


def _uniform_level(values):
    for level in (0, 255):
        if values.size and (np.abs(values.astype(int) - level) <= 2).mean() >= 0.995:
            return level
    return None


def remove_objects(img, mask, inpaint, quality="high", alpha_mode="auto", should_stop=None):
    """alpha_mode: "auto" (suy từ xung quanh) | "keep" (giữ) | "clear" (xoá thành trong suốt)."""
    if mask.shape != img.shape[:2]:
        raise ValueError("Mặt nạ phải cùng kích thước với ảnh")
    out = img.copy()
    if not mask.any():
        return out
    has_alpha = img.shape[2] == 4
    h, w = mask.shape
    for part in split_regions(mask):
        y, x, side = window(part, mask.shape)
        y1, x1 = min(y + side, h), min(x + side, w)
        sel = part[y:y1, x:x1]

        rgb = img[..., :3]
        level = None
        if has_alpha:
            values = _ring_alpha(img[y:y1, x:x1, 3], sel, mask[y:y1, x:x1])
            level = _uniform_level(values)
            if values.size and (values > 16).any() and (values <= 16).any():
                rgb = _bleed(rgb, img[..., 3], mask)  # vùng tô chạm mép vật thể

        filled = _inpaint_window(inpaint, rgb, mask, y, x, side, quality, should_stop)
        out[y:y1, x:x1, :3][sel] = filled[:y1 - y, :x1 - x][sel]

        if not has_alpha or alpha_mode == "keep":
            continue
        target = out[y:y1, x:x1, 3]
        if alpha_mode == "clear":
            target[sel] = 0
        elif level is not None:
            target[sel] = level
        else:
            plane = np.dstack([img[..., 3]] * 3)
            a = _inpaint_window(inpaint, plane, mask, y, x, side, quality, should_stop).mean(axis=2)
            a = np.where(a < 4, 0, np.where(a > 251, 255, a))
            target[sel] = np.clip(a[:y1 - y, :x1 - x][sel] + 0.5, 0, 255).astype(np.uint8)
    return out
