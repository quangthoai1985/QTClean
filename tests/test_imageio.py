import numpy as np
import pytest
from PIL import Image

from qtclean.imageio import load_image, output_path, save_png


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L"])
def test_png_roundtrip_keeps_mode_and_dpi(tmp_path, mode):
    p = tmp_path / "a.png"
    Image.new(mode, (64, 48)).save(p, dpi=(300, 300))
    img, info = load_image(p)
    save_png(p, img, info)
    with Image.open(p) as back:
        assert back.mode == mode
        assert round(back.info["dpi"][0]) == 300


def test_rejects_16bit_png(tmp_path):
    p = tmp_path / "deep.png"
    Image.new("I;16", (8, 8)).save(p)
    with pytest.raises(ValueError):
        load_image(p)


def test_rejects_16bit_tiff(tmp_path):
    p = tmp_path / "deep.tif"
    Image.new("I;16", (8, 8)).save(p)
    with pytest.raises(ValueError):
        load_image(p)


@pytest.mark.parametrize("mode", ["CMYK", "LA"])
def test_converted_modes_drop_mismatched_icc(tmp_path, mode):
    p = tmp_path / ("a.jpg" if mode == "CMYK" else "a.png")
    Image.new(mode, (32, 32)).save(p, icc_profile=b"not-an-rgb-profile")
    img, info = load_image(p)
    assert info.icc_profile is None
    assert img.shape[2] in (3, 4)


def test_output_path_never_reuses_existing_file(tmp_path):
    src = tmp_path / "anh.png"
    Image.new("RGB", (8, 8)).save(src)
    first = output_path(src, tmp_path)  # thu muc xuat trung thu muc nguon
    assert first == tmp_path / "anh (2).png"
    Image.new("RGB", (8, 8)).save(first)
    assert output_path(src, tmp_path) == tmp_path / "anh (3).png"
    assert output_path(tmp_path / "moi.jpg", tmp_path / "ra") == tmp_path / "ra" / "moi.png"


def test_unicode_path_roundtrip(tmp_path):
    p = tmp_path / "Thư mục ảnh" / "đối tượng.png"
    p.parent.mkdir()
    img = np.zeros((10, 12, 4), np.uint8)
    img[..., 3] = 200
    Image.fromarray(img).save(p)
    loaded, info = load_image(p)
    save_png(p, loaded, info)
    assert np.array_equal(load_image(p)[0], img)
    assert [f.name for f in p.parent.iterdir()] == ["đối tượng.png"]  # khong sot tep tam
