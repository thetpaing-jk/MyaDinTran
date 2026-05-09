from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfileobj
from tempfile import gettempdir
from urllib.request import Request, urlopen


LATEST_RELEASE_API = "https://api.github.com/repos/thetpaing-jk/MyaDinTran/releases/latest"
LATEST_RELEASE_PAGE = "https://github.com/thetpaing-jk/MyaDinTran/releases/latest"


@dataclass(frozen=True)
class UpdateInfo:
    current_version: str
    latest_version: str
    release_url: str
    installer_url: str
    installer_name: str


def fetch_update_info(current_version: str, timeout_seconds: int = 6) -> UpdateInfo | None:
    request = Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"MyaDinTran/{current_version}",
        },
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        payload = json.loads(response.read().decode("utf-8"))

    latest_version = str(payload.get("tag_name") or payload.get("name") or "").strip()
    release_url = str(payload.get("html_url") or LATEST_RELEASE_PAGE).strip()
    installer_url, installer_name = find_installer_asset(payload)

    if latest_version and is_newer_version(latest_version, current_version):
        return UpdateInfo(
            current_version=current_version,
            latest_version=latest_version,
            release_url=release_url,
            installer_url=installer_url,
            installer_name=installer_name,
        )
    return None


def find_installer_asset(payload: dict) -> tuple[str, str]:
    assets = payload.get("assets") or []
    if not isinstance(assets, list):
        return "", ""

    release_assets = [asset for asset in assets if isinstance(asset, dict)]
    for asset in release_assets:
        name = str(asset.get("name") or "").strip()
        lowered = name.casefold()
        if lowered.startswith("myadintran-setup-") and lowered.endswith(".exe"):
            return str(asset.get("browser_download_url") or "").strip(), name

    for asset in release_assets:
        name = str(asset.get("name") or "").strip()
        if name.casefold().endswith(".exe"):
            return str(asset.get("browser_download_url") or "").strip(), name

    return "", ""


def download_update_installer(update_info: UpdateInfo, timeout_seconds: int = 300) -> Path:
    if not update_info.installer_url:
        raise ValueError("No Windows installer was found in the latest GitHub release assets.")

    target_dir = Path(gettempdir()) / "MyaDinTran-updates"
    target_dir.mkdir(parents=True, exist_ok=True)

    file_name = safe_installer_name(update_info.installer_name)
    target_path = target_dir / file_name
    temp_path = target_path.with_suffix(target_path.suffix + ".download")

    request = Request(
        update_info.installer_url,
        headers={"User-Agent": f"MyaDinTran/{update_info.current_version}"},
    )
    with urlopen(request, timeout=timeout_seconds) as response:
        with temp_path.open("wb") as output:
            copyfileobj(response, output)

    temp_path.replace(target_path)
    return target_path


def safe_installer_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name.strip())
    if cleaned.casefold().endswith(".exe"):
        return cleaned
    return "MyaDinTran-Setup.exe"


def is_newer_version(latest_version: str, current_version: str) -> bool:
    return version_tuple(latest_version) > version_tuple(current_version)


def version_tuple(version: str) -> tuple[int, int, int]:
    cleaned = version.strip().lower().removeprefix("v")
    parts = [int(part) for part in re.findall(r"\d+", cleaned)[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])
