"""Cửa sổ chính."""
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QSlider, QSpinBox, QSplitter,
    QToolBar, QVBoxLayout, QWidget,
)

from .. import APP_NAME, REPO_URL, __version__
from ..batch import Job
from ..imageio import SUPPORTED, load_image, output_path, save_png
from ..mask import anchor, place
from .canvas import Canvas
from .document import Document
from .worker import Worker

OUTPUT_SUBFOLDER = "QTClean"
MARKS = {"": "    ", "painted": "●  ", "saved": "✓  ", "error": "✕  "}


class MainWindow(QMainWindow):
    _request_load = Signal()
    _request_process = Signal(object, object, object, str, str)
    _request_batch = Signal(object, object, str, str)

    def __init__(self, inpaint_factory=None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setAcceptDrops(True)
        self.resize(1200, 800)
        self.documents, self.current = [], None
        self.out_dir = None         # None: thư mục con "QTClean" cạnh ảnh gốc
        self.ready = self.busy = False
        self._image = self._info = None
        self._batch_docs, self._batch_errors, self._batch_ok = {}, [], 0

        self._build_ui()
        self._start_worker(inpaint_factory)
        self._update_actions()

    # ---------- dựng giao diện ----------
    def _action(self, text, slot, shortcut=None, tip=None):
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        action.setToolTip(f"{tip or text}" + (f" ({shortcut})" if shortcut else ""))
        action.triggered.connect(lambda *_: slot())
        return action

    def _build_ui(self):
        bar = QToolBar("Công cụ")
        bar.setMovable(False)
        self.addToolBar(bar)
        self.open_action = self._action("Mở ảnh", self.choose_files, "Ctrl+O")
        self.folder_action = self._action("Mở thư mục", self.choose_folder, "Ctrl+Shift+O")
        bar.addActions([self.open_action, self.folder_action])
        bar.addSeparator()

        tools = QActionGroup(self)
        self.paint_action = self._action("Tô", lambda: self._set_erasing(False), "B", "Tô vùng cần xoá")
        self.erase_action = self._action("Tẩy", lambda: self._set_erasing(True), "E",
                                         "Tẩy bớt vùng tô (hoặc giữ chuột phải)")
        for a in (self.paint_action, self.erase_action):
            a.setCheckable(True)
            tools.addAction(a)
            bar.addAction(a)
        self.paint_action.setChecked(True)

        bar.addWidget(QLabel("  Cỡ brush "))
        self.brush = QSpinBox()
        self.brush.setRange(2, 600)
        self.brush.setSuffix(" px")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(2, 200)
        slider.setFixedWidth(140)
        slider.valueChanged.connect(self.brush.setValue)
        self.brush.valueChanged.connect(lambda v: (slider.setValue(min(v, 200)), self._set_brush(v)))
        bar.addWidget(slider)
        bar.addWidget(self.brush)
        bar.addSeparator()

        self.undo_action = self._action("Hoàn tác", self.undo, "Ctrl+Z")
        self.redo_action = self._action("Làm lại", self.redo, "Ctrl+Y")
        self.clear_action = self._action("Bỏ vùng tô", self.clear_mask, tip="Bỏ toàn bộ vùng tô của ảnh này")
        self.fit_action = self._action("Vừa khung", lambda: self.canvas.fit(), "Ctrl+0")
        about = self._action("Giới thiệu", self.about)
        bar.addActions([self.undo_action, self.redo_action, self.clear_action, self.fit_action])
        bar.addSeparator()
        bar.addAction(about)

        self.list = QListWidget()
        self.list.setMinimumWidth(180)
        self.list.currentRowChanged.connect(self._select)
        self.canvas = Canvas()
        self.canvas.stroke_started.connect(self._before_edit)
        self.canvas.stroke_finished.connect(self._after_edit)
        split = QSplitter()
        split.addWidget(self.list)
        split.addWidget(self.canvas)
        split.setStretchFactor(1, 1)
        split.setSizes([220, 980])

        self.alpha = QComboBox()
        for text, value in (("Tự động", "auto"), ("Giữ nguyên", "keep"), ("Xoá thành trong suốt", "clear")):
            self.alpha.addItem(text, value)
        self.alpha.setToolTip("Chỉ áp dụng cho ảnh có nền trong suốt")
        self.quality = QComboBox()
        self.quality.addItem("Cao", "high")
        self.quality.addItem("Nhanh", "fast")
        self.alpha.currentIndexChanged.connect(self._invalidate)
        self.quality.currentIndexChanged.connect(self._invalidate)
        self.shared = QCheckBox("Dùng vùng tô này cho mọi ảnh")
        self.shared.setToolTip("Hợp với logo, dấu ở cùng vị trí: vùng tô được neo theo góc ảnh gần nhất")
        self.shared.toggled.connect(lambda *_: self._update_actions())

        options = QHBoxLayout()
        for widget in (QLabel("Nền trong suốt"), self.alpha, QLabel("  Chất lượng"), self.quality):
            options.addWidget(widget)
        options.addSpacing(12)
        options.addWidget(self.shared)
        options.addStretch(1)
        self.out_label = QLabel()
        self.out_button = QPushButton("Thư mục xuất…")
        self.out_button.clicked.connect(self.choose_output)
        self.open_out_button = QPushButton("Mở thư mục")
        self.open_out_button.clicked.connect(self.open_output)
        for widget in (self.out_label, self.out_button, self.open_out_button):
            options.addWidget(widget)

        self.compare_button = QPushButton("Giữ để xem ảnh gốc")
        self.compare_button.pressed.connect(lambda: self._show_original(True))
        self.compare_button.released.connect(lambda: self._show_original(False))
        self.remove_button = QPushButton("Xoá đối tượng")
        self.remove_button.setToolTip("Xoá vùng tô trên ảnh đang mở (Enter)")
        self.remove_button.clicked.connect(self.remove_current)
        self.save_button = QPushButton("Lưu PNG")
        self.save_button.setToolTip("Lưu kết quả đang xem (Ctrl+S)")
        self.save_button.clicked.connect(self.save_current)
        self.all_button = QPushButton("Xử lý tất cả")
        self.all_button.clicked.connect(self.process_all)
        self.stop_button = QPushButton("Dừng")
        self.stop_button.clicked.connect(self.cancel)
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(260)
        self.progress.hide()

        actions = QHBoxLayout()
        actions.addWidget(self.compare_button)
        actions.addStretch(1)
        actions.addWidget(self.progress)
        for button in (self.stop_button, self.remove_button, self.save_button, self.all_button):
            button.setMinimumWidth(120)
            actions.addWidget(button)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(split, 1)
        layout.addLayout(options)
        layout.addLayout(actions)
        self.setCentralWidget(central)

        self.device_label = QLabel("Đang nạp model…")
        self.statusBar().addPermanentWidget(self.device_label)

        for keys, slot in (("[", lambda: self.brush.setValue(int(self.brush.value() / 1.2))),
                           ("]", lambda: self.brush.setValue(int(self.brush.value() * 1.2) + 1)),
                           ("Return", self.remove_current),
                           ("Ctrl+S", self.save_current)):
            QShortcut(QKeySequence(keys), self).activated.connect(slot)
        self.brush.setValue(30)
        self._update_out_label()

    def _start_worker(self, factory):
        self.thread_ = QThread(self)
        self.worker = Worker(factory)
        self.worker.moveToThread(self.thread_)
        self._request_load.connect(self.worker.load)
        self._request_process.connect(self.worker.process)
        self._request_batch.connect(self.worker.batch)
        self.worker.ready.connect(self._on_ready)
        self.worker.load_failed.connect(self._on_load_failed)
        self.worker.processed.connect(self._on_processed)
        self.worker.failed.connect(self._on_failed)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.thread_.start()
        self._request_load.emit()

    # ---------- mở ảnh ----------
    def choose_files(self):
        patterns = " ".join("*" + e for e in SUPPORTED)
        files, _ = QFileDialog.getOpenFileNames(self, "Mở ảnh", "", f"Ảnh ({patterns})")
        self.add_paths(files)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Mở thư mục ảnh")
        if folder:
            self.add_paths([folder])

    def add_paths(self, paths):
        """Tệp hoặc thư mục (không đệ quy); bỏ qua tệp không phải ảnh và tệp đã mở."""
        if self.busy:
            return
        known = {d.path for d in self.documents}
        first = len(self.documents)
        for raw in paths:
            path = Path(raw)
            files = sorted(path.iterdir()) if path.is_dir() else [path]
            for f in files:
                if f.is_file() and f.suffix.lower() in SUPPORTED and f not in known:
                    known.add(f)
                    document = Document(f)
                    self.documents.append(document)
                    item = QListWidgetItem(MARKS[""] + f.name)
                    item.setToolTip(str(f))
                    self.list.addItem(item)
        if len(self.documents) > first:
            self.list.setCurrentRow(first)
        self._update_actions()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    def _select(self, row):
        if self.current:
            self.current.close()
            self._mark(self.current)
        self.current = self._image = self._info = None
        if 0 <= row < len(self.documents):
            document = self.documents[row]
            try:
                self._image, self._info = load_image(document.path)
            except Exception as error:
                document.status = "error"
                self._mark(document)
                self.canvas.hint = f"Không mở được {document.path.name}: {error}"
            else:
                self.current = document
                document.open(self._image.shape[:2])
                h, w = self._image.shape[:2]
                self.statusBar().showMessage(f"{document.path.name} — {w} × {h}")
        self.canvas.set_document(self._image, self.current.mask if self.current else None)
        self._update_out_label()
        self._update_actions()

    def _mark(self, document):
        item = self.list.item(self.documents.index(document))
        item.setText(MARKS[document.status] + document.path.name)

    # ---------- tô ----------
    def _set_erasing(self, erasing):
        self.canvas.erasing = erasing

    def _set_brush(self, size):
        self.canvas.brush_size = size
        self.canvas.update()

    def _before_edit(self):
        if self.current:
            self.current.snapshot()
            self._invalidate()

    def _after_edit(self):
        if self.current:
            self.current.status = "painted" if self.current.mask.any() else ""
            self._mark(self.current)
            self._update_actions()

    def _invalidate(self, *_):
        """Vùng tô hoặc tuỳ chọn đổi: kết quả cũ không còn đúng."""
        if self.current and self.current.result is not None:
            self.current.result = None
            self.canvas.set_image(self._image)
            self.canvas.show_overlay = True
            self._update_actions()

    def undo(self):
        if self.current and not self.busy and self.current.can_undo():
            self._invalidate()
            self.current.undo()
            self.canvas.refresh_mask()
            self._after_edit()

    def redo(self):
        if self.current and not self.busy and self.current.can_redo():
            self._invalidate()
            self.current.redo()
            self.canvas.refresh_mask()
            self._after_edit()

    def clear_mask(self):
        if self.current and not self.busy and self.current.mask.any():
            self._before_edit()
            self.current.mask[...] = False
            self.canvas.refresh_mask()
            self._after_edit()

    # ---------- xử lý ----------
    def remove_current(self):
        if not (self.current and self.ready and not self.busy and self.current.mask.any()):
            return
        self._set_busy(True)
        self.progress.setRange(0, 0)
        self.statusBar().showMessage("Đang xoá…")
        self._request_process.emit(self.current, self._image, self.current.mask.copy(),
                                   self.quality.currentData(), self.alpha.currentData())

    def _on_processed(self, document, result):
        if document is self.current:
            document.result = result
            self.canvas.set_image(result)
            self.canvas.show_overlay = False
            self.statusBar().showMessage("Xong. Bấm Lưu PNG, hoặc tô thêm rồi xoá lại.")

    def _on_failed(self, document, message):
        document.status = "error"
        self._mark(document)
        QMessageBox.warning(self, "Không xoá được", f"{document.path.name}\n{message}")

    def _show_original(self, original):
        if self.current and self.current.result is not None:
            self.canvas.set_image(self._image if original else self.current.result)

    def _output_dir(self, source):
        return self.out_dir or Path(source).parent / OUTPUT_SUBFOLDER

    def save_current(self):
        document = self.current
        if not (document and document.result is not None and not self.busy):
            return
        try:
            target = output_path(document.path, self._output_dir(document.path))
            save_png(target, document.result, self._info)
        except OSError as error:
            QMessageBox.warning(self, "Không lưu được", str(error))
            return
        document.status = "saved"
        self._mark(document)
        self.statusBar().showMessage(f"Đã lưu {target}")

    def _jobs(self):
        """Danh sách (document, Job) theo chế độ dùng chung hoặc tô riêng từng ảnh."""
        if self.shared.isChecked():
            if not (self.current and self.current.mask.any()):
                return []
            anchors = anchor(self.current.mask)
            return [(d, Job(d.path, lambda shape, a=anchors: place(a, shape))) for d in self.documents]
        jobs = []
        for d in self.documents:
            mask = d.mask_copy()
            if mask is not None:
                jobs.append((d, Job(d.path, lambda shape, m=mask: _same_size(m, shape))))
        return jobs

    def process_all(self):
        if not (self.ready and not self.busy):
            return
        jobs = self._jobs()
        if not jobs:
            self.statusBar().showMessage("Chưa có ảnh nào được tô.")
            return
        self._batch_docs = {d.path: d for d, _ in jobs}
        self._batch_errors, self._batch_ok = [], 0
        self._set_busy(True)
        self.progress.setRange(0, len(jobs))
        self.progress.setValue(0)
        self.statusBar().showMessage(f"Đang xử lý {len(jobs)} ảnh…")
        self._request_batch.emit([j for _, j in jobs], self._output_dir,
                                 self.quality.currentData(), self.alpha.currentData())

    def _on_progress(self, index, total, result):
        self.progress.setValue(index)
        document = self._batch_docs.get(result.path)
        if result.ok:
            self._batch_ok += 1
        else:
            self._batch_errors.append(f"{result.path.name}: {result.message}")
        if document:
            document.status = "saved" if result.ok else "error"
            self._mark(document)
        self.statusBar().showMessage(f"Đang xử lý {index}/{total}…")

    def cancel(self):
        self.worker.stop.set()
        self.statusBar().showMessage("Đang dừng…")

    def _on_finished(self):
        was_batch, stopped = bool(self._batch_docs), self.worker.stop.is_set()
        self._set_busy(False)
        if not was_batch:
            return
        self._batch_docs = {}
        summary = f"Đã lưu {self._batch_ok} ảnh"
        if self._batch_errors:
            summary += f", {len(self._batch_errors)} ảnh không xử lý được"
        if stopped:
            summary += " (đã dừng)"
        self.statusBar().showMessage(summary)
        if self._batch_errors and self.isVisible() and self.windowHandle():
            box = QMessageBox(QMessageBox.Warning, "Xử lý tất cả", summary, parent=self)
            box.setDetailedText("\n".join(self._batch_errors))
            box.setAttribute(Qt.WA_DeleteOnClose)
            box.open()

    def _set_busy(self, busy):
        self.busy = busy
        if busy:
            self.worker.stop.clear()
        self.canvas.editable = not busy
        self.list.setEnabled(not busy)
        self.progress.setVisible(busy)
        self._update_actions()

    def _on_ready(self, device):
        self.ready = True
        self.device_label.setText(f"Model sẵn sàng · {device}")
        self._update_actions()

    def _on_load_failed(self, message):
        self.device_label.setText("Không nạp được model")
        QMessageBox.critical(self, "Không nạp được model", message)

    def _update_actions(self):
        idle = not self.busy
        document = self.current
        painted = bool(document and document.mask is not None and document.mask.any())
        for action in (self.open_action, self.folder_action):
            action.setEnabled(idle)
        self.undo_action.setEnabled(idle and bool(document) and document.can_undo())
        self.redo_action.setEnabled(idle and bool(document) and document.can_redo())
        self.clear_action.setEnabled(idle and painted)
        has_result = bool(document) and document.result is not None
        self.compare_button.setEnabled(has_result)
        self.remove_button.setEnabled(idle and self.ready and painted)
        self.save_button.setEnabled(idle and has_result)
        any_painted = any(d.has_mask() for d in self.documents)
        self.all_button.setEnabled(idle and self.ready and (painted if self.shared.isChecked() else any_painted))
        self.stop_button.setVisible(self.busy)
        for widget in (self.alpha, self.quality, self.shared, self.out_button):
            widget.setEnabled(idle)

    # ---------- khác ----------
    def choose_output(self):
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục xuất")
        if folder:
            self.out_dir = Path(folder)
            self._update_out_label()

    def _update_out_label(self):
        text = self.out_dir.name if self.out_dir else f"thư mục con “{OUTPUT_SUBFOLDER}”"
        self.out_label.setText(f"Lưu vào: {text}")
        self.out_label.setToolTip(str(self.out_dir or "Cạnh ảnh gốc"))

    def open_output(self):
        folder = self.out_dir or (self._output_dir(self.current.path) if self.current else None)
        if folder and folder.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        else:
            self.statusBar().showMessage("Chưa có kết quả nào được lưu.")

    def about(self):
        QMessageBox.about(
            self, f"Giới thiệu {APP_NAME}",
            f"<b>{APP_NAME} {__version__}</b><br>Xoá đối tượng nhỏ trong ảnh, chạy hoàn toàn trên máy.<br>"
            f"Model LaMa (Apache-2.0). Mã nguồn MIT.<br><a href='{REPO_URL}'>{REPO_URL}</a>")

    def closeEvent(self, event):
        self.worker.stop.set()
        self.thread_.quit()
        self.thread_.wait()
        event.accept()


def _same_size(mask, shape):
    if mask.shape != shape:
        raise ValueError("Ảnh đã đổi kích thước kể từ lúc tô, hãy tô lại")
    return mask
