"""Đóng gói bản phát hành: thư mục chạy được, bản portable .zip, bộ cài và SHA256SUMS.

    python tools/build_release.py [--out dist]

Cần: requirements-dev.txt, models/lama_fp32_dml.onnx (tools/get_model.py), Inno Setup 6.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from collect_licenses import collect  # noqa: E402
from qtclean import APP_NAME, __version__  # noqa: E402

MODEL = ROOT / "models" / "lama_fp32_dml.onnx"
ICON = ROOT / "qtclean" / "assets" / "qtclean.ico"
EXCLUDE = ("tkinter", "pytest", "onnx", "scipy", "sympy", "skimage", "matplotlib", "pandas",
           "onnxruntime.transformers", "onnxruntime.quantization", "onnxruntime.tools",
           "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick")
# tệp thừa mà PyInstaller kéo theo
PRUNE = ("cv2/opencv_videoio_ffmpeg*.dll", "PySide6/opengl32sw.dll", "PySide6/translations")


def numeric_version():
    return __version__.split("-")[0] + ".0"


def version_file(path):
    v = tuple(int(n) for n in numeric_version().split("."))
    fields = {"CompanyName": "quangthoai1985", "FileDescription": "QTClean - xoá đối tượng nhỏ trong ảnh",
              "FileVersion": __version__, "ProductName": APP_NAME, "ProductVersion": __version__,
              "OriginalFilename": f"{APP_NAME}.exe", "LegalCopyright": "MIT License"}
    strings = ", ".join(f"StringStruct({k!r}, {val!r})" for k, val in fields.items())
    path.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={v}, prodvers={v}), kids=["
        f"StringFileInfo([StringTable('040904B0', [{strings}])]),"
        "VarFileInfo([VarStruct('Translation', [1033, 1200])])])", encoding="utf-8")


def pyinstaller(out, work):
    work.mkdir(parents=True, exist_ok=True)
    version_file(work / "version.txt")
    data = [(MODEL, "models"), (ROOT / "licenses", "licenses"), (ICON, "qtclean/assets")]
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
               "--name", APP_NAME, "--distpath", str(out), "--workpath", str(work),
               "--specpath", str(work), "--icon", str(ICON), "--version-file", str(work / "version.txt"),
               "--paths", str(ROOT)]
    for source, target in data:
        command += ["--add-data", f"{source}{os.pathsep}{target}"]
    for name in EXCLUDE:
        command += ["--exclude-module", name]
    subprocess.run(command + [str(ROOT / "run_qtclean.py")], check=True, cwd=ROOT)
    app = out / APP_NAME
    for pattern in PRUNE:
        for path in (app / "_internal").glob(pattern):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(ROOT / name, app / name)
    return app


def portable_zip(app, out):
    target = out / f"{APP_NAME}-{__version__}-win64.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(app.rglob("*")):
            if f.is_file():
                z.write(f, Path(APP_NAME) / f.relative_to(app))
    return target


def installer(app, out):
    candidates = [shutil.which("ISCC"),
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Inno Setup 6/ISCC.exe",
                  Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6/ISCC.exe"]
    iscc = next((str(c) for c in candidates if c and Path(c).is_file()), None)
    if iscc is None:
        sys.exit("Không tìm thấy Inno Setup 6 (ISCC.exe)")
    subprocess.run([iscc, "/Qp", f"/DAppVersion={__version__}", f"/DNumericVersion={numeric_version()}",
                    f"/DSourceDir={app}", f"/DOutputDir={out}", str(ROOT / "installer.iss")], check=True)
    return out / f"{APP_NAME}-{__version__}-setup.exe"


def checksums(files, out):
    lines = []
    for f in files:
        h = hashlib.sha256()
        with open(f, "rb") as stream:
            while block := stream.read(1 << 20):
                h.update(block)
        lines.append(f"{h.hexdigest()}  {f.name}\n")
    (out / "SHA256SUMS.txt").write_text("".join(lines), encoding="ascii", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=ROOT / "dist", type=Path)
    out = parser.parse_args().out.resolve()
    if not MODEL.is_file():
        sys.exit("Thiếu model: chạy python tools/get_model.py trước")
    collect()
    app = pyinstaller(out, out / "work")
    files = [portable_zip(app, out), installer(app, out)]
    checksums(files, out)
    for f in files:
        print(f"{f}  {f.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
