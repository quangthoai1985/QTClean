import numpy as np
from PIL import Image

from qtclean.batch import Job, run_batch
from qtclean.imageio import load_image
from qtclean.mask import MARGIN


def fill_white(rgb, hole):
    out = rgb.copy()
    out[hole] = 255
    return out


def make(path, size=(200, 150)):
    Image.new("RGB", size, (10, 20, 30)).save(path)
    return path


def square(shape):
    m = np.zeros(shape, bool)
    m[20:40, 20:40] = True
    return m


def test_batch_continues_after_corrupt_file(tmp_path):
    (tmp_path / "hong.png").write_bytes(b"khong phai anh")
    jobs = [Job(make(tmp_path / "a.png"), square), Job(tmp_path / "hong.png", square),
            Job(make(tmp_path / "b.png"), square)]
    seen = []
    results = run_batch(jobs, fill_white, tmp_path / "ra",
                        on_progress=lambda i, n, r: seen.append((i, n)))
    assert [r.ok for r in results] == [True, False, True]
    assert results[1].message and results[1].output is None
    assert seen == [(1, 3), (2, 3), (3, 3)]
    assert load_image(results[0].output)[0][30, 30, 0] >= 250


def test_batch_skips_when_mask_outside_image(tmp_path):
    jobs = [Job(make(tmp_path / "a.png"), lambda shape: np.zeros(shape, bool))]
    results = run_batch(jobs, fill_white, tmp_path / "ra")
    assert not results[0].ok and "vùng tô" in results[0].message.lower()
    assert not (tmp_path / "ra").exists()


def test_batch_never_overwrites_source(tmp_path):
    src = make(tmp_path / "a.png")
    before = src.read_bytes()
    results = run_batch([Job(src, square)], fill_white, tmp_path)
    assert results[0].ok and results[0].output != src
    assert src.read_bytes() == before


def test_batch_stop_keeps_finished_files_only(tmp_path):
    jobs = [Job(make(tmp_path / f"{n}.png"), square) for n in "abc"]
    done = []
    results = run_batch(jobs, fill_white, tmp_path / "ra",
                        on_progress=lambda i, n, r: done.append(r),
                        should_stop=lambda: len(done) >= 1)
    assert len(results) == 1 and len(list((tmp_path / "ra").iterdir())) == 1


def test_batch_applies_brush_margin(tmp_path):
    results = run_batch([Job(make(tmp_path / "a.png"), square)], fill_white, tmp_path / "ra")
    out = load_image(results[0].output)[0]
    assert out[30, 20 - MARGIN, 0] >= 200       # trong phần nới
    assert out[30, 20 - MARGIN - 2, 0] == 10    # ngoài phần nới: giữ nguyên
