from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal


class HotkeyManager(QObject):
    start_requested = pyqtSignal()
    pause_resume_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    toggle_overlay_requested = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._registered = False
        self._hotkey_names = ["F8", "F9", "F10", "F11"]

    def start(self) -> None:
        import keyboard

        if self._registered:
            return
        keyboard.add_hotkey("F8", self.start_requested.emit)
        keyboard.add_hotkey("F9", self.pause_resume_requested.emit)
        keyboard.add_hotkey("F10", self.stop_requested.emit)
        keyboard.add_hotkey("F11", self.toggle_overlay_requested.emit)
        self._registered = True

    def stop(self) -> None:
        import keyboard

        if not self._registered:
            return
        for hotkey_name in self._hotkey_names:
            keyboard.remove_hotkey(hotkey_name)
        self._registered = False
