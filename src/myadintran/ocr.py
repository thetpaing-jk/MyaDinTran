from __future__ import annotations

import os
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps


class TesseractOcr:
    def __init__(self, tesseract_cmd: str) -> None:
        import pytesseract

        self.pytesseract = pytesseract
        if tesseract_cmd:
            self.pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        self.tessdata_dir = self._tessdata_dir(tesseract_cmd)
        if self.tessdata_dir is not None:
            os.environ["TESSDATA_PREFIX"] = str(self.tessdata_dir)

    def read_text(self, image: Image.Image) -> str:
        config = "--oem 3 --psm 6"
        best_text = ""
        best_score = -1

        for processed in self._preprocess_variants(image):
            text = self.pytesseract.image_to_string(
                processed,
                lang="eng",
                config=config,
            ).strip()
            score = self._text_quality_score(text)
            if score > best_score:
                best_text = text
                best_score = score
            if score >= 34:
                break

        return best_text.strip()

    def _tessdata_dir(self, tesseract_cmd: str) -> Path | None:
        if not tesseract_cmd:
            return None
        tessdata = Path(tesseract_cmd).parent / "tessdata"
        if (tessdata / "eng.traineddata").exists():
            return tessdata
        return None

    def _preprocess_variants(self, image: Image.Image) -> list[Image.Image]:
        rgb = image.convert("RGB")
        return [
            self._subtitle_mask(rgb),
            self._background_subtracted_threshold(rgb),
            self._contrast_threshold(rgb),
        ]

    def _subtitle_mask(self, image: Image.Image) -> Image.Image:
        scaled = self._resize_for_ocr(image, 3)

        try:
            import numpy as np
        except ImportError:
            return self._contrast_threshold(image)

        pixels = np.asarray(scaled).astype("int16")
        red = pixels[:, :, 0]
        green = pixels[:, :, 1]
        blue = pixels[:, :, 2]

        maximum = pixels.max(axis=2)
        minimum = pixels.min(axis=2)
        channel_span = maximum - minimum
        luma = (0.299 * red) + (0.587 * green) + (0.114 * blue)

        white_subtitle = ((luma > 158) & (channel_span < 92)) | (luma > 225)
        yellow_subtitle = (
            (red > 150)
            & (green > 120)
            & (blue < 150)
            & ((red - blue) > 35)
            & ((green - blue) > 20)
        )
        mask = white_subtitle | yellow_subtitle

        binary = np.where(mask, 0, 255).astype("uint8")
        cleaned = Image.fromarray(binary)
        cleaned = ImageOps.expand(cleaned, border=8, fill=255)
        return cleaned.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MinFilter(3))

    def _background_subtracted_threshold(self, image: Image.Image) -> Image.Image:
        gray = self._resize_for_ocr(image.convert("L"), 3)
        blurred_background = gray.filter(ImageFilter.GaussianBlur(radius=6))
        text_edges = ImageChops.difference(gray, blurred_background)
        text_edges = ImageOps.autocontrast(text_edges)
        binary = text_edges.point(lambda pixel: 0 if pixel > 34 else 255)
        return binary.filter(ImageFilter.MinFilter(3))

    def _contrast_threshold(self, image: Image.Image) -> Image.Image:
        gray = self._resize_for_ocr(image.convert("L"), 3)
        denoised = gray.filter(ImageFilter.MedianFilter(3))
        contrasted = ImageEnhance.Contrast(ImageOps.autocontrast(denoised)).enhance(2.4)
        sharpened = contrasted.filter(ImageFilter.SHARPEN)
        return sharpened.point(lambda pixel: 0 if pixel > 168 else 255)

    def _resize_for_ocr(self, image: Image.Image, scale: int) -> Image.Image:
        width = max(1, image.width * scale)
        height = max(1, image.height * scale)
        return image.resize((width, height), Image.Resampling.LANCZOS)

    def _text_quality_score(self, text: str) -> int:
        lines = [line for line in text.splitlines() if line.strip()]
        clean = re.sub(r"\s+", " ", text).strip()
        if not clean:
            return 0

        letters = len(re.findall(r"[A-Za-z]", clean))
        words = len(re.findall(r"[A-Za-z]{2,}", clean))
        noise = len(re.findall(r"[^A-Za-z0-9\s.,!?'\-\":;()]", clean))
        letter_ratio = letters / max(len(clean), 1)

        score = letters + (min(words, 18) * 8) - (noise * 14)
        if letter_ratio < 0.35:
            score -= 15
        if len(lines) > 3:
            score -= (len(lines) - 3) * 60
        if len(clean) > 180:
            score -= (len(clean) - 180) * 3
        return score
