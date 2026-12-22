"""Chép văn bản giấy phép của các thành phần đóng gói kèm vào licenses/.

LGPL-3.0 và GPL-3.0 (cho Qt/PySide6) không có trong gói pip nên được lưu sẵn trong licenses/.
"""
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LICENSES = ROOT / "licenses"

# tên tệp đích -> (gói pip, tệp trong gói)
FILES = {
    "numpy.txt": ("numpy", "licenses/LICENSE.txt"),
    "Pillow-MIT-CMU.txt": ("pillow", "licenses/LICENSE"),
    "opencv-python-MIT.txt": ("opencv-python-headless", "cv2/LICENSE.txt"),
    # OpenCV và LaMa đều theo Apache-2.0; lấy văn bản đầy đủ có sẵn trong gói packaging
    "Apache-2.0.txt": ("packaging", "licenses/LICENSE.APACHE"),
    "OpenCV-third-party.txt": ("opencv-python-headless", "cv2/LICENSE-3RD-PARTY.txt"),
    "onnxruntime-MIT.txt": ("onnxruntime-directml", "onnxruntime/LICENSE"),
    "onnxruntime-third-party.txt": ("onnxruntime-directml", "onnxruntime/ThirdPartyNotices.txt"),
    "PyInstaller-bootloader.txt": ("pyinstaller", "licenses/COPYING.txt"),
}


def find(package, relative):
    dist = distribution(package)
    for f in dist.files:
        if f.as_posix().endswith(relative):
            return Path(dist.locate_file(f))
    raise FileNotFoundError(f"{package}: không thấy {relative}")


def collect():
    LICENSES.mkdir(exist_ok=True)
    for name, (package, relative) in FILES.items():
        shutil.copyfile(find(package, relative), LICENSES / name)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", LICENSES / "Python-PSF-2.0.txt")
    for required in ("LGPL-3.0.txt", "GPL-3.0.txt"):
        if not (LICENSES / required).is_file():
            raise FileNotFoundError(f"thiếu licenses/{required}")


if __name__ == "__main__":
    collect()
    print(*sorted(p.name for p in LICENSES.iterdir()), sep="\n")
