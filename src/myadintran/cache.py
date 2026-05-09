from __future__ import annotations

import sqlite3
import time
from collections import OrderedDict
from pathlib import Path

from myadintran.text import cache_key


class TranslationCache:
    def __init__(self, db_path: Path, memory_limit: int = 512) -> None:
        self.db_path = db_path
        self.memory_limit = memory_limit
        self.memory: OrderedDict[str, str] = OrderedDict()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=MEMORY")
        conn.execute("PRAGMA synchronous=OFF")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS translations (
                    cache_key TEXT PRIMARY KEY,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_translations_updated_at ON translations(updated_at)"
            )

    def get(self, source_text: str, source_lang: str = "en", target_lang: str = "my") -> str | None:
        key = cache_key(source_text, source_lang, target_lang)
        if not key.endswith(":"):
            cached = self.memory.get(key)
            if cached is not None:
                self.memory.move_to_end(key)
                return cached

        with self._connect() as conn:
            row = conn.execute(
                "SELECT translated_text FROM translations WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None

        translated = str(row[0])
        self._remember(key, translated)
        return translated

    def set(
        self,
        source_text: str,
        translated_text: str,
        source_lang: str = "en",
        target_lang: str = "my",
    ) -> None:
        key = cache_key(source_text, source_lang, target_lang)
        now = int(time.time())
        self._remember(key, translated_text)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO translations (
                    cache_key,
                    source_text,
                    translated_text,
                    source_lang,
                    target_lang,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    translated_text = excluded.translated_text,
                    updated_at = excluded.updated_at
                """,
                (key, source_text, translated_text, source_lang, target_lang, now, now),
            )

    def _remember(self, key: str, value: str) -> None:
        self.memory[key] = value
        self.memory.move_to_end(key)
        while len(self.memory) > self.memory_limit:
            self.memory.popitem(last=False)
