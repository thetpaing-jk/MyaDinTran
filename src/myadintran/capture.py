from __future__ import annotations

from dataclasses import dataclass

from PIL import Image


@dataclass(frozen=True)
class CaptureRegion:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.left, self.top, self.right, self.bottom)

    def is_valid(self) -> bool:
        return self.width >= 20 and self.height >= 10


class ScreenCapture:
    def __init__(self) -> None:
        import dxcam

        self.camera = dxcam.create(output_color="RGB")

    def grab(self, region: CaptureRegion) -> Image.Image | None:
        if not region.is_valid():
            return None
        frame = self.camera.grab(region=region.as_tuple())
        if frame is None:
            return None
        return Image.fromarray(frame)
