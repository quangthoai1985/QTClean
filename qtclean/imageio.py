"""Đọc và ghi ảnh: giữ nền trong suốt, hồ sơ màu, DPI; không bao giờ ghi đè tệp có sẵn."""
import os
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

SUPPORTED = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
_TIFF_BITS_PER_SAMPLE = 258


@dataclass(frozen=True)
class ImageInfo:
    icc_profile: bytes | None = None
    dpi: tuple | None = None
    gray: bool = False


def _is_deep(path, im):
    """Ảnh trên 8 bit/kênh: Pillow có thể hạ xuống 8 bit mà không báo, nên tự kiểm."""
    with open(path, "rb") as f:
        head = f.read(26)
    if head[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">B", head[24:25])[0] == 16:
        return True
    tags = getattr(im, "tag_v2", None)
    if tags and max(tags.get(_TIFF_BITS_PER_SAMPLE, (8,))) > 8:
        return True
    return im.mode.startswith(("I", "F"))


def load_image(path):
    """Trả về (mảng uint8 HxWx3 hoặc HxWx4, ImageInfo). Ném ValueError nếu ảnh trên 8 bit/kênh."""
    with Image.open(path) as src:  # đóng tệp ngay để còn ghi được trên Windows
        if _is_deep(path, src):
            raise ValueError("Ảnh 16 bit/kênh chưa được hỗ trợ")
        source_mode = src.mode
        alpha = "A" in source_mode or "transparency" in src.info
        im = ImageOps.exif_transpose(src)
        # Hồ sơ màu CMYK/xám-có-alpha không còn đúng sau khi đổi sang RGB(A)
        keep_icc = source_mode not in ("CMYK", "LA")
        info = ImageInfo(
            icc_profile=im.info.get("icc_profile") if keep_icc else None,
            dpi=im.info.get("dpi"),
            gray=source_mode == "L" and not alpha,
        )
        return np.array(im.convert("RGBA" if alpha else "RGB")), info


def save_png(path, img, info):
    """PNG không mất dữ liệu. Ghi ra tệp tạm rồi đổi tên để không để lại tệp dở dang."""
    path = Path(path)
    im = Image.fromarray(img)
    if info.gray:
        im = im.convert("L")
    options = {k: v for k, v in (("icc_profile", info.icc_profile), ("dpi", info.dpi)) if v}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        im.save(tmp, "PNG", compress_level=6, **options)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def output_path(src, out_dir):
    """<out_dir>/<tên>.png; nếu đã có tệp thì thêm (2), (3)... - không đè ảnh gốc hay kết quả cũ."""
    stem, out_dir = Path(src).stem, Path(out_dir)
    candidate, n = out_dir / f"{stem}.png", 2
    while candidate.exists():
        candidate, n = out_dir / f"{stem} ({n}).png", n + 1
    return candidate
