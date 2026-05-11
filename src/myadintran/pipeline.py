from __future__ import annotations

import time
import re
from collections import OrderedDict
from difflib import SequenceMatcher

from PyQt6.QtCore import QObject, QThreadPool, QTimer, pyqtSignal

from myadintran.cache import TranslationCache
from myadintran.capture import CaptureRegion, ScreenCapture
from myadintran.ocr import TesseractOcr
from myadintran.text import normalize_ocr_text
from myadintran.translator import create_translator
from myadintran.workers import FunctionWorker, TranslationResult


APP_UI_WORDS = (
    "font size",
    "opacity",
    "overlay preview",
    "options",
    "cache ready",
    "translated",
    "avg latency",
    "select region",
    "gemini-",
    "myadintran",
    "waiting for subtitle",
    "waiting for translation",
    "rate limited",
)

MAX_PROGRESSIVE_WAIT_MS = 2200
RECENT_TRANSLATION_KEYS = 48


class SubtitlePipeline(QObject):
    translated = pyqtSignal(str)
    source_text = pyqtSignal(str)
    translation_event = pyqtSignal(str, str, int, bool)
    api_usage = pyqtSignal(object)
    status = pyqtSignal(str)

    def __init__(
        self,
        capture: ScreenCapture,
        ocr: TesseractOcr,
        translator,
        cache: TranslationCache,
        interval_ms: int,
        stable_text_frames: int,
        translation_min_interval_ms: int,
        ocr_only: bool = False,
    ) -> None:
        super().__init__()
        self.capture = capture
        self.ocr = ocr
        self.translator = translator
        self.cache = cache
        self.ocr_only = ocr_only
        self.region: CaptureRegion | None = None
        self.paused = True
        self.last_processed_text = ""
        self.live_candidate_text = ""
        self.live_candidate_first_seen_at = 0.0
        self.live_candidate_changed_at = 0.0
        self.live_finalize_timer_active = False
        self.pending_source_text = ""
        self.pending_source_key = ""
        self.queued_source_text = ""
        self.queued_source_key = ""
        self.queue_timer_active = False
        self.recent_translation_keys: OrderedDict[str, None] = OrderedDict()
        self.request_id = 0
        self.ocr_busy = False
        self.last_translation_request_at = 0.0
        self.translation_blocked_until = 0.0
        self.translation_min_interval_ms = translation_min_interval_ms
        self.thread_pool = QThreadPool.globalInstance()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(interval_ms)
        self.stable_text_frames = stable_text_frames
        self.subtitle_settle_ms = max(450, min(1200, interval_ms * max(1, stable_text_frames) + 340))
        self.progressive_max_wait_ms = max(MAX_PROGRESSIVE_WAIT_MS, self.subtitle_settle_ms + 900)

    def set_region(self, region: CaptureRegion) -> None:
        self.region = region
        self.status.emit(
            f"Scan area: {region.width}x{region.height} at {region.left},{region.top}"
        )

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self.status.emit("Paused" if paused else "Running")

    def toggle_paused(self) -> None:
        self.set_paused(not self.paused)

    def update_translation_settings(
        self,
        provider: str,
        api_key: str,
        model: str,
        interval_ms: int,
    ) -> None:
        self.translator = create_translator(provider, api_key, model)
        self.translation_min_interval_ms = max(0, interval_ms)
        self.translation_blocked_until = 0.0
        self.status.emit("Translation settings updated")

    def tick(self) -> None:
        if self.paused or self.region is None:
            return

        if self.ocr_busy:
            return

        self.ocr_busy = True
        worker = FunctionWorker(self._capture_and_ocr, self.region)
        worker.signals.finished.connect(self._ocr_finished)
        worker.signals.failed.connect(self._ocr_failed)
        self.thread_pool.start(worker)

    def _capture_and_ocr(self, region: CaptureRegion) -> str:
        image = self.capture.grab(region)
        if image is None:
            return ""
        return self.ocr.read_text(image)

    def _ocr_finished(self, raw_text: str) -> None:
        self.ocr_busy = False
        text = normalize_ocr_text(raw_text)
        if not text:
            if self.live_candidate_text:
                self._schedule_live_finalization(120)
            return
        if self._looks_like_own_ui(text):
            self.status.emit("Ignored app UI text")
            return

        if self.ocr_only:
            if text != self.last_processed_text:
                self.last_processed_text = text
                self.source_text.emit(text)
                self.translated.emit(text)
                self.translation_event.emit(text, text, 0, True)
                self.status.emit("OCR live test mode")
            return

        now = time.monotonic()
        if text != self.live_candidate_text:
            previous_text = self.live_candidate_text
            same_subtitle_flow = self._is_same_subtitle_flow(previous_text, text)
            if previous_text and not same_subtitle_flow:
                self._finalize_live_candidate(force=True)

            self.live_candidate_text = text
            self.live_candidate_changed_at = now
            if not same_subtitle_flow:
                self.live_candidate_first_seen_at = now
            elif not self.live_candidate_first_seen_at:
                self.live_candidate_first_seen_at = now
            self.source_text.emit(text)
            self.status.emit("Reading subtitle...")

        self._finalize_live_candidate()

    def _finalize_live_candidate(self, force: bool = False) -> None:
        text = self.live_candidate_text.strip()
        if self.paused or not text or text == self.last_processed_text:
            return
        if not self._is_translatable_text(text):
            return

        now = time.monotonic()
        changed_at = self.live_candidate_changed_at or now
        first_seen_at = self.live_candidate_first_seen_at or changed_at
        unchanged_ms = int((now - changed_at) * 1000)
        visible_ms = int((now - first_seen_at) * 1000)

        if (
            not force
            and unchanged_ms < self.subtitle_settle_ms
            and visible_ms < self.progressive_max_wait_ms
        ):
            wait_ms = min(
                self.subtitle_settle_ms - unchanged_ms,
                self.progressive_max_wait_ms - visible_ms,
            )
            self._schedule_live_finalization(wait_ms)
            return

        self._process_ready_text(text)

    def _schedule_live_finalization(self, wait_ms: int) -> None:
        if self.live_finalize_timer_active:
            return
        self.live_finalize_timer_active = True
        QTimer.singleShot(max(50, wait_ms + 25), self._run_live_finalization)

    def _run_live_finalization(self) -> None:
        self.live_finalize_timer_active = False
        self._finalize_live_candidate()

    def _process_ready_text(self, text: str) -> None:
        text_key = self._translation_identity_key(text)
        if not text_key or self._is_duplicate_translation(text_key):
            return
        self.source_text.emit(text)
        cached = self.cache.get(text)
        if cached:
            self._remember_processed_text(text)
            self.translated.emit(cached)
            self.translation_event.emit(text, cached, 0, True)
            self.status.emit("Cache hit")
            return

        if self.pending_source_text:
            if text_key == self.pending_source_key or text_key == self.queued_source_key:
                return
            self.queued_source_text = text
            self.queued_source_key = text_key
            return

        blocked_wait_ms = int((self.translation_blocked_until - time.monotonic()) * 1000)
        if blocked_wait_ms > 0:
            self._queue_translation(text, blocked_wait_ms)
            self.status.emit(f"API quota cooldown ({blocked_wait_ms // 1000}s)")
            return

        elapsed_ms = (time.monotonic() - self.last_translation_request_at) * 1000
        if elapsed_ms < self.translation_min_interval_ms:
            wait_ms = int(self.translation_min_interval_ms - elapsed_ms)
            self._queue_translation(text, wait_ms)
            return

        self._start_translation(text)

    def _queue_translation(self, source_text: str, wait_ms: int) -> None:
        source_key = self._translation_identity_key(source_text)
        if not source_key or self._is_duplicate_translation(source_key):
            return
        if source_key == self.pending_source_key or source_key == self.queued_source_key:
            return
        self.queued_source_text = source_text
        self.queued_source_key = source_key
        self.status.emit(f"Queued for free-tier wait ({wait_ms}ms)")
        if self.queue_timer_active:
            return

        self.queue_timer_active = True
        QTimer.singleShot(max(50, wait_ms + 25), self._start_queued_translation)

    def _start_queued_translation(self) -> None:
        self.queue_timer_active = False
        if self.paused or not self.queued_source_text or self.pending_source_text:
            return

        source_text = self.queued_source_text
        source_key = self.queued_source_key
        self.queued_source_text = ""
        self.queued_source_key = ""
        if not source_key or self._is_duplicate_translation(source_key):
            return

        cached = self.cache.get(source_text)
        if cached:
            self._remember_processed_text(source_text)
            self.translated.emit(cached)
            self.translation_event.emit(source_text, cached, 0, True)
            self.status.emit("Cache hit")
            return

        blocked_wait_ms = int((self.translation_blocked_until - time.monotonic()) * 1000)
        if blocked_wait_ms > 0:
            self._queue_translation(source_text, blocked_wait_ms)
            self.status.emit(f"API quota cooldown ({blocked_wait_ms // 1000}s)")
            return

        elapsed_ms = (time.monotonic() - self.last_translation_request_at) * 1000
        if elapsed_ms < self.translation_min_interval_ms:
            self._queue_translation(source_text, int(self.translation_min_interval_ms - elapsed_ms))
            return

        self._start_translation(source_text)

    def _start_translation(self, source_text: str) -> None:
        source_key = self._translation_identity_key(source_text)
        if not source_key or self._is_duplicate_translation(source_key):
            return
        self.pending_source_text = source_text
        self.pending_source_key = source_key
        self.request_id += 1
        request_id = self.request_id
        self.last_translation_request_at = time.monotonic()
        self.status.emit("Translating...")

        worker = FunctionWorker(self._translate, request_id, source_text)
        worker.signals.finished.connect(self._translation_finished)
        worker.signals.failed.connect(self._translation_failed)
        self.thread_pool.start(worker)

    def _ocr_failed(self, error: str) -> None:
        self.ocr_busy = False
        self.status.emit(f"OCR error: {error}")

    def _translate(self, request_id: int, source_text: str) -> TranslationResult:
        started_at = time.monotonic()
        translated = self.translator.translate_to_myanmar(source_text)
        latency_ms = int((time.monotonic() - started_at) * 1000)
        self.cache.set(source_text, translated)
        api_usage = getattr(self.translator, "last_usage", None)
        return TranslationResult(request_id, source_text, translated, latency_ms, api_usage)

    def _translation_finished(self, result: TranslationResult) -> None:
        if result.request_id != self.request_id:
            return
        self.pending_source_text = ""
        self.pending_source_key = ""
        self._remember_processed_text(result.source_text)
        self.translated.emit(result.translated_text)
        self.translation_event.emit(
            result.source_text,
            result.translated_text,
            result.latency_ms,
            False,
        )
        if result.api_usage is not None:
            self.api_usage.emit(result.api_usage)
        self.status.emit("Translated")
        if self.queued_source_text and not self.paused:
            QTimer.singleShot(0, self._start_queued_translation)

    def _translation_failed(self, error: str) -> None:
        self.pending_source_text = ""
        self.pending_source_key = ""
        if self._is_quota_error(error):
            retry_seconds = self._retry_seconds(error) or 60
            self.translation_blocked_until = time.monotonic() + retry_seconds
            self.status.emit(f"API quota exceeded. Retry in {retry_seconds}s")
            return
        self.status.emit(f"Translation error: {error}")

    def _looks_like_own_ui(self, text: str) -> bool:
        lowered = text.casefold()
        if any(
            phrase in lowered
            for phrase in ("waiting for subtitle", "waiting for translation", "rate limited")
        ):
            return True
        hits = sum(1 for word in APP_UI_WORDS if word in lowered)
        return hits >= 2

    def _is_translatable_text(self, text: str) -> bool:
        return len(re.findall(r"[A-Za-z]", text)) >= 2

    def _is_same_subtitle_flow(self, previous: str, current: str) -> bool:
        previous_key = self._subtitle_compare_key(previous)
        current_key = self._subtitle_compare_key(current)
        if not previous_key or not current_key:
            return False
        if previous_key == current_key:
            return True
        if current_key.startswith(previous_key) or previous_key.startswith(current_key):
            return True
        return SequenceMatcher(None, previous_key, current_key).ratio() >= 0.72

    def _subtitle_compare_key(self, text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()

    def _translation_identity_key(self, text: str) -> str:
        normalized = normalize_ocr_text(text).casefold()
        return re.sub(r"[^a-z0-9]+", " ", normalized).strip()

    def _is_duplicate_translation(self, text_key: str) -> bool:
        if text_key == self._translation_identity_key(self.last_processed_text):
            return True
        return text_key in self.recent_translation_keys

    def _remember_processed_text(self, text: str) -> None:
        self.last_processed_text = text
        text_key = self._translation_identity_key(text)
        if not text_key:
            return
        self.recent_translation_keys[text_key] = None
        self.recent_translation_keys.move_to_end(text_key)
        while len(self.recent_translation_keys) > RECENT_TRANSLATION_KEYS:
            self.recent_translation_keys.popitem(last=False)

    def _is_quota_error(self, error: str) -> bool:
        lowered = error.casefold()
        return "429" in lowered or "resource_exhausted" in lowered or "quota exceeded" in lowered

    def _retry_seconds(self, error: str) -> int | None:
        match = re.search(r"retryDelay['\"]?:\s*['\"]?(\d+)s", error)
        if match:
            return int(match.group(1))
        match = re.search(r"retry in ([\d.]+)s", error, re.IGNORECASE)
        if match:
            return max(1, int(float(match.group(1))))
        return None
