from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

from PyQt6.QtCore import QPoint, QProcess, QRectF, QSize, Qt, QThreadPool, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QIntValidator, QPainter
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from myadintran.cache import TranslationCache
from myadintran.capture import ScreenCapture
from myadintran.hotkeys import HotkeyManager
from myadintran.ocr import TesseractOcr
from myadintran.overlay import TranslationOverlay
from myadintran.pipeline import SubtitlePipeline
from myadintran.region_selector import RegionSelector
from myadintran.settings import load_settings, save_env_settings
from myadintran.translator import ApiUsageSnapshot, create_translator
from myadintran.update_checker import UpdateInfo, download_update_installer, fetch_update_info
from myadintran.workers import FunctionWorker
from myadintran import __version__


OCR_ONLY_TEST_MODE = False


def app_icon_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "myadintran" / "assets" / "myadintran.ico"
    return Path(__file__).resolve().parent / "assets" / "myadintran.ico"


def app_icon() -> QIcon:
    icon_path = app_icon_path()
    if icon_path.exists():
        return QIcon(str(icon_path))
    return QIcon()


APP_STYLES = """
QWidget {
    background: transparent;
    color: #f4f6fb;
    font-family: "Segoe UI";
    font-size: 12px;
}
QFrame#Root {
    background: #101217;
    border: 1px solid #242833;
    border-radius: 8px;
}
QWidget#TitleBar {
    background: #17191f;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}
QFrame#Sidebar {
    background: #111318;
    border-right: 1px solid #242833;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: #101217;
    width: 8px;
    margin: 2px 0 2px 0;
}
QScrollBar::handle:vertical {
    background: #343a47;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0;
}
QFrame#Card {
    background: #171a21;
    border: 1px solid #2a2e3a;
    border-radius: 8px;
}
QFrame#RegionTarget {
    background: #10151d;
    border: 1px dashed #32a6ff;
    border-radius: 6px;
}
QFrame#PreviewFrame {
    background: #0b0d12;
    border: 1px solid #202531;
    border-radius: 8px;
}
QFrame#HistoryRow {
    background: #14171d;
    border: 1px solid #252a35;
    border-radius: 6px;
}
QWidget#ToggleRow {
    border-radius: 6px;
}
QWidget#ToggleRow:hover {
    background: #1d2129;
}
QLabel#SectionTitle {
    color: #6f7480;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0px;
}
QLabel#TitleText {
    color: #9298a6;
    font-family: "Consolas";
    font-size: 12px;
    font-weight: 700;
}
QLabel#Muted {
    color: #7d8491;
}
QLabel#ValueText {
    color: #f4f6fb;
    font-size: 11px;
    font-weight: 700;
}
QLabel#Badge {
    color: #a9ccff;
    background: #152437;
    border: 1px solid #2c577d;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#LiveBadge {
    color: #2ce2a4;
    background: #17332c;
    border: 1px solid #2b7c67;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 10px;
    font-weight: 800;
}
QLabel#StatusBadge {
    color: #bba7ff;
    background: #221a35;
    border: 1px solid #514072;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#MetricGood {
    color: #28d598;
    background: #102920;
    border: 1px solid #245a48;
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#SourceBox {
    color: #c8ccd6;
    background: #11141b;
    border: 1px solid #202634;
    border-radius: 8px;
    padding: 10px 14px;
    font-style: italic;
}
QLabel#TranslationBox {
    color: #f6f2ff;
    background: #151123;
    border: 1px solid #44325f;
    border-radius: 8px;
    padding: 12px 16px;
    font-family: "Myanmar Text";
}
QLabel#PreviewText {
    color: #f6f2ff;
    background: #151123;
    border: 1px solid #594078;
    border-radius: 7px;
    padding: 12px 16px;
    font-family: "Myanmar Text";
}
QPushButton {
    background: #171a21;
    border: 1px solid #3a404d;
    border-radius: 6px;
    color: #f4f6fb;
    min-height: 30px;
    padding: 0 14px;
    font-weight: 700;
}
QPushButton:hover {
    background: #20242d;
    border-color: #596173;
}
QPushButton:pressed {
    background: #12151c;
}
QPushButton[variant="primary"] {
    color: #54f0b4;
    border-color: #365e52;
}
QPushButton[variant="warning"] {
    color: #ffd66e;
    border-color: #6a5a30;
}
QPushButton[variant="danger"] {
    color: #ff6969;
    border-color: #69333b;
}
QPushButton#WindowButton {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #9aa2b2;
    min-height: 30px;
    max-height: 30px;
    min-width: 36px;
    max-width: 36px;
    padding: 0;
    font-size: 15px;
}
QPushButton#WindowButton:hover {
    background: #242934;
    color: #f4f6fb;
}
QPushButton#CloseWindowButton {
    background: transparent;
    border: none;
    border-radius: 4px;
    color: #9aa2b2;
    min-height: 30px;
    max-height: 30px;
    min-width: 36px;
    max-width: 36px;
    padding: 0;
    font-size: 15px;
}
QPushButton#CloseWindowButton:hover {
    background: #7d2f37;
    color: #ffffff;
}
QSlider::groove:horizontal {
    background: #2b2f39;
    height: 3px;
    border-radius: 1px;
}
QSlider::sub-page:horizontal {
    background: #8b6cf6;
    height: 3px;
    border-radius: 1px;
}
QSlider::handle:horizontal {
    background: #aa8cff;
    border: 2px solid #d8c9ff;
    width: 13px;
    height: 13px;
    margin: -6px 0;
    border-radius: 7px;
}
QLineEdit {
    background: #111318;
    border: 1px solid #323845;
    border-radius: 7px;
    color: #f4f6fb;
    min-height: 34px;
    padding: 0 12px;
    font-weight: 700;
}
QLineEdit:focus {
    border-color: #3d89c8;
}
QComboBox {
    background: #111318;
    border: 1px solid #323845;
    border-radius: 7px;
    color: #f4f6fb;
    min-height: 34px;
    padding: 0 12px;
    font-weight: 700;
}
QComboBox:focus {
    border-color: #3d89c8;
}
QComboBox QAbstractItemView {
    background: #111318;
    border: 1px solid #323845;
    selection-background-color: #1f3c57;
    selection-color: #ffffff;
    outline: 0;
    padding: 4px;
}
QComboBox QAbstractItemView::item {
    min-height: 28px;
    padding: 6px 10px;
    color: #d8ddeb;
}
QComboBox QAbstractItemView::item:hover {
    background: #1d2734;
}
QComboBox QAbstractItemView::item:selected {
    background: #254967;
    color: #ffffff;
}
"""


