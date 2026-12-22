import numpy as np
import pytest

from qtclean.pipeline import Cancelled, remove_objects, split_regions, window


def fill_white(rgb, hole):
    """Inpaint gia: to trang vung che, giu nguyen phan con lai."""
    out = rgb.copy()
    out[hole] = 255
    return out


def noise(h, w, c, seed=0):
    return np.random.default_rng(seed).integers(40, 200, (h, w, c), np.uint8)


def box(shape, y, x, size=20):
    m = np.zeros(shape, bool)
    m[y:y + size, x:x + size] = True
    return m


def check(img, out, m):
    assert out.shape == img.shape and out.dtype == img.dtype
    assert np.array_equal(out[~m], img[~m]), "pixel ngoai mask bi doi"


@pytest.mark.parametrize("channels", [3, 4])
@pytest.mark.parametrize("quality", ["high", "fast"])
def test_only_masked_pixels_change(channels, quality):
    img = noise(600, 800, channels)
    m = box((600, 800), 300, 400)
    out = remove_objects(img, m, fill_white, quality)
    check(img, out, m)
    assert out[..., :3][m].mean() >= 245  # mép hơi lệch do nội suy khi đổi cỡ ô


def test_quality_high_runs_four_times_fast_once():
    calls = []

    def spy(rgb, hole):
        assert rgb.shape == (512, 512, 3) and hole.shape == (512, 512)
        calls.append(1)
        return rgb

    img = noise(600, 800, 3)
    m = box((600, 800), 100, 100)
    remove_objects(img, m, spy, "fast")
    assert len(calls) == 1
    remove_objects(img, m, spy, "high")
    assert len(calls) == 5


def test_empty_mask_returns_same_image():
    img = noise(100, 100, 4)
    assert np.array_equal(remove_objects(img, np.zeros((100, 100), bool), fill_white), img)


def test_mask_size_must_match():
    with pytest.raises(ValueError):
        remove_objects(noise(10, 10, 3), np.zeros((5, 5), bool), fill_white)


@pytest.mark.parametrize("h,w,y,x", [(600, 800, 0, 0), (600, 800, 580, 780), (90, 120, 40, 50), (90, 120, 70, 100)])
def test_corners_and_images_smaller_than_window(h, w, y, x):
    img = noise(h, w, 3)
    m = box((h, w), y, x)
    check(img, remove_objects(img, m, fill_white), m)


def test_far_apart_regions_get_separate_small_windows():
    m = box((1500, 2700), 50, 50) | box((1500, 2700), 1400, 2600)
    parts = split_regions(m)
    assert len(parts) == 2
    assert all(window(p, m.shape)[2] == 256 for p in parts)
    assert np.array_equal(parts[0] | parts[1], m)


def test_alpha_auto_follows_uniform_surroundings():
    img = noise(400, 400, 4)
    m = box((400, 400), 200, 200)
    img[..., 3] = 0
    img[..., 3][m] = 130  # logo ban trong suot tren nen trong suot
    assert remove_objects(img, m, fill_white)[..., 3][m].max() == 0
    img[..., 3] = 255
    assert remove_objects(img, m, fill_white)[..., 3][m].min() == 255


def test_alpha_modes_clear_and_keep():
    img = noise(400, 400, 4)
    m = box((400, 400), 200, 200)
    img[..., 3] = 255
    assert remove_objects(img, m, fill_white, alpha_mode="clear")[..., 3][m].max() == 0
    img[..., 3] = 128
    assert np.array_equal(remove_objects(img, m, fill_white, alpha_mode="keep")[..., 3], img[..., 3])


def test_stop_raises_cancelled():
    img = noise(400, 400, 3)
    with pytest.raises(Cancelled):
        remove_objects(img, box((400, 400), 100, 100), fill_white, should_stop=lambda: True)
