"""Vùng vẽ: ảnh trên nền caro, lớp tô đỏ, brush, thu phóng và kéo."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from ..mask import MARGIN, expand, paint

STROKE_RGBA = (255, 40, 40, 140)   # phần người dùng tô
MARGIN_RGBA = (255, 160, 0, 90)    # phần app tự nới thêm


def _qimage(array):
    """QImage sở hữu dữ liệu riêng, từ mảng RGB hoặc RGBA."""
    array = np.ascontiguousarray(array)
    h, w, c = array.shape
    fmt = QImage.Format_RGBA8888 if c == 4 else QImage.Format_RGB888
    return QImage(array.data, w, h, w * c, fmt).copy()


def _checkerboard():
    tile = QPixmap(20, 20)
    tile.fill(QColor(255, 255, 255))
    p = QPainter(tile)
    for x, y in ((0, 0), (10, 10)):
        p.fillRect(x, y, 10, 10, QColor(204, 204, 204))
    p.end()
    return QBrush(tile)


class Canvas(QWidget):
    stroke_started = Signal()
    stroke_finished = Signal()
    zoom_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(400, 300)
        self.brush_size = 30        # đường kính, pixel ảnh
        self.erasing = False
        self.editable = True
        self.show_overlay = True
        self.hint = "Mở ảnh hoặc kéo thả ảnh, thư mục vào đây"
        self._image = self._mask = self._overlay = self._overlay_image = None
        self._scale, self._offset, self._fitted = 1.0, QPointF(0, 0), True
        self._cursor = self._last = self._pan_from = None
        self._value, self._space = True, False
        self._checker = _checkerboard()

    # ---------- nội dung ----------
    def set_document(self, image, mask):
        """Đổi sang ảnh khác: vừa khung lại."""
        self._image = None if image is None else _qimage(image)
        self._mask = mask
        self._last = None
        self.show_overlay = True
        self.refresh_mask()
        self.fit()

    def set_image(self, image):
        """Đổi nội dung (gốc <-> kết quả) mà giữ nguyên thu phóng."""
        self._image = _qimage(image)
        self.update()

    def refresh_mask(self):
        """Vẽ lại toàn bộ lớp tô (sau hoàn tác, bỏ vùng tô...)."""
        if self._mask is None:
            self._overlay = self._overlay_image = None
        else:
            h, w = self._mask.shape
            self._overlay = np.zeros((h, w, 4), np.uint8)
            self._overlay_image = QImage(self._overlay.data, w, h, w * 4, QImage.Format_RGBA8888)
            self._paint_overlay(0, 0, w, h)
        self.update()

    def _paint_overlay(self, x0, y0, x1, y1):
        """Cập nhật lớp tô trong khung (x0, y0, x1, y1), đã tính phần nới."""
        h, w = self._mask.shape
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
        if x1 <= x0 or y1 <= y0:
            return
        ax, ay = max(x0 - MARGIN, 0), max(y0 - MARGIN, 0)
        grown = expand(self._mask[ay:y1 + MARGIN, ax:x1 + MARGIN])[y0 - ay:y1 - ay, x0 - ax:x1 - ax]
        region = self._overlay[y0:y1, x0:x1]
        region[...] = 0
        region[grown] = MARGIN_RGBA
        region[self._mask[y0:y1, x0:x1]] = STROKE_RGBA

    # ---------- toạ độ ----------
    def fit(self):
        self._fitted = True
        if self._image is not None:
            w, h = self._image.width(), self._image.height()
            self._scale = min((self.width() - 20) / w, (self.height() - 20) / h, 1.0)
            self._scale = max(self._scale, 0.02)
            self._offset = QPointF((self.width() - w * self._scale) / 2, (self.height() - h * self._scale) / 2)
            self.zoom_changed.emit(self._scale)
        self.update()

    def to_widget(self, x, y):
        return QPointF(self._offset.x() + x * self._scale, self._offset.y() + y * self._scale)

    def to_image(self, point):
        return ((point.x() - self._offset.x()) / self._scale, (point.y() - self._offset.y()) / self._scale)

    def zoom(self, factor, around=None):
        if self._image is None:
            return
        around = around or QPointF(self.width() / 2, self.height() / 2)
        x, y = self.to_image(around)
        self._scale = min(max(self._scale * factor, 0.02), 32.0)
        self._offset = QPointF(around.x() - x * self._scale, around.y() - y * self._scale)
        self._fitted = False
        self.zoom_changed.emit(self._scale)
        self.update()

    # ---------- vẽ ----------
    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(58, 58, 62))
        if self._image is None:
            p.setPen(QColor(210, 210, 210))
            p.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self.hint)
            return
        target = QRectF(self._offset.x(), self._offset.y(),
                        self._image.width() * self._scale, self._image.height() * self._scale)
        p.fillRect(target, self._checker)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self._scale < 2)
        p.drawImage(target, self._image)
        if self.show_overlay and self._overlay_image is not None:
            p.drawImage(target, self._overlay_image)
        if self._cursor is not None and self.editable and not self._space:
            radius = max(self.brush_size / 2 * self._scale, 1.5)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(Qt.NoBrush)
            for color, width in ((QColor(0, 0, 0, 200), 3), (QColor(255, 255, 255), 1)):
                p.setPen(QPen(color, width))
                p.drawEllipse(self._cursor, radius, radius)

    def resizeEvent(self, event):
        if self._fitted:
            self.fit()

    # ---------- chuột, phím ----------
    def _draw_to(self, point):
        x, y = self.to_image(point)
        x, y = x - 0.5, y - 0.5  # tâm pixel
        start = self._last or (x, y)
        radius = max(self.brush_size // 2, 1)
        paint(self._mask, start, (x, y), radius, self._value)
        pad = radius + MARGIN + 2
        self._paint_overlay(int(min(start[0], x)) - pad, int(min(start[1], y)) - pad,
                            int(max(start[0], x)) + pad + 1, int(max(start[1], y)) + pad + 1)
        self._last = (x, y)
        self.update()

    def _on_image(self, point):
        """Nét brush đặt tại đây có chạm vào ảnh không."""
        if self._mask is None:
            return False
        x, y = self.to_image(point)
        h, w = self._mask.shape
        r = self.brush_size / 2
        return -r < x < w + r and -r < y < h + r

    def mousePressEvent(self, event):
        button = event.button()
        if button == Qt.MiddleButton or (button == Qt.LeftButton and self._space):
            self._pan_from = event.position()
        elif button in (Qt.LeftButton, Qt.RightButton) and self.editable and self._on_image(event.position()):
            self._value = button == Qt.LeftButton and not self.erasing
            self.stroke_started.emit()
            self._last = None
            self._draw_to(event.position())

    def mouseMoveEvent(self, event):
        self._cursor = event.position()
        if self._pan_from is not None:
            self._offset += event.position() - self._pan_from
            self._pan_from = event.position()
            self._fitted = False
        elif self._last is not None:
            self._draw_to(event.position())
        self.update()

    def mouseReleaseEvent(self, event):
        if self._pan_from is not None:
            self._pan_from = None
        elif self._last is not None:
            self._last = None
            self.stroke_finished.emit()

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120
        self.zoom(1.2 ** steps, event.position())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space = True
            self.setCursor(Qt.OpenHandCursor)
            self.update()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._space = False
            self.unsetCursor()
            self.update()
        else:
            super().keyReleaseEvent(event)

    def leaveEvent(self, event):
        self._cursor = None
        self.update()