def elide(text: str, limit: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[: max(0, limit - 3)] + "..."


def compact_status(status: str) -> str:
    lowered = status.lower()
    if "quota" in lowered:
        return "quota exceeded"
    if "cooldown" in lowered:
        return "cooldown"
    if "free-tier" in lowered or "limit" in lowered:
        return "queued"
    if "queued" in lowered:
        return "queued"
    if "cache hit" in lowered:
        return "cache hit"
    if "translating" in lowered:
        return "translating"
    if "translated" in lowered:
        return "translated"
    if "running" in lowered:
        return "live"
    if "paused" in lowered:
        return "paused"
    if "stopped" in lowered:
        return "stopped"
    return elide(status, 24)


def compact_number(value: int | None) -> str:
    if value is None:
        return "--"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}k"
    return str(value)


def usage_summary(usage: ApiUsageSnapshot | None) -> str:
    if usage is None:
        return "token status unknown"
    if usage.remaining_tokens is not None:
        return f"remaining {compact_number(usage.remaining_tokens)} tok"
    if usage.remaining_requests is not None:
        return f"remaining {compact_number(usage.remaining_requests)} req"
    if usage.total_tokens is not None:
        return f"used {compact_number(usage.total_tokens)} tok"
    return "token data unavailable"


def usage_footer_value(usage: ApiUsageSnapshot | None) -> str:
    if usage is None:
        return "--"
    if usage.remaining_tokens is not None:
        return compact_number(usage.remaining_tokens)
    if usage.total_tokens is not None:
        return compact_number(usage.total_tokens)
    return "--"


def usage_footer_label(usage: ApiUsageSnapshot | None) -> str:
    if usage is None:
        return "tokens"
    if usage.remaining_tokens is not None:
        return "tokens left"
    if usage.total_tokens is not None:
        return "last tokens"
    return "tokens"


def usage_tooltip(usage: ApiUsageSnapshot | None) -> str:
    if usage is None:
        return "Token status appears after a successful API request."

    lines = [f"Provider: {usage.provider}"]
    if usage.input_tokens is not None:
        lines.append(f"Input tokens: {usage.input_tokens}")
    if usage.output_tokens is not None:
        lines.append(f"Output tokens: {usage.output_tokens}")
    if usage.total_tokens is not None:
        lines.append(f"Total tokens: {usage.total_tokens}")
    if usage.remaining_tokens is not None:
        lines.append(f"Remaining tokens: {usage.remaining_tokens}")
    if usage.remaining_requests is not None:
        lines.append(f"Remaining requests: {usage.remaining_requests}")
    if usage.reset_tokens:
        lines.append(f"Token reset: {usage.reset_tokens}")
    if usage.reset_requests:
        lines.append(f"Request reset: {usage.reset_requests}")
    if usage.note:
        lines.append(usage.note)
    return "\n".join(lines)


def set_myanmar_text(label: QLabel, text: str, base_size: int, minimum_size: int) -> None:
    clean = text.strip() or " "
    length = len(clean)
    size = base_size
    if length > 90:
        size -= 6
    elif length > 60:
        size -= 4
    elif length > 36:
        size -= 2
    size = max(minimum_size, size)
    label.setFont(QFont("Myanmar Text", size))
    label.setText(clean)


class Switch(QCheckBox):
    def __init__(self, checked: bool = False) -> None:
        super().__init__()
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(48, 24)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(48, 24)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        enabled = self.isEnabled()
        checked = self.isChecked()
        bg = QColor("#7e61d4" if checked else "#3a3f49")
        knob = QColor("#ddd6ff" if checked else "#8d929d")
        if not enabled:
            bg = QColor("#2a2e36")
            knob = QColor("#636873")

        width = self.width()
        height = self.height()
        painter.setBrush(bg)
        painter.drawRoundedRect(QRectF(0, 2, width, height - 4), (height - 4) / 2, (height - 4) / 2)
        painter.setBrush(knob)
        knob_size = height - 10
        painter.drawEllipse(QRectF(width - knob_size - 5 if checked else 5, 5, knob_size, knob_size))


class ToggleRow(QWidget):
    def __init__(self, label_text: str, switch: Switch) -> None:
        super().__init__()
        self.switch = switch
        self.setObjectName("ToggleRow")
        self.setMinimumHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor if switch.isEnabled() else Qt.CursorShape.ArrowCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        label = QLabel(label_text)
        label.setObjectName("Muted")
        label.setMinimumHeight(24)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(label)
        layout.addStretch()
        layout.addWidget(switch)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.switch.isEnabled()
            and not self.switch.geometry().contains(event.position().toPoint())
        ):
            self.switch.toggle()
        super().mouseReleaseEvent(event)


class TitleBar(QWidget):
    def __init__(self, window: QMainWindow) -> None:
        super().__init__()
        self.window = window
        self.drag_offset = QPoint()
        self.setObjectName("TitleBar")
        self.setFixedHeight(44)

        min_button = QPushButton("-")
        min_button.setObjectName("WindowButton")
        min_button.clicked.connect(window.showMinimized)

        close_button = QPushButton("x")
        close_button.setObjectName("CloseWindowButton")
        close_button.clicked.connect(window.close)

        title = QLabel("myadintran")
        title.setObjectName("TitleText")

        self.live_badge = QLabel("READY")
        self.live_badge.setObjectName("LiveBadge")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 10, 0)
        layout.setSpacing(8)
        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(self.live_badge)
        layout.addSpacing(8)
        layout.addWidget(min_button)
        layout.addWidget(close_button)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.window.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.window.move(event.globalPosition().toPoint() - self.drag_offset)


