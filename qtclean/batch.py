"""Xử lý hàng loạt: lỗi ở một tệp không dừng cả lô."""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from .imageio import load_image, output_path, save_png
from .mask import expand
from .pipeline import Cancelled, remove_objects


@dataclass(frozen=True)
class Job:
    path: Path
    mask_for: Callable[[tuple], np.ndarray]  # (cao, rộng) -> mặt nạ brush chưa nới


@dataclass(frozen=True)
class Result:
    path: Path
    ok: bool
    output: Path | None = None
    message: str = ""


def _process(job, inpaint, out_dir, quality, alpha_mode, should_stop):
    img, info = load_image(job.path)
    mask = job.mask_for(img.shape[:2])
    if not mask.any():
        return Result(job.path, False, message="Bỏ qua: vùng tô không nằm trong ảnh này")
    out = remove_objects(img, expand(mask), inpaint, quality, alpha_mode, should_stop)
    target = output_path(job.path, out_dir(job.path) if callable(out_dir) else out_dir)
    save_png(target, out, info)
    return Result(job.path, True, target)


def run_batch(jobs, inpaint, out_dir, quality="high", alpha_mode="auto", on_progress=None, should_stop=None):
    """out_dir: thư mục xuất, hoặc hàm (đường dẫn ảnh) -> thư mục xuất."""
    results = []
    for index, job in enumerate(jobs, 1):
        if should_stop and should_stop():
            break
        try:
            result = _process(job, inpaint, out_dir, quality, alpha_mode, should_stop)
        except Cancelled:
            break
        except Exception as error:  # tệp hỏng, không có quyền, hết đĩa...
            result = Result(job.path, False, message=f"{type(error).__name__}: {error}")
        results.append(result)
        if on_progress:
            on_progress(index, len(jobs), result)
    return results
