from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter


class TesseractOcr:
    def __init__(self, tesseract_cmd: str) -> None:
        import pytesseract

        self.pytesseract = pytesseract
        if tesseract_cmd:
            self.pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        self.tessdata_dir = self._tessdata_dir(tesseract_cmd)
        if self.tessdata_dir is not None:
            os.environ.setdefault("TESSDATA_PREFIX", str(self.tessdata_dir))

    def read_text(self, image: Image.Image) -> str:
        processed = self._preprocess(image)
        config = "--oem 3 --psm 6 -l eng"
        if self.tessdata_dir is not None:
            config += f' --tessdata-dir "{self.tessdata_dir}"'
        return self.pytesseract.image_to_string(processed, config=config).strip()

    def _tessdata_dir(self, tesseract_cmd: str) -> Path | None:
        if not tesseract_cmd:
            return None
        tessdata = Path(tesseract_cmd).parent / "tessdata"
        if (tessdata / "eng.traineddata").exists():
            return tessdata
        return None

    def _preprocess(self, image: Image.Image) -> Image.Image:
        gray = image.convert("L")
        scale = 2
        resized = gray.resize((gray.width * scale, gray.height * scale))
        sharpened = resized.filter(ImageFilter.SHARPEN)
        contrasted = ImageEnhance.Contrast(sharpened).enhance(1.8)
        return contrasted.point(lambda pixel: 255 if pixel > 150 else 0)
