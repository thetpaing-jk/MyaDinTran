from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class AppSettings:
    translation_provider: str
    gemini_api_key: str
    gemini_model: str
    openai_api_key: str
    openai_model: str
    tesseract_cmd: str
    cache_path: Path
    capture_interval_ms: int = 180
    stable_text_frames: int = 2
    translation_min_interval_ms: int = 4200
    overlay_font_size: int = 26
    overlay_opacity: float = 0.72


def env_path() -> Path:
    if getattr(sys, "frozen", False):
        return _app_dir() / ".env"
    return Path.cwd() / ".env"


def portable_env_path() -> Path | None:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / ".env"
    return None


def _bundled_tesseract_candidates() -> list[Path]:
    candidates: list[Path] = []

    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
        bundle_root = Path(getattr(sys, "_MEIPASS", exe_dir / "_internal"))
        candidates.extend(
            [
                bundle_root / "tesseract" / "tesseract.exe",
                exe_dir / "_internal" / "tesseract" / "tesseract.exe",
                exe_dir / "tesseract" / "tesseract.exe",
            ]
        )
    else:
        candidates.append(Path.cwd() / "build-vendor" / "tesseract" / "tesseract.exe")

    return candidates


def default_tesseract_cmd() -> str:
    for candidate in _bundled_tesseract_candidates():
        if candidate.exists():
            return str(candidate)

    return r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _app_dir() -> Path:
    preferred = Path(os.getenv("LOCALAPPDATA", Path.home())) / "MyaDinTran"
    fallback = Path.cwd() / ".myadintran"

    for directory in (preferred, fallback):
        try:
            directory.mkdir(parents=True, exist_ok=True)
            return directory
        except PermissionError:
            continue

    raise PermissionError("Cannot create a writable MyaDinTran app data directory.")


def load_settings() -> AppSettings:
    legacy_env = portable_env_path()
    if legacy_env is not None and legacy_env.exists() and not env_path().exists():
        load_dotenv(legacy_env, override=False)
    load_dotenv(env_path(), override=True)
    app_dir = _app_dir()
    env_tesseract_cmd = os.getenv("TESSERACT_CMD", "").strip()
    return AppSettings(
        translation_provider=os.getenv("TRANSLATION_PROVIDER", "gemini").strip().lower() or "gemini",
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini").strip(),
        tesseract_cmd=env_tesseract_cmd or default_tesseract_cmd(),
        cache_path=app_dir / "translation_cache.sqlite3",
        translation_min_interval_ms=int(os.getenv("TRANSLATION_MIN_INTERVAL_MS", "4200")),
    )


def save_env_settings(
    provider: str,
    gemini_api_key: str,
    gemini_model: str,
    openai_api_key: str,
    openai_model: str,
    interval_ms: int,
) -> None:
    path = env_path()
    values = {
        "TRANSLATION_PROVIDER": provider.strip().lower() or "gemini",
        "GEMINI_API_KEY": gemini_api_key.strip(),
        "GEMINI_MODEL": gemini_model.strip() or "gemini-2.5-flash-lite",
        "OPENAI_API_KEY": openai_api_key.strip(),
        "OPENAI_MODEL": openai_model.strip() or "gpt-5.4-mini",
        "TRANSLATION_MIN_INTERVAL_MS": str(max(0, interval_ms)),
    }

    existing_lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen: set[str] = set()
    updated_lines: list[str] = []

    for line in existing_lines:
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            updated_lines.append(line)
            continue

        key = line.split("=", 1)[0].strip()
        if key in values:
            updated_lines.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            updated_lines.append(line)

    for key, value in values.items():
        if key not in seen:
            updated_lines.append(f"{key}={value}")

    path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
    for key, value in values.items():
        os.environ[key] = value
