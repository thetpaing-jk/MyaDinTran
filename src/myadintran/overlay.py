from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPalette
from PyQt6.QtWidgets import QApplication, QLabel, QWidget


class TranslationOverlay(QWidget):
    def __init__(self, font_size: int, opacity: float) -> None:
        super().__init__()
        self.dragging = False
        self.drag_offset = QPoint()
        self.locked = False
        self.opacity = opacity

        self.setWindowTitle("MyaDinTran Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.label = QLabel(self)
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setFont(QFont("Myanmar Text", font_size))
        self._apply_style()

        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(0, 0, 0, 0))
        self.setPalette(palette)
        self.resize(720, 110)
        self.move_to_default_position()
        self.set_text("MyaDinTran")

    def set_text(self, text: str) -> None:
        self.label.setText(text)
        self.label.setGeometry(0, 0, self.width(), self.height())

    def set_font_size(self, font_size: int) -> None:
        font = self.label.font()
        font.setPointSize(font_size)
        self.label.setFont(font)

    def set_background_opacity(self, opacity: float) -> None:
        self.opacity = opacity
        self._apply_style()

    def set_locked(self, locked: bool) -> None:
        self.locked = locked
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, locked)

    def move_to_default_position(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        x = area.left() + max(20, (area.width() - self.width()) // 2)
        y = area.top() + max(20, area.height() - self.height() - 86)
        self.move(x, y)

    def move_away_from_region(self, region) -> None:
        center = QPoint((region.left + region.right) // 2, (region.top + region.bottom) // 2)
        screen = QApplication.screenAt(center) or QApplication.primaryScreen()
        if screen is None:
            return

        area = screen.availableGeometry()
        margin = 18
        x = center.x() - self.width() // 2
        x = min(max(x, area.left() + margin), area.right() - self.width() - margin)

        above_y = region.top - self.height() - margin
        below_y = region.bottom + margin
        if above_y >= area.top() + margin:
            y = above_y
        elif below_y + self.height() <= area.bottom() - margin:
            y = below_y
        else:
            y = area.top() + margin

        y = min(max(y, area.top() + margin), area.bottom() - self.height() - margin)
        self.move(x, y)

    def ensure_visible_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        geometry = self.frameGeometry()
        if area.contains(geometry):
            return
        x = min(max(geometry.left(), area.left() + 12), area.right() - self.width() - 12)
        y = min(max(geometry.top(), area.top() + 12), area.bottom() - self.height() - 12)
        self.move(x, y)

    def _apply_style(self) -> None:
        alpha = max(20, min(230, int(self.opacity * 245)))
        self.label.setStyleSheet(
            f"""
            QLabel {{
                color: #ffffff;
                padding: 12px 18px;
                background: rgba(0, 0, 0, {alpha});
                border: 1px solid rgba(255, 255, 255, 80);
                border-radius: 8px;
            }}
            """
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.label.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self.locked or event.button() != Qt.MouseButton.LeftButton:
            return
        self.dragging = True
        self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self.dragging and not self.locked:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self.dragging = False

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        super().paintEvent(event)
