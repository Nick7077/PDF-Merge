import sys
import os
from typing import List
from PySide6.QtCore import Qt, QMimeData, QSize
from PySide6.QtGui import QAction, QIcon, QPalette, QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QListWidget, QListWidgetItem,
    QFileDialog, QToolBar, QMessageBox, QStyle, QAbstractItemView, QHBoxLayout, QLabel,
    QPushButton, QStatusBar, QMenu
)
from pypdf import PdfWriter, PdfReader


APP_TITLE = "PDF Merger"
APP_WIDTH = 820
APP_HEIGHT = 540


class DraggableListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setAlternatingRowColors(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.setStyleSheet("""
            QListWidget {
                font-size: 14px;
                border: 1px solid palette(mid);
                border-radius: 8px;
                padding: 6px;
                background: palette(base);
            }
            QListWidget::item {
                padding: 10px 8px;
            }
            QListWidget::item:selected {
                background: palette(highlight);
                color: palette(highlighted-text);
            }
        """)

    def _open_context_menu(self, pos):
        menu = QMenu(self)
        move_up = QAction("Move Up", self)
        move_down = QAction("Move Down", self)
        remove = QAction("Remove", self)
        clear = QAction("Clear All", self)

        move_up.triggered.connect(self._move_up)
        move_down.triggered.connect(self._move_down)
        remove.triggered.connect(self._remove_selected)
        clear.triggered.connect(self._clear_all)

        menu.addAction(move_up)
        menu.addAction(move_down)
        menu.addSeparator()
        menu.addAction(remove)
        menu.addAction(clear)
        menu.exec(self.mapToGlobal(pos))

    def _move_up(self):
        self.parentWidget().parentWidget().on_move_up()

    def _move_down(self):
        self.parentWidget().parentWidget().on_move_down()

    def _remove_selected(self):
        self.parentWidget().parentWidget().on_remove_selected()

    def _clear_all(self):
        self.parentWidget().parentWidget().on_clear()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(url.toLocalFile().lower().endswith(".pdf") for url in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            paths = []
            for url in event.mimeData().urls():
                local_path = url.toLocalFile()
                if local_path.lower().endswith(".pdf") and os.path.isfile(local_path):
                    paths.append(local_path)
            if paths:
                self.parentWidget().parentWidget().add_files(paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(APP_WIDTH, APP_HEIGHT)
        self.setMinimumSize(640, 420)

        self._create_toolbar()
        self._create_central()
        self.setStatusBar(QStatusBar())

        # Keyboard shortcuts
        self._setup_shortcuts()

        # Initial hint
        self.statusBar().showMessage("Add PDFs via the Add button or drag-and-drop. Reorder, then click Merge.")

    def _create_toolbar(self):
        toolbar = QToolBar("Main")
        toolbar.setIconSize(QSize(20, 20))
        toolbar.setMovable(False)
        toolbar.setStyleSheet("""
            QToolBar {
                spacing: 6px;
                padding: 6px;
            }
            QToolButton {
                padding: 6px 10px;
            }
        """)

        style = self.style()

        self.action_add = QAction(QIcon.fromTheme("list-add", style.standardIcon(QStyle.SP_FileDialogNewFolder)), "Add PDFs", self)
        self.action_add.triggered.connect(self.on_add)

        self.action_remove = QAction(QIcon.fromTheme("list-remove", style.standardIcon(QStyle.SP_TrashIcon)), "Remove Selected", self)
        self.action_remove.triggered.connect(self.on_remove_selected)

        self.action_up = QAction(QIcon.fromTheme("go-up", style.standardIcon(QStyle.SP_ArrowUp)), "Move Up", self)
        self.action_up.triggered.connect(self.on_move_up)

        self.action_down = QAction(QIcon.fromTheme("go-down", style.standardIcon(QStyle.SP_ArrowDown)), "Move Down", self)
        self.action_down.triggered.connect(self.on_move_down)

        self.action_clear = QAction(QIcon.fromTheme("edit-clear", style.standardIcon(QStyle.SP_DialogResetButton)), "Clear", self)
        self.action_clear.triggered.connect(self.on_clear)

        self.action_merge = QAction(QIcon.fromTheme("document-save", style.standardIcon(QStyle.SP_DialogSaveButton)), "Merge", self)
        self.action_merge.triggered.connect(self.on_merge)

        toolbar.addAction(self.action_add)
        toolbar.addAction(self.action_remove)
        toolbar.addSeparator()
        toolbar.addAction(self.action_up)
        toolbar.addAction(self.action_down)
        toolbar.addSeparator()
        toolbar.addAction(self.action_clear)
        toolbar.addSeparator()
        toolbar.addAction(self.action_merge)

        self.addToolBar(toolbar)

    def _create_central(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Files to Merge")
        title.setStyleSheet("font-size: 16px; font-weight: 600;")
        header_layout.addWidget(title)
        header_layout.addStretch(1)

        hint = QLabel("Tip: Drag and drop PDFs here")
        hint.setStyleSheet("color: palette(mid);")
        header_layout.addWidget(hint)

        self.list_widget = DraggableListWidget()

        footer = QWidget()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(0, 0, 0, 0)

        btn_add = QPushButton("Add PDFs")
        btn_add.clicked.connect(self.on_add)

        btn_remove = QPushButton("Remove Selected")
        btn_remove.clicked.connect(self.on_remove_selected)

        btn_up = QPushButton("Move Up")
        btn_up.clicked.connect(self.on_move_up)

        btn_down = QPushButton("Move Down")
        btn_down.clicked.connect(self.on_move_down)

        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.on_clear)

        btn_merge = QPushButton("Merge…")
        btn_merge.setDefault(True)
        btn_merge.clicked.connect(self.on_merge)
        btn_merge.setStyleSheet("font-weight: 600;")

        for b in (btn_add, btn_remove, btn_up, btn_down, btn_clear):
            b.setAutoDefault(False)

        footer_layout.addWidget(btn_add)
        footer_layout.addWidget(btn_remove)
        footer_layout.addStretch(1)
        footer_layout.addWidget(btn_up)
        footer_layout.addWidget(btn_down)
        footer_layout.addStretch(2)
        footer_layout.addWidget(btn_clear)
        footer_layout.addWidget(btn_merge)

        layout.addWidget(header)
        layout.addWidget(self.list_widget, 1)
        layout.addWidget(footer)

        self.setCentralWidget(container)

    def _setup_shortcuts(self):
        self.action_add.setShortcut("Ctrl+O")
        self.action_merge.setShortcut("Ctrl+S")
        self.action_remove.setShortcut("Del")
        self.action_clear.setShortcut("Ctrl+L")
        self.action_up.setShortcut("Ctrl+Up")
        self.action_down.setShortcut("Ctrl+Down")

    def add_files(self, paths: List[str]):
        added = 0
        for path in paths:
            norm = os.path.normpath(path)
            if not norm.lower().endswith(".pdf"):
                continue
            if not os.path.isfile(norm):
                continue
            # avoid duplicates in list
            if not any(self.list_widget.item(i).data(Qt.UserRole) == norm for i in range(self.list_widget.count())):
                item = QListWidgetItem(os.path.basename(norm))
                item.setToolTip(norm)
                item.setData(Qt.UserRole, norm)
                self.list_widget.addItem(item)
                added += 1
        if added:
            self.statusBar().showMessage(f"Added {added} file(s).", 3000)

    def on_add(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select PDF files", "", "PDF Files (*.pdf)")
        if files:
            self.add_files(files)

    def on_remove_selected(self):
        rows = sorted({i.row() for i in self.list_widget.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for r in rows:
            self.list_widget.takeItem(r)
        self.statusBar().showMessage(f"Removed {len(rows)} item(s).", 3000)

    def on_clear(self):
        if self.list_widget.count() == 0:
            return
        reply = QMessageBox.question(self, "Clear List", "Remove all files from the list?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.list_widget.clear()
            self.statusBar().showMessage("Cleared list.", 3000)

    def _move_selected(self, direction: int):
        # direction: -1 up, +1 down
        count = self.list_widget.count()
        if count <= 1:
            return
        selected_rows = [i.row() for i in self.list_widget.selectedIndexes()]
        if not selected_rows:
            return

        # preserve selection while moving; move in proper order
        if direction < 0:
            rows = sorted(set(selected_rows))
        else:
            rows = sorted(set(selected_rows), reverse=True)

        for row in rows:
            new_row = row + direction
            if 0 <= new_row < count:
                item = self.list_widget.takeItem(row)
                self.list_widget.insertItem(new_row, item)
                self.list_widget.setItemSelected(item, True)

        self.statusBar().showMessage("Reordered.", 1500)

    def on_move_up(self):
        self._move_selected(-1)

    def on_move_down(self):
        self._move_selected(1)

    def _collect_pdf_paths(self) -> List[str]:
        return [self.list_widget.item(i).data(Qt.UserRole) for i in range(self.list_widget.count())]

    def on_merge(self):
        paths = self._collect_pdf_paths()
        if not paths:
            QMessageBox.information(self, "No Files", "Please add at least one PDF to merge.")
            return
        if len(paths) == 1:
            reply = QMessageBox.question(self, "Single File",
                                         "Only one file is in the list. Continue to save a copy?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply != QMessageBox.Yes:
                return

        out_path, _ = QFileDialog.getSaveFileName(self, "Save Merged PDF", "merged.pdf", "PDF Files (*.pdf)")
        if not out_path:
            return
        if not out_path.lower().endswith(".pdf"):
            out_path += ".pdf"

        try:
            self._merge_pdfs(paths, out_path)
        except Exception as e:
            QMessageBox.critical(self, "Merge Failed", f"An error occurred while merging:\n\n{e}")
            return

        self.statusBar().showMessage(f"Merged {len(paths)} file(s) → {out_path}", 5000)
        QMessageBox.information(self, "Success", f"Successfully merged {len(paths)} file(s).\n\nSaved to:\n{out_path}")

    def _merge_pdfs(self, paths: List[str], output_path: str):
        writer = PdfWriter()
        for p in paths:
            # Ensure file is readable
            reader = PdfReader(p)
            for page in reader.pages:
                writer.add_page(page)
            # keep metadata from the first doc if available
            if reader.metadata and len(writer.metadata) == 0:
                writer.add_metadata(reader.metadata)
        # ensure target dir exists
        out_dir = os.path.dirname(os.path.abspath(output_path))
        if out_dir and not os.path.exists(out_dir):
            os.makedirs(out_dir, exist_ok=True)
        with open(output_path, "wb") as f:
            writer.write(f)


def apply_modern_palette(app: QApplication):
    # Subtle modern palette that respects system theme, with slight tweaks.
    palette = app.palette()
    # If in light mode, slightly adjust mid tones
    base = palette.color(QPalette.Base)
    text = palette.color(QPalette.Text)
    window = palette.color(QPalette.Window)

    # Create a gentle contrast for borders and alternates
    mid = QColor.fromRgb(
        int((base.red() * 0.85 + window.red() * 0.15)),
        int((base.green() * 0.85 + window.green() * 0.15)),
        int((base.blue() * 0.85 + window.blue() * 0.15)),
    )
    palette.setColor(QPalette.AlternateBase, QColor(mid).lighter(102))
    palette.setColor(QPalette.Mid, mid)

    app.setPalette(palette)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    apply_modern_palette(app)

    # Use platform-appropriate icons where possible
    app.setWindowIcon(QIcon.fromTheme("application-pdf"))

    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()