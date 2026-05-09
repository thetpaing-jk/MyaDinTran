from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal


class HotkeyManager(QObject):
    pause_resume = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._registered = False

    def start(self) -> None:
        import keyboard

        if self._registered:
            return
        keyboard.add_hotkey("F8", self.pause_resume.emit)
        self._registered = True

    def stop(self) -> None:
        import keyboard

        if not self._registered:
            return
        keyboard.remove_hotkey("F8")
        self._registered = False
