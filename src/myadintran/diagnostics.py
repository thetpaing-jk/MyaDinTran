from __future__ import annotations

import shutil
from pathlib import Path

from myadintran.settings import load_settings


def _check_import(module_name: str) -> tuple[bool, str]:
    try:
        __import__(module_name)
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
    return True, "ok"


def main() -> None:
    settings = load_settings()
    checks = {
        "PyQt6": _check_import("PyQt6"),
        "dxcam": _check_import("dxcam"),
        "pytesseract": _check_import("pytesseract"),
        "google-genai": _check_import("google.genai"),
        "openai": _check_import("openai"),
        "keyboard": _check_import("keyboard"),
    }

    print("MyaDinTran diagnostics")
    for name, (ok, message) in checks.items():
        marker = "OK" if ok else "FAIL"
        print(f"{marker:4} {name}: {message}")

    configured_tesseract = settings.tesseract_cmd
    discovered_tesseract = shutil.which("tesseract")
    configured_exists = Path(configured_tesseract).exists()
    tesseract_ok = bool(discovered_tesseract or configured_exists)
    print(f"{'OK' if tesseract_ok else 'FAIL':4} Tesseract config: {configured_tesseract}")
    print(f"{'OK' if discovered_tesseract else 'WARN':4} Tesseract PATH: {discovered_tesseract or 'not found'}")

    print(f"{'OK' if settings.gemini_api_key else 'FAIL':4} GEMINI_API_KEY configured")
    print(f"OK   Gemini model: {settings.gemini_model}")
    print(f"{'OK' if settings.openai_api_key else 'WARN':4} OPENAI_API_KEY configured")
    print(f"OK   OpenAI model: {settings.openai_model}")
    print(f"OK   Translation provider: {settings.translation_provider}")
    print(f"OK   Translation min interval: {settings.translation_min_interval_ms}ms")
    print(f"OK   Cache path: {settings.cache_path}")


if __name__ == "__main__":
    main()
