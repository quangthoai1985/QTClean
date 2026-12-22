import numpy as np

from qtclean.mask import MARGIN, anchor, expand, paint, place


def box(shape, y, x, h=10, w=10):
    m = np.zeros(shape, bool)
    m[y:y + h, x:x + w] = True
    return m


def test_expand_grows_by_margin():
    m = box((100, 100), 40, 40)
    ys, xs = np.nonzero(expand(m))
    assert (ys.min(), ys.max()) == (40 - MARGIN, 49 + MARGIN)
    assert (xs.min(), xs.max()) == (40 - MARGIN, 49 + MARGIN)
    assert np.array_equal(expand(m, 0), m)


def test_paint_and_erase_stroke():
    m = np.zeros((100, 200), bool)
    paint(m, (20, 50), (180, 50), 5, True)
    assert m[50, 20] and m[50, 100] and m[50, 180] and m[55, 100] and not m[57, 100]
    paint(m, (100, 50), (100, 50), 8, False)
    assert not m[50, 100] and m[50, 40]


def test_anchor_place_keeps_offset_from_each_corner():
    m = box((600, 800), 560, 760) | box((600, 800), 5, 7)  # góc dưới phải và góc trên trái
    moved = place(anchor(m), (1000, 1500))
    assert np.array_equal(moved, box((1000, 1500), 960, 1460) | box((1000, 1500), 5, 7))


def test_place_on_smaller_image_clips():
    a = anchor(box((600, 800), 300, 500))  # nửa dưới phải, cách mép 290 x 290
    assert not place(a, (200, 200)).any()
    partly = place(a, (295, 295))
    assert partly.shape == (295, 295) and 0 < partly.sum() < 100
