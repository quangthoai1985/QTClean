"""Vẽ biểu tượng app -> qtclean/assets/qtclean.ico. Chạy lại khi muốn đổi thiết kế."""
from pathlib import Path

from PIL import Image, ImageDraw

TARGET = Path(__file__).resolve().parent.parent / "qtclean" / "assets" / "qtclean.ico"
S = 1024


def draw():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((32, 32, S - 32, S - 32), radius=220, fill=(20, 110, 135, 255))
    # nền caro (trong suốt) lộ ra ở góc dưới phải
    cell = 130
    for row in range(3):
        for col in range(3):
            x, y = 470 + col * cell, 470 + row * cell
            color = (240, 244, 246, 255) if (row + col) % 2 == 0 else (178, 196, 204, 255)
            d.rectangle((x, y, x + cell - 1, y + cell - 1), fill=color)
    # nét brush chéo quét qua
    d.line((230, 250, 640, 660), fill=(255, 122, 69, 255), width=190)
    for x, y in ((230, 250), (640, 660)):
        d.ellipse((x - 95, y - 95, x + 95, y + 95), fill=(255, 122, 69, 255))
    return im


if __name__ == "__main__":
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    draw().save(TARGET, sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    print(TARGET)
