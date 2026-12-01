"""Index persistant SQLite + FTS5 (recherche plein texte) + journal de renommage."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from ...domain.entities import DocumentStatus, PdfDocument, SearchHit, TopicLabel

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY,
  path TEXT UNIQUE NOT NULL,
  sha256 TEXT NOT NULL DEFAULT '',
  size INTEGER DEFAULT 0,
  mtime INTEGER DEFAULT 0,
  pages INTEGER DEFAULT 0,
  title_meta TEXT, author_meta TEXT, created_meta TEXT, modified_meta TEXT,
  encrypted INTEGER DEFAULT 0,
  ocr_done INTEGER DEFAULT 0,
  status TEXT DEFAULT 'ok',
  thumbnail BLOB
);
CREATE VIRTUAL TABLE IF NOT EXISTS content USING fts5(
  path UNINDEXED, page UNINDEXED, text,
  tokenize = 'unicode61 remove_diacritics 2'
);
CREATE TABLE IF NOT EXISTS topics (
  doc_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  label TEXT NOT NULL,
  score REAL NOT NULL,
  evidence TEXT NOT NULL DEFAULT '[]',
  PRIMARY KEY (doc_id)
);
CREATE TABLE IF NOT EXISTS rename_log (
  id INTEGER PRIMARY KEY,
  batch_id TEXT NOT NULL,
  ts TEXT NOT NULL,
  old_path TEXT NOT NULL,
  new_path TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rename_batch ON rename_log(batch_id);
"""


class SqliteIndex:
    """Implémentation SQLite du DocumentIndex (index local, jamais à côté des PDF)."""

    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        # migration : colonne thumbnail pour les index existants
        cols = {r[1] for r in self._conn.execute("PRAGMA table_info(documents)")}
        if "thumbnail" not in cols:
            self._conn.execute("ALTER TABLE documents ADD COLUMN thumbnail BLOB")
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- documents ---------------------------------------------------------
    def upsert_document(self, doc: PdfDocument) -> None:
        with self._conn:
            self._conn.execute(
                """INSERT INTO documents (path, sha256, size, mtime, pages, title_meta,
                     author_meta, created_meta, modified_meta, encrypted, ocr_done,
                     status, thumbnail)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(path) DO UPDATE SET
                     sha256=excluded.sha256, size=excluded.size, mtime=excluded.mtime,
                     pages=excluded.pages, title_meta=excluded.title_meta,
                     author_meta=excluded.author_meta, created_meta=excluded.created_meta,
                     modified_meta=excluded.modified_meta, encrypted=excluded.encrypted,
                     ocr_done=excluded.ocr_done, status=excluded.status,
                     thumbnail=excluded.thumbnail""",
                (
                    str(doc.path),
                    doc.sha256,
                    doc.size,
                    int(doc.path.stat().st_mtime) if doc.path.exists() else 0,
                    doc.pages,
                    doc.title_meta,
                    doc.author_meta,
                    doc.created_meta,
                    doc.modified_meta,
                    int(doc.encrypted),
                    int(doc.ocr_done),
                    doc.status.value,
                    doc.thumbnail,
                ),
            )
            self._conn.execute("DELETE FROM content WHERE path=?", (str(doc.path),))
            for page, text in sorted(doc.text_by_page.items()):
                if text.strip():
                    self._conn.execute(
                        "INSERT INTO content (path, page, text) VALUES (?,?,?)",
                        (str(doc.path), page, text),
                    )
            if not doc.text_by_page and doc.full_text.strip():
                self._conn.execute(
                    "INSERT INTO content (path, page, text) VALUES (?,?,?)",
                    (str(doc.path), 1, doc.full_text),
                )

    def iter_documents(self) -> Iterator[PdfDocument]:
        rows = self._conn.execute("SELECT * FROM documents ORDER BY path")
        for row in rows:
            path = Path(row["path"])
            texts = {
                r["page"]: r["text"]
                for r in self._conn.execute(
                    "SELECT page, text FROM content WHERE path=?", (row["path"],)
                )
            }
            yield PdfDocument(
                path=path,
                sha256=row["sha256"],
                size=row["size"],
                pages=row["pages"],
                status=DocumentStatus(row["status"]),
                encrypted=bool(row["encrypted"]),
                ocr_done=bool(row["ocr_done"]),
                title_meta=row["title_meta"],
                author_meta=row["author_meta"],
                created_meta=row["created_meta"],
                modified_meta=row["modified_meta"],
                text_by_page=texts,
                thumbnail=row["thumbnail"],
            )

    def file_hash(self, path: Path) -> str | None:
        row = self._conn.execute(
            "SELECT sha256 FROM documents WHERE path=?", (str(path),)
        ).fetchone()
        return row["sha256"] if row else None

    def has_text(self, path: Path) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM content WHERE path=? LIMIT 1", (str(path),)
        ).fetchone()
        return row is not None

    def get_thumbnail(self, path: Path) -> bytes | None:
        row = self._conn.execute(
            "SELECT thumbnail FROM documents WHERE path=?", (str(path),)
        ).fetchone()
        return row["thumbnail"] if row else None

    def list_topics(self) -> list[str]:
        rows = self._conn.execute("SELECT DISTINCT label FROM topics ORDER BY label")
        return [r["label"] for r in rows]

    # -- recherche ---------------------------------------------------------
    def search(self, query: str, limit: int = 200) -> list[SearchHit]:
        sql = (
            "SELECT path, page, snippet(content, 2, '>>>', '<<<', '…', 16) AS snip, rank "
            "FROM content WHERE content MATCH ? ORDER BY rank LIMIT ?"
        )
        hits: list[SearchHit] = []
        for row in self._conn.execute(sql, (query, limit)):
            hits.append(
                SearchHit(
                    path=Path(row["path"]), page=row["page"], snippet=row["snip"], rank=row["rank"]
                )
            )
        return hits

    # -- sujets ------------------------------------------------------------
    def set_topic(self, path: Path, topic: TopicLabel) -> None:
        with self._conn:
            row = self._conn.execute(
                "SELECT id FROM documents WHERE path=?", (str(path),)
            ).fetchone()
            if not row:
                return
            self._conn.execute(
                "INSERT INTO topics (doc_id, label, score, evidence) VALUES (?,?,?,?) "
                "ON CONFLICT(doc_id) DO UPDATE SET label=excluded.label, score=excluded.score, "
                "evidence=excluded.evidence",
                (
                    row["id"],
                    topic.label,
                    topic.score,
                    json.dumps(list(topic.evidence), ensure_ascii=False),
                ),
            )

    def get_topic(self, path: Path) -> TopicLabel | None:
        row = self._conn.execute(
            "SELECT t.label, t.score, t.evidence FROM topics t JOIN documents d ON d.id=t.doc_id "
            "WHERE d.path=?",
            (str(path),),
        ).fetchone()
        if not row:
            return None
        return TopicLabel(
            label=row["label"], score=row["score"], evidence=tuple(json.loads(row["evidence"]))
        )

    # -- journal de renommage ----------------------------------------------
    def record_rename(self, batch_id: str, old_path: Path, new_path: Path) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO rename_log (batch_id, ts, old_path, new_path) VALUES (?,?,?,?)",
                (
                    batch_id,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    str(old_path),
                    str(new_path),
                ),
            )

    def batch_renames(self, batch_id: str) -> list[tuple[Path, Path]]:
        rows = self._conn.execute(
            "SELECT old_path, new_path FROM rename_log WHERE batch_id=? ORDER BY id DESC",
            (batch_id,),
        )
        return [(Path(r["old_path"]), Path(r["new_path"])) for r in rows]