class Card(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Card")


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget, settings) -> None:
        super().__init__(parent)
        self.setWindowTitle("settings - api configuration")
        self.setWindowIcon(app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.resize(720, 760)
        self.setMinimumSize(640, 620)
        self.setStyleSheet(APP_STYLES)
        self.verified = False

        root = QFrame()
        root.setObjectName("Root")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_title())
        root_layout.addWidget(self._build_content(), 1)
        root_layout.addWidget(self._build_actions())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(root)

        self.provider_combo.setCurrentText(
            "OpenAI" if settings.translation_provider == "openai" else "Gemini"
        )
        self.gemini_key_input.setText(settings.gemini_api_key)
        self.gemini_model_input.setText(settings.gemini_model)
        self.openai_key_input.setText(settings.openai_api_key)
        self.openai_model_input.setText(settings.openai_model)
        self.provider_changed()
        self.set_interval(settings.translation_min_interval_ms)

    def _build_title(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TitleBar")
        bar.setFixedHeight(42)

        title = QLabel("settings • api configuration")
        title.setObjectName("TitleText")

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(22, 0, 22, 0)
        layout.addWidget(title)
        layout.addStretch()
        return bar

    def _build_content(self) -> QWidget:
        content = QWidget()
        content.setMinimumWidth(600)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(18)

        layout.addWidget(self._section_title("API KEY"))
        layout.addWidget(self._build_api_card())
        layout.addWidget(self._section_title("API CALLING INTERVAL"))
        layout.addWidget(self._build_interval_card())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll

    def _build_api_card(self) -> QWidget:
        card = Card()
        self.api_card = card
        card.setMinimumWidth(600)
        card.setMinimumHeight(470)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 18)
        layout.setSpacing(10)

        provider_label = QLabel("Translation provider")
        provider_label.setObjectName("ValueText")
        provider_label.setMinimumHeight(20)
        self.provider_combo = QComboBox()
        self.provider_combo.setFixedHeight(36)
        self.provider_combo.addItems(["Gemini", "OpenAI"])

        title = QLabel("API keys")
        title.setObjectName("ValueText")
        title.setMinimumHeight(20)
        hint = QLabel("Choose Gemini or OpenAI. Only the selected provider is used for translation.")
        hint.setObjectName("Muted")
        hint.setMinimumHeight(22)

        gemini_label = QLabel("Gemini API key")
        gemini_label.setObjectName("ValueText")
        gemini_label.setMinimumHeight(20)
        self.gemini_key_input = QLineEdit()
        self.gemini_key_input.setFixedHeight(36)
        self.gemini_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key_input.setPlaceholderText("AIza...")

        self.gemini_eye_button = self._button("Show")
        self.gemini_eye_button.setFixedWidth(58)
        self.gemini_eye_button.clicked.connect(lambda: self.toggle_key_visibility(self.gemini_key_input, self.gemini_eye_button))

        gemini_key_row = QHBoxLayout()
        gemini_key_row.addWidget(self.gemini_key_input, 1)
        gemini_key_row.addWidget(self.gemini_eye_button)

        gemini_model_label = QLabel("Gemini model")
        gemini_model_label.setObjectName("ValueText")
        gemini_model_label.setMinimumHeight(20)
        self.gemini_model_input = QLineEdit()
        self.gemini_model_input.setFixedHeight(36)
        self.gemini_model_input.setPlaceholderText("gemini-2.5-flash-lite")
        self.gemini_model_input.setText("gemini-2.5-flash-lite")
        self.gemini_group = QWidget()
        self.gemini_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        gemini_layout = QVBoxLayout(self.gemini_group)
        gemini_layout.setContentsMargins(0, 0, 0, 0)
        gemini_layout.setSpacing(9)
        gemini_layout.addWidget(gemini_label)
        gemini_layout.addLayout(gemini_key_row)
        gemini_layout.addWidget(gemini_model_label)
        gemini_layout.addWidget(self.gemini_model_input)

        openai_label = QLabel("OpenAI API key")
        openai_label.setObjectName("ValueText")
        openai_label.setMinimumHeight(20)
        self.openai_key_input = QLineEdit()
        self.openai_key_input.setFixedHeight(36)
        self.openai_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.openai_key_input.setPlaceholderText("sk-...")

        self.openai_eye_button = self._button("Show")
        self.openai_eye_button.setFixedWidth(58)
        self.openai_eye_button.clicked.connect(lambda: self.toggle_key_visibility(self.openai_key_input, self.openai_eye_button))

        openai_key_row = QHBoxLayout()
        openai_key_row.addWidget(self.openai_key_input, 1)
        openai_key_row.addWidget(self.openai_eye_button)

        openai_model_label = QLabel("OpenAI model")
        openai_model_label.setObjectName("ValueText")
        openai_model_label.setMinimumHeight(20)
        self.openai_model_input = QLineEdit()
        self.openai_model_input.setFixedHeight(36)
        self.openai_model_input.setPlaceholderText("gpt-5.4-mini")
        self.openai_model_input.setText("gpt-5.4-mini")
        self.openai_group = QWidget()
        self.openai_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        openai_layout = QVBoxLayout(self.openai_group)
        openai_layout.setContentsMargins(0, 0, 0, 0)
        openai_layout.setSpacing(9)
        openai_layout.addWidget(openai_label)
        openai_layout.addLayout(openai_key_row)
        openai_layout.addWidget(openai_model_label)
        openai_layout.addWidget(self.openai_model_input)

        self.verify_button = self._button("Verify selected provider", "primary")
        self.verify_button.setFixedHeight(34)
        self.verify_button.clicked.connect(self.verify_key)
        self.verify_status = QLabel("Not verified yet")
        self.verify_status.setObjectName("StatusBadge")
        self.verify_status.setFixedHeight(24)
        self.verify_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.usage_status = QLabel("Token status: not checked")
        self.usage_status.setObjectName("StatusBadge")
        self.usage_status.setMinimumHeight(24)
        self.usage_status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        model_hint = QLabel("Gemini uses Google AI Studio keys. OpenAI uses platform.openai.com API keys.")
        model_hint.setObjectName("Muted")
        model_hint.setMinimumHeight(22)

        layout.addWidget(provider_label)
        layout.addWidget(self.provider_combo)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addWidget(self.gemini_group)
        layout.addWidget(self.openai_group)
        layout.addWidget(self.verify_button)
        layout.addWidget(self.verify_status, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.usage_status, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(6)
        layout.addWidget(model_hint)
        self.provider_combo.currentTextChanged.connect(self.provider_changed)
        return card

    def _build_interval_card(self) -> QWidget:
        card = Card()
        card.setMinimumWidth(600)
        card.setMinimumHeight(245)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        preset_row = QHBoxLayout()
        for interval in (500, 1000, 1500, 2000, 4200):
            button = self._button(f"{interval}ms")
            button.clicked.connect(lambda checked=False, value=interval: self.set_interval(value))
            preset_row.addWidget(button)

        self.interval_input = QLineEdit()
        self.interval_input.setFixedHeight(36)
        self.interval_input.setValidator(QIntValidator(0, 60000, self))
        self.interval_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.interval_input.editingFinished.connect(self.interval_input_changed)

        self.interval_slider = QSlider(Qt.Orientation.Horizontal)
        self.interval_slider.setRange(200, 6000)
        self.interval_slider.valueChanged.connect(self.interval_slider_changed)

        hint_row = QHBoxLayout()
        fast = QLabel("200ms • fast")
        fast.setObjectName("Muted")
        slow = QLabel("6000ms • slow/free-tier safe")
        slow.setObjectName("Muted")
        hint_row.addWidget(fast)
        hint_row.addStretch()
        hint_row.addWidget(slow)

        layout.addWidget(QLabel("Preset intervals"))
        layout.addLayout(preset_row)
        layout.addWidget(QLabel("Custom interval"))
        layout.addWidget(self.interval_input)
        layout.addWidget(self.interval_slider)
        layout.addLayout(hint_row)
        return card

    def _build_actions(self) -> QWidget:
        footer = QWidget()
        footer.setFixedHeight(58)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(22, 10, 22, 14)
        layout.addStretch()

        cancel = self._button("Cancel")
        cancel.clicked.connect(self.reject)
        save = self._button("Save settings", "primary")
        save.clicked.connect(self.accept)
        layout.addWidget(cancel)
        layout.addWidget(save)
        return footer

    def provider_changed(self) -> None:
        self.verify_status.setText("Not verified yet")
        self.usage_status.setText("Token status: not checked")
        self.usage_status.setToolTip(usage_tooltip(None))
        is_openai = self.provider_combo.currentText().strip().lower() == "openai"
        self.gemini_group.setVisible(not is_openai)
        self.openai_group.setVisible(is_openai)

    def toggle_key_visibility(self, input_box: QLineEdit, button: QPushButton) -> None:
        hidden = input_box.echoMode() == QLineEdit.EchoMode.Password
        input_box.setEchoMode(QLineEdit.EchoMode.Normal if hidden else QLineEdit.EchoMode.Password)
        button.setText("Hide" if hidden else "Show")

    def verify_key(self) -> None:
        provider, api_key, model = self.selected_provider_config()
        if not api_key:
            self.verify_status.setText("API key is not set")
            return

        self.verify_button.setEnabled(False)
        self.verify_status.setText("Verifying...")
        worker = FunctionWorker(self._verify_key_request, provider, api_key, model)
        worker.signals.finished.connect(self._verify_finished)
        worker.signals.failed.connect(self._verify_failed)
        QThreadPool.globalInstance().start(worker)

    def _verify_key_request(
        self, provider: str, api_key: str, model: str
    ) -> tuple[str, ApiUsageSnapshot | None]:
        translator = create_translator(provider, api_key, model)
        translated = translator.translate_to_myanmar("Hello.")
        return translated, getattr(translator, "last_usage", None)

    def _verify_finished(self, result: tuple[str, ApiUsageSnapshot | None]) -> None:
        self.verified = True
        self.verify_button.setEnabled(True)
        self.verify_status.setText("Verified")
        translated, api_usage = result
        self.verify_status.setToolTip(translated)
        self.usage_status.setText(usage_summary(api_usage))
        self.usage_status.setToolTip(usage_tooltip(api_usage))

    def _verify_failed(self, error: str) -> None:
        self.verified = False
        self.verify_button.setEnabled(True)
        if "429" in error or "quota" in error.casefold():
            self.verify_status.setText("Quota exceeded")
        else:
            self.verify_status.setText("Verify failed")
        self.verify_status.setToolTip(error)
        self.usage_status.setText("Token status unavailable")
        self.usage_status.setToolTip(error)

    def interval_slider_changed(self, value: int) -> None:
        self.interval_input.setText(str(value))

    def interval_input_changed(self) -> None:
        value = self.interval_ms()
        self.interval_slider.blockSignals(True)
        self.interval_slider.setValue(min(max(value, 200), 6000))
        self.interval_slider.blockSignals(False)

    def set_interval(self, value: int) -> None:
        self.interval_input.setText(str(value))
        self.interval_slider.setValue(min(max(value, 200), 6000))

    def interval_ms(self) -> int:
        text = self.interval_input.text().strip()
        return int(text) if text else 0

    def selected_provider_config(self) -> tuple[str, str, str]:
        provider = self.provider_combo.currentText().strip().lower()
        if provider == "openai":
            return (
                "openai",
                self.openai_key_input.text().strip(),
                self.openai_model_input.text().strip() or "gpt-5.4-mini",
            )
        return (
            "gemini",
            self.gemini_key_input.text().strip(),
            self.gemini_model_input.text().strip() or "gemini-2.5-flash-lite",
        )

    def values(self) -> tuple[str, str, str, str, str, int]:
        return (
            self.provider_combo.currentText().strip().lower(),
            self.gemini_key_input.text().strip(),
            self.gemini_model_input.text().strip() or "gemini-2.5-flash-lite",
            self.openai_key_input.text().strip(),
            self.openai_model_input.text().strip() or "gpt-5.4-mini",
            self.interval_ms(),
        )

    def _section_title(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    def _button(self, text: str, variant: str = "default") -> QPushButton:
        button = QPushButton(text)
        button.setProperty("variant", variant)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button



class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = load_settings()
        self.setWindowTitle("MyaDinTran")
        self.setWindowIcon(app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(920, 700)
        self.setMinimumSize(860, 650)
        self.setStyleSheet(APP_STYLES)

        self.overlay = TranslationOverlay(
            font_size=self.settings.overlay_font_size,
            opacity=self.settings.overlay_opacity,
        )

        self.region_selector: RegionSelector | None = None
        self.pipeline: SubtitlePipeline | None = None
        self.hotkeys = HotkeyManager()
        self.hotkeys.start_requested.connect(self.start)
        self.hotkeys.pause_resume_requested.connect(self.toggle_pause)
        self.hotkeys.stop_requested.connect(self.stop)
        self.hotkeys.toggle_overlay_requested.connect(self.toggle_overlay_visibility)

        self.history: deque[tuple[str, str]] = deque(maxlen=5)
        self.translated_count = 0
        self.cache_hits = 0
        self.total_latency = 0
        self.latency_samples = 0
        self.last_api_usage: ApiUsageSnapshot | None = None
        self._paused_before_selection = True
        self.update_worker: FunctionWorker | None = None
        self.update_download_worker: FunctionWorker | None = None

        self._build_ui()
        self._init_pipeline()
        self._init_hotkeys()
        QTimer.singleShot(1200, self.check_for_updates)

    def _build_ui(self) -> None:
        root = QFrame()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        self.title_bar = TitleBar(self)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar_shell())
        body.addWidget(self._build_main_panel_shell(), 1)

        footer = self._build_footer()

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self.title_bar)
        root_layout.addLayout(body, 1)
        root_layout.addWidget(footer)

    def _build_sidebar_shell(self) -> QWidget:
        shell = QFrame()
        shell.setObjectName("Sidebar")
        shell.setFixedWidth(305)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._build_sidebar())

        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)
        return shell

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setMinimumWidth(285)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(16)

        layout.addWidget(self._section_title("SUBTITLE REGION"))
        layout.addWidget(self._build_region_card())
        layout.addWidget(self._section_title("DISPLAY"))
        layout.addWidget(self._build_display_card())
        layout.addWidget(self._section_title("OPTIONS"))
        layout.addWidget(self._build_options_card())
        layout.addWidget(self._section_title("HOTKEYS"))
        layout.addWidget(self._build_hotkeys_card())
        layout.addStretch()
        return sidebar

    def _build_main_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(560)
        panel.setMinimumHeight(680)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 18, 26, 18)
        layout.setSpacing(16)
        layout.addWidget(self._build_translation_card())
        layout.addWidget(self._build_preview_card())
        layout.addWidget(self._build_history_card())
        return panel

    def _build_main_panel_shell(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._build_main_panel())
        return scroll

    def _build_region_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(166)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        region_frame = QFrame()
        region_frame.setObjectName("RegionTarget")
        region_frame.setFixedHeight(92)

        self.region_label = QLabel("No region selected")
        self.region_label.setObjectName("Muted")
        self.region_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        region_layout = QVBoxLayout(region_frame)
        region_layout.setContentsMargins(10, 10, 10, 10)
        region_layout.addWidget(self.region_label)

        select_button = self._button("Select region", "primary")
        select_button.clicked.connect(self.select_region)

        layout.addWidget(region_frame)
        layout.addWidget(select_button)
        return card

    def _build_display_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(136)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)

        self.font_value = self._value_label(f"{self.settings.overlay_font_size}px")
        self.font_slider = self._slider(16, 54, self.settings.overlay_font_size)
        self.font_slider.valueChanged.connect(self.update_font_size)
        layout.addLayout(self._setting_row("Font size", self.font_value))
        layout.addWidget(self.font_slider)

        opacity_percent = int(self.settings.overlay_opacity * 100)
        self.opacity_value = self._value_label(f"{opacity_percent}%")
        self.opacity_slider = self._slider(20, 100, opacity_percent)
        self.opacity_slider.valueChanged.connect(self.update_opacity)
        layout.addLayout(self._setting_row("Opacity", self.opacity_value))
        layout.addWidget(self.opacity_slider)
        return card

    def _build_options_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(164)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        self.lock_switch = Switch(False)
        self.lock_switch.toggled.connect(self.overlay.set_locked)
        layout.addWidget(self._switch_row("Click-through overlay", self.lock_switch))

        self.show_overlay_switch = Switch(True)
        self.show_overlay_switch.toggled.connect(self.set_overlay_enabled)
        layout.addWidget(self._switch_row("Show overlay", self.show_overlay_switch))

        self.cache_switch = Switch(True)
        self.cache_switch.setEnabled(False)
        layout.addWidget(self._switch_row("Cache translations", self.cache_switch))

        self.show_source_switch = Switch(True)
        self.show_source_switch.toggled.connect(self.set_source_visible)
        layout.addWidget(self._switch_row("Show source text", self.show_source_switch))
        return card

    def _build_hotkeys_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(166)
        layout = QGridLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(12)

        rows = [
            ("Start", "F8"),
            ("Pause / resume", "F9"),
            ("Stop", "F10"),
            ("Toggle overlay", "F11"),
        ]
        for row, (name, key) in enumerate(rows):
            label = QLabel(name)
            label.setObjectName("Muted")
            label.setMinimumHeight(24)
            badge = QLabel(key)
            badge.setObjectName("StatusBadge")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setMinimumHeight(24)
            layout.addWidget(label, row, 0)
            layout.addWidget(badge, row, 1)
        return card

    def _build_translation_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(300)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(self._badge("EN"))
        header.addWidget(self._muted_label("to"))
        header.addWidget(self._badge("MY"))
        header.addStretch()
        self.model_label = self._muted_label(self.active_provider_label())
        header.addWidget(self.model_label)
        layout.addLayout(header)

        self.source_text_label = QLabel("Waiting for source text.")
        self.source_text_label.setObjectName("SourceBox")
        self.source_text_label.setWordWrap(True)
        self.source_text_label.setMinimumHeight(62)
        self.source_text_label.setMaximumHeight(78)
        layout.addWidget(self.source_text_label)

        self.status_badge = QLabel("idle")
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_badge.setMinimumHeight(24)
        self.status_badge.setMaximumWidth(190)
        mid = QHBoxLayout()
        mid.addStretch()
        mid.addWidget(self.status_badge)
        mid.addStretch()
        layout.addLayout(mid)

        self.translation_text_label = QLabel()
        self.translation_text_label.setObjectName("TranslationBox")
        self.translation_text_label.setWordWrap(True)
        self.translation_text_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.translation_text_label.setMinimumHeight(128)
        set_myanmar_text(self.translation_text_label, "Waiting for translation.", 20, 16)
        layout.addWidget(self.translation_text_label)

        metrics = QHBoxLayout()
        self.latency_badge = QLabel("--ms")
        self.latency_badge.setObjectName("MetricGood")
        self.cache_badge = QLabel("cache ready")
        self.cache_badge.setObjectName("StatusBadge")
        self.usage_badge = QLabel("token status unknown")
        self.usage_badge.setObjectName("StatusBadge")
        self.usage_badge.setToolTip(usage_tooltip(None))
        metrics.addWidget(self.latency_badge)
        metrics.addStretch()
        metrics.addWidget(self.usage_badge)
        metrics.addWidget(self.cache_badge)
        layout.addLayout(metrics)
        return card

    def _build_preview_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(166)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 14, 22, 14)
        layout.setSpacing(8)
        layout.addWidget(self._section_title("OVERLAY PREVIEW"))

        frame = QFrame()
        frame.setObjectName("PreviewFrame")
        frame.setMinimumHeight(112)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(20, 14, 20, 14)

        self.preview_text_label = QLabel()
        self.preview_text_label.setObjectName("PreviewText")
        self.preview_text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_text_label.setWordWrap(True)
        self.preview_text_label.setMinimumHeight(76)
        set_myanmar_text(self.preview_text_label, "Overlay preview", 26, 18)
        frame_layout.addWidget(self.preview_text_label)

        layout.addWidget(frame)
        return card

    def _build_history_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(224)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 14, 22, 14)
        layout.setSpacing(9)

        header = QHBoxLayout()
        header.addWidget(self._muted_label("Translation history"))
        header.addStretch()
        clear_button = self._button("Clear")
        clear_button.clicked.connect(self.clear_history)
        header.addWidget(clear_button)
        layout.addLayout(header)

        self.history_rows: list[tuple[QFrame, QLabel, QLabel]] = []
        for _ in range(5):
            row = QFrame()
            row.setObjectName("HistoryRow")
            row.setFixedHeight(34)
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(10, 0, 10, 0)
            source = QLabel("")
            source.setObjectName("Muted")
            translated = QLabel("")
            translated.setStyleSheet('color: #bba7ff; font-family: "Myanmar Text"; font-size: 12px;')
            row_layout.addWidget(source, 1)
            row_layout.addWidget(translated, 1)
            row.hide()
            self.history_rows.append((row, source, translated))
            layout.addWidget(row)
        return card

    def _build_footer(self) -> QWidget:
        footer = QWidget()
        footer.setFixedHeight(56)
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(26, 8, 26, 12)
        layout.setSpacing(10)

        self.start_button = self._button("Start", "primary")
        self.start_button.clicked.connect(self.start)
        self.pause_button = self._button("Pause", "warning")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.stop_button = self._button("Stop", "danger")
        self.stop_button.clicked.connect(self.stop)
        self.settings_button = self._button("Settings")
        self.settings_button.clicked.connect(self.open_settings)

        layout.addWidget(self.start_button)
        layout.addWidget(self.pause_button)
        layout.addWidget(self.stop_button)
        layout.addWidget(self.settings_button)
        layout.addStretch()

        self.translated_stat = self._footer_stat("0", "translated")
        self.latency_stat = self._footer_stat("--", "avg latency")
        self.cache_stat = self._footer_stat("0", "cache hits")
        self.token_stat = self._footer_stat("--", "tokens")
        layout.addWidget(self.translated_stat)
        layout.addWidget(self.latency_stat)
        layout.addWidget(self.cache_stat)
        layout.addWidget(self.token_stat)
        return footer

    def _init_pipeline(self) -> None:
        if not OCR_ONLY_TEST_MODE and not self.active_api_key():
            self.pipeline = None
            self.set_status("Ready - add API key before translating")
            return

        try:
            capture = ScreenCapture()
            ocr = TesseractOcr(self.settings.tesseract_cmd)
            translator = None
            if not OCR_ONLY_TEST_MODE:
                translator = create_translator(
                    self.settings.translation_provider,
                    self.active_api_key(),
                    self.active_model(),
                )
            cache = TranslationCache(self.settings.cache_path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Startup error", str(exc))
            self.set_status(str(exc))
            return

        self.pipeline = SubtitlePipeline(
            capture=capture,
            ocr=ocr,
            translator=translator,
            cache=cache,
            interval_ms=self.settings.capture_interval_ms,
            stable_text_frames=self.settings.stable_text_frames,
            translation_min_interval_ms=self.settings.translation_min_interval_ms,
            ocr_only=OCR_ONLY_TEST_MODE,
        )
        self.pipeline.source_text.connect(self.set_source_text)
        self.pipeline.translated.connect(self.overlay.set_text)
        self.pipeline.translated.connect(self.show_overlay_if_enabled)
        self.pipeline.translation_event.connect(self.on_translation_event)
        self.pipeline.api_usage.connect(self.on_api_usage)
        self.pipeline.status.connect(self.set_status)
        if OCR_ONLY_TEST_MODE:
            self.set_status("OCR test mode - API disabled")

    def _init_hotkeys(self) -> None:
        try:
            self.hotkeys.start()
        except Exception as exc:  # noqa: BLE001
            self.set_status(f"Hotkey disabled: {exc}")

    def active_api_key(self) -> str:
        if self.settings.translation_provider == "openai":
            return self.settings.openai_api_key
        return self.settings.gemini_api_key

    def active_model(self) -> str:
        if self.settings.translation_provider == "openai":
            return self.settings.openai_model
        return self.settings.gemini_model

    def active_provider_label(self) -> str:
        return f"{self.settings.translation_provider}:{self.active_model()}"

    def show_missing_api_key_alert(self) -> None:
        QMessageBox.warning(
            self,
            "API key is not set",
            (
                "API key is not set.\n\n"
                "Open Settings, add your API key, then click Save settings."
            ),
        )

    def check_for_updates(self) -> None:
        self.update_worker = FunctionWorker(fetch_update_info, __version__)
        self.update_worker.signals.finished.connect(self._update_check_finished)
        self.update_worker.signals.failed.connect(self._update_check_failed)
        QThreadPool.globalInstance().start(self.update_worker)

    def _update_check_finished(self, update_info: UpdateInfo | None) -> None:
        self.update_worker = None
        if update_info is None:
            return

        self.set_status(f"Update available: {update_info.latest_version}")
        message = QMessageBox(self)
        message.setWindowIcon(app_icon())
        message.setIcon(QMessageBox.Icon.Information)
        message.setWindowTitle("New version available")
        message.setText(f"MyaDinTran {update_info.latest_version} is available.")
        message.setInformativeText(
            f"You are using {update_info.current_version}.\n\n"
            "Update now will download the latest setup file and start the installer."
        )
        update_button = message.addButton("Update now", QMessageBox.ButtonRole.AcceptRole)
        message.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        message.exec()

        if message.clickedButton() == update_button:
            self.download_update(update_info)

    def _update_check_failed(self, _error: str) -> None:
        self.update_worker = None

    def download_update(self, update_info: UpdateInfo) -> None:
        if not update_info.installer_url:
            QDesktopServices.openUrl(QUrl(update_info.release_url))
            return

        self.set_status(f"Downloading {update_info.latest_version}...")
        self.update_download_worker = FunctionWorker(download_update_installer, update_info)
        self.update_download_worker.signals.finished.connect(self._update_download_finished)
        self.update_download_worker.signals.failed.connect(self._update_download_failed)
        QThreadPool.globalInstance().start(self.update_download_worker)

    def _update_download_finished(self, installer_path: Path) -> None:
        self.update_download_worker = None
        self.set_status("Update downloaded")

        message = QMessageBox(self)
        message.setWindowIcon(app_icon())
        message.setIcon(QMessageBox.Icon.Information)
        message.setWindowTitle("Update downloaded")
        message.setText("The new MyaDinTran installer is ready.")
        message.setInformativeText("Start the installer now? MyaDinTran will close before setup begins.")
        install_button = message.addButton("Install now", QMessageBox.ButtonRole.AcceptRole)
        message.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        message.exec()

        if message.clickedButton() == install_button:
            if QProcess.startDetached(str(installer_path), []):
                self.close()
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(installer_path)))

    def _update_download_failed(self, error: str) -> None:
        self.update_download_worker = None
        self.set_status("Update download failed")
        QMessageBox.warning(
            self,
            "Update download failed",
            f"{error}\n\nOpen GitHub Releases and download the setup file manually.",
        )

    def open_settings(self) -> None:
        dialog = SettingsDialog(self, self.settings)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        provider, gemini_key, gemini_model, openai_key, openai_model, interval_ms = dialog.values()
        try:
            save_env_settings(
                provider,
                gemini_key,
                gemini_model,
                openai_key,
                openai_model,
                interval_ms,
            )
            self.settings = load_settings()
            self.model_label.setText(self.active_provider_label())
            self.last_api_usage = None
            self.usage_badge.setText("token status unknown")
            self.usage_badge.setToolTip(usage_tooltip(None))
            self._set_footer_stat(self.token_stat, "--", "tokens")
            if not OCR_ONLY_TEST_MODE and not self.active_api_key():
                if self.pipeline is not None:
                    self.pipeline.set_paused(True)
                self.pipeline = None
                self.set_status("Ready - add API key before translating")
                return
            if self.pipeline is not None and not OCR_ONLY_TEST_MODE:
                self.pipeline.update_translation_settings(
                    self.settings.translation_provider,
                    self.active_api_key(),
                    self.active_model(),
                    self.settings.translation_min_interval_ms,
                )
            else:
                self._init_pipeline()
            self.set_status("Settings saved")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Settings error", str(exc))
            self.set_status("Settings save failed")

    def select_region(self) -> None:
        if self.pipeline is None:
            if not OCR_ONLY_TEST_MODE and not self.active_api_key():
                self.show_missing_api_key_alert()
                return
            self._init_pipeline()
            if self.pipeline is None:
                return
        self._paused_before_selection = self.pipeline.paused
        self.pipeline.set_paused(True)
        self.overlay.hide()
        self.hide()
        QTimer.singleShot(180, self._show_region_selector)

    def _show_region_selector(self) -> None:
        self.region_selector = RegionSelector()
        self.region_selector.selected.connect(self.region_selected)
        self.region_selector.cancelled.connect(self.selection_cancelled)
        self.region_selector.show()

    def region_selected(self, region) -> None:
        if self.pipeline is None:
            self.show()
            self.raise_()
            self.activateWindow()
            return
        if not region.is_valid():
            self.show()
            self.raise_()
            self.activateWindow()
            self.set_status("Selected area is too small.")
            self.pipeline.set_paused(self._paused_before_selection)
            return
        self.pipeline.set_region(region)
        self.region_label.setText(f"{region.width}x{region.height} at {region.left},{region.top}")
        self.overlay.set_text("Waiting for subtitle...")
        self.show_overlay_switch.setChecked(True)
        self.overlay.move_away_from_region(region)
        self.show_overlay_if_enabled()
        self.pipeline.set_paused(False)
        self.pause_button.setText("Pause")
        self.title_bar.live_badge.setText("LIVE")
        self.set_status("Live. Main window minimized.")
        self.showMinimized()

    def selection_cancelled(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        if self.pipeline is not None:
            self.pipeline.set_paused(self._paused_before_selection)
            self.pause_button.setText("Resume" if self.pipeline.paused else "Pause")
            self.title_bar.live_badge.setText("PAUSED" if self.pipeline.paused else "LIVE")
        self.set_status("Selection cancelled")

    def start(self) -> None:
        if self.pipeline is None:
            if not OCR_ONLY_TEST_MODE and not self.active_api_key():
                self.show_missing_api_key_alert()
                return
            self._init_pipeline()
            if self.pipeline is None:
                return
        if self.pipeline.region is None:
            self.select_region()
            return
        self.pipeline.set_paused(False)
        self.pause_button.setText("Pause")
        self.title_bar.live_badge.setText("LIVE")
        self.show_overlay_if_enabled()

    def toggle_pause(self) -> None:
        if self.pipeline is None:
            return
        self.pipeline.toggle_paused()
        paused = self.pipeline.paused
        self.pause_button.setText("Resume" if paused else "Pause")
        self.title_bar.live_badge.setText("PAUSED" if paused else "LIVE")

    def pause_translation(self) -> None:
        if self.pipeline is None:
            return
        self.pipeline.set_paused(True)
        self.pause_button.setText("Resume")
        self.title_bar.live_badge.setText("PAUSED")

    def stop(self) -> None:
        if self.pipeline is None:
            return
        self.pipeline.set_paused(True)
        self.pause_button.setText("Resume")
        self.title_bar.live_badge.setText("STOPPED")
        self.overlay.hide()
        self.set_status("Stopped")

    def toggle_overlay_visibility(self) -> None:
        self.show_overlay_switch.setChecked(not self.show_overlay_switch.isChecked())

    def set_source_text(self, text: str) -> None:
        self.source_text_label.setText(text)

    def set_status(self, status: str) -> None:
        self.status_badge.setText(compact_status(status))
        self.status_badge.setToolTip(status)

    def on_translation_event(
        self,
        source_text: str,
        translated_text: str,
        latency_ms: int,
        cache_hit: bool,
    ) -> None:
        self.translated_count += 1
        if cache_hit:
            self.cache_hits += 1
        elif latency_ms > 0:
            self.total_latency += latency_ms
            self.latency_samples += 1

        set_myanmar_text(self.translation_text_label, translated_text, 22, 16)
        set_myanmar_text(self.preview_text_label, translated_text, 30, 20)
        self.latency_badge.setText("cache" if cache_hit else f"{latency_ms}ms")
        self.cache_badge.setText("cache hit" if cache_hit else "cache miss + translated")
        self.history.appendleft((source_text, translated_text))
        self.refresh_history()
        self.refresh_stats()

    def on_api_usage(self, api_usage: ApiUsageSnapshot) -> None:
        self.last_api_usage = api_usage
        self.usage_badge.setText(usage_summary(api_usage))
        self.usage_badge.setToolTip(usage_tooltip(api_usage))
        self._set_footer_stat(
            self.token_stat,
            usage_footer_value(api_usage),
            usage_footer_label(api_usage),
        )

    def refresh_history(self) -> None:
        for index, (row, source, translated) in enumerate(self.history_rows):
            if index < len(self.history):
                source_text, translated_text = self.history[index]
                source.setText(elide(source_text, 36))
                translated.setText(elide(translated_text, 24))
                row.show()
            else:
                row.hide()

    def clear_history(self) -> None:
        self.history.clear()
        self.refresh_history()

    def refresh_stats(self) -> None:
        avg = "--"
        if self.latency_samples:
            avg = f"{int(self.total_latency / self.latency_samples)}ms"
        self._set_footer_stat(self.translated_stat, str(self.translated_count), "translated")
        self._set_footer_stat(self.latency_stat, avg, "avg latency")
        self._set_footer_stat(self.cache_stat, str(self.cache_hits), "cache hits")

    def update_font_size(self, value: int) -> None:
        self.font_value.setText(f"{value}px")
        self.overlay.set_font_size(value)
        preview_text = self.preview_text_label.text()
        set_myanmar_text(self.preview_text_label, preview_text, min(42, value + 4), 18)

    def update_opacity(self, value: int) -> None:
        self.opacity_value.setText(f"{value}%")
        self.overlay.set_background_opacity(value / 100)

    def set_overlay_enabled(self, enabled: bool) -> None:
        if not enabled:
            self.overlay.hide()
            return
        self.show_overlay_if_enabled()

    def show_overlay_if_enabled(self) -> None:
        if (
            self.show_overlay_switch.isChecked()
            and self.pipeline is not None
            and self.pipeline.region is not None
        ):
            self.overlay.ensure_visible_on_screen()
            self.overlay.show()
            self.overlay.raise_()
            self.overlay.activateWindow()

    def set_source_visible(self, visible: bool) -> None:
        self.source_text_label.setVisible(visible)

    def _section_title(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        return label

    def _muted_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Muted")
        label.setMinimumHeight(22)
        return label

    def _badge(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Badge")
        return label

    def _value_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("ValueText")
        label.setAlignment(Qt.AlignmentFlag.AlignRight)
        label.setMinimumHeight(22)
        return label

    def _button(self, text: str, variant: str = "default") -> QPushButton:
        button = QPushButton(text)
        button.setProperty("variant", variant)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _slider(self, minimum: int, maximum: int, value: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)
        slider.setCursor(Qt.CursorShape.PointingHandCursor)
        slider.setFixedHeight(22)
        return slider

    def _setting_row(self, label_text: str, value_label: QLabel) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        label = self._muted_label(label_text)
        row.addWidget(label)
        row.addStretch()
        row.addWidget(value_label)
        return row

    def _switch_row(self, label_text: str, switch: Switch) -> ToggleRow:
        return ToggleRow(label_text, switch)

    def _footer_stat(self, value: str, label: str) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(0)
        value_label = QLabel(value)
        value_label.setObjectName("ValueText")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption = QLabel(label.upper())
        caption.setObjectName("SectionTitle")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(value_label)
        layout.addWidget(caption)
        widget.value_label = value_label  # type: ignore[attr-defined]
        widget.caption = caption  # type: ignore[attr-defined]
        return widget

    def _set_footer_stat(self, widget: QWidget, value: str, label: str) -> None:
        widget.value_label.setText(value)  # type: ignore[attr-defined]
        widget.caption.setText(label.upper())  # type: ignore[attr-defined]

    def closeEvent(self, event) -> None:  # noqa: N802
        self.hotkeys.stop()
        self.overlay.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("MyaDinTran")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(True)
    app.setStyle("Fusion")

    window = MainWindow()
    screen = app.primaryScreen().availableGeometry()
    window.move(
        screen.center().x() - window.width() // 2,
        screen.center().y() - window.height() // 2,
    )
    window.show()
    window.raise_()
    window.activateWindow()
    sys.exit(app.exec())
