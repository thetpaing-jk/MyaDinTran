from __future__ import annotations

from PyQt6.QtCore import QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget

from myadintran.capture import CaptureRegion


class RegionSelector(QWidget):
    selected = pyqtSignal(CaptureRegion)
    cancelled = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self.origin = None
        self.current = None
        self.selection = QRect()

        screens = QApplication.screens()
        self.virtual_geometry = screens[0].geometry()
        for screen in screens[1:]:
            self.virtual_geometry = self.virtual_geometry.united(screen.geometry())

        self.setGeometry(self.virtual_geometry)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Window
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.origin = event.position().toPoint()
        self.current = self.origin
        self.selection = QRect(self.origin, self.current)
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self.origin is None:
            return
        self.current = event.position().toPoint()
        self.selection = QRect(self.origin, self.current).normalized()
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self.origin is None:
            return
        rect = self.selection.normalized()
        self.origin = None
        self.hide()
        offset = self.virtual_geometry.topLeft()
        self.selected.emit(
            CaptureRegion(
                rect.left() + offset.x(),
                rect.top() + offset.y(),
                rect.left() + rect.width() + offset.x(),
                rect.top() + rect.height() + offset.y(),
            )
        )

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 115))
        if self.selection.isNull():
            return
        painter.fillRect(self.selection, QColor(40, 140, 255, 45))
        painter.setPen(QPen(QColor(80, 180, 255), 2))
        painter.drawRect(self.selection)

    def showEvent(self, event) -> None:  # noqa: N802
        self.raise_()
        self.activateWindow()
        self.setFocus()
        super().showEvent(event)
