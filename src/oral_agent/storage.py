from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4

from oral_agent.state import TraceEvent, TurnRecord


class IntegrityConflict(RuntimeError):
    pass


class Storage:
    def __init__(self, db_path: str):
        self.path = Path(db_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL;")
            connection.execute("PRAGMA foreign_keys=ON;")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS user_memory (
                    user_id INTEGER PRIMARY KEY,
                    memory_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS subjects (
                    subject_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    label TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'temporary',
                    confidence TEXT NOT NULL DEFAULT 'low',
                    is_temporary INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS subject_memory (
                    subject_id TEXT PRIMARY KEY,
                    memory_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(subject_id) REFERENCES subjects(subject_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    subject_id TEXT,
                    title TEXT NOT NULL,
                    slots_json TEXT NOT NULL,
                    last_state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS turns (
                    turn_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    assistant_message TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    turn_id TEXT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    next_action TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS images (
                    image_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    turn_id TEXT,
                    file_name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    analysis_json TEXT NOT NULL DEFAULT '{}',
                    uploaded_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );
                """
            )
            self._ensure_column(connection, "conversations", "subject_id", "TEXT")
            self._migrate_subjects(connection)

    def _ensure_column(self, connection: sqlite3.Connection, table_name: str, column_name: str, column_type: str) -> None:
        columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()}
        if column_name not in columns:
            connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")

    def _migrate_subjects(self, connection: sqlite3.Connection) -> None:
        conversation_rows = connection.execute(
            "SELECT id, user_id, created_at, updated_at FROM conversations WHERE subject_id IS NULL OR subject_id = ''"
        ).fetchall()
        for row in conversation_rows:
            subject_id = str(uuid4())
            created_at = row["created_at"] or row["updated_at"]
            connection.execute(
                """
                INSERT OR IGNORE INTO subjects (subject_id, user_id, label, kind, confidence, is_temporary, created_at, updated_at)
                VALUES (?, ?, ?, 'temporary', 'low', 1, ?, ?)
                """,
                (subject_id, row["user_id"], "临时咨询对象", created_at, row["updated_at"] or created_at),
            )
            connection.execute("UPDATE conversations SET subject_id = ? WHERE id = ?", (subject_id, row["id"]))

        legacy_rows = connection.execute("SELECT user_id, memory_json, updated_at FROM user_memory").fetchall()
        for row in legacy_rows:
            existing = connection.execute(
                "SELECT subject_id FROM subjects WHERE user_id = ? AND label = ? LIMIT 1",
                (row["user_id"], "既有长期记录"),
            ).fetchone()
            subject_id = existing["subject_id"] if existing else str(uuid4())
            if existing is None:
                connection.execute(
                    """
                    INSERT INTO subjects (subject_id, user_id, label, kind, confidence, is_temporary, created_at, updated_at)
                    VALUES (?, ?, ?, 'imported', 'low', 0, ?, ?)
                    """,
                    (subject_id, row["user_id"], "既有长期记录", row["updated_at"], row["updated_at"]),
                )
            connection.execute(
                """
                INSERT INTO subject_memory (subject_id, memory_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(subject_id) DO NOTHING
                """,
                (subject_id, row["memory_json"], row["updated_at"]),
            )

    def create_user(self, username: str, password_hash: str, created_at: str) -> int:
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                    (username, password_hash, created_at),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise IntegrityConflict("username_taken") from exc

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, username, password_hash, created_at FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        return dict(row) if row else None

    def create_auth_session(self, user_id: int, token: str, created_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO auth_sessions (token, user_id, created_at) VALUES (?, ?, ?)",
                (token, user_id, created_at),
            )

    def get_user_by_token(self, token: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.username, users.created_at
                FROM auth_sessions
                JOIN users ON users.id = auth_sessions.user_id
                WHERE auth_sessions.token = ?
                """,
                (token,),
            ).fetchone()
        return dict(row) if row else None

    def create_subject(
        self,
        user_id: int,
        label: str,
        kind: str,
        confidence: str,
        is_temporary: bool,
        created_at: str,
    ) -> str:
        subject_id = str(uuid4())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO subjects (subject_id, user_id, label, kind, confidence, is_temporary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (subject_id, user_id, label, kind, confidence, 1 if is_temporary else 0, created_at, created_at),
            )
        return subject_id

    def create_conversation(self, conversation_id: str, user_id: int, subject_id: str, title: str, created_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO conversations (id, user_id, subject_id, title, slots_json, last_state_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (conversation_id, user_id, subject_id, title, "{}", "{}", created_at, created_at),
            )

    def user_owns_conversation(self, user_id: int, conversation_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
        return row is not None

    def delete_conversation(self, user_id: int, conversation_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            )
            return cursor.rowcount > 0

    def list_conversations(self, user_id: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT conversations.id, conversations.title, conversations.updated_at,
                       subjects.label AS subject_label,
                       COALESCE((
                           SELECT content FROM messages
                           WHERE messages.conversation_id = conversations.id
                           ORDER BY id DESC LIMIT 1
                       ), '') AS last_preview
                FROM conversations
                LEFT JOIN subjects ON subjects.subject_id = conversations.subject_id
                WHERE conversations.user_id = ?
                ORDER BY conversations.updated_at DESC, conversations.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation_state(self, user_id: int, conversation_id: str) -> dict[str, Any]:
        with self._connect() as connection:
            conversation = connection.execute(
                """
                SELECT conversations.*, subjects.label AS subject_label, subjects.kind AS subject_kind,
                       subjects.confidence AS subject_confidence, subjects.is_temporary AS subject_is_temporary
                FROM conversations
                LEFT JOIN subjects ON subjects.subject_id = conversations.subject_id
                WHERE conversations.id = ? AND conversations.user_id = ?
                """,
                (conversation_id, user_id),
            ).fetchone()
            if conversation is None:
                raise KeyError(conversation_id)
            turns = connection.execute(
                "SELECT * FROM turns WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
            events = connection.execute(
                "SELECT * FROM events WHERE conversation_id = ? ORDER BY id ASC",
                (conversation_id,),
            ).fetchall()
            messages = connection.execute(
                "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id ASC",
                (conversation_id,),
            ).fetchall()
            images = connection.execute(
                """
                SELECT image_id, turn_id, file_name, mime_type, file_path, analysis_json, uploaded_at
                FROM images
                WHERE conversation_id = ?
                ORDER BY uploaded_at ASC
                """,
                (conversation_id,),
            ).fetchall()
            subjects = connection.execute(
                """
                SELECT subjects.subject_id, subjects.label, subjects.kind, subjects.confidence, subjects.is_temporary,
                       COALESCE(subject_memory.memory_json, '{}') AS memory_json
                FROM subjects
                LEFT JOIN subject_memory ON subject_memory.subject_id = subjects.subject_id
                WHERE subjects.user_id = ?
                ORDER BY subjects.updated_at DESC, subjects.created_at DESC
                """,
                (user_id,),
            ).fetchall()

        event_map: dict[str, list[TraceEvent]] = {}
        for row in events:
            event_map.setdefault(row["turn_id"], []).append(
                {
                    "agent": row["agent"],
                    "phase": row["phase"],
                    "title": row["title"],
                    "message": row["message"],
                    "payload": json.loads(row["payload_json"]),
                    "turn_id": row["turn_id"],
                    "next_action": row["next_action"],
                    "timestamp": row["timestamp"],
                }
            )

        image_map: dict[str, list[dict[str, Any]]] = {}
        pending_images: list[dict[str, Any]] = []
        visual_observations: list[dict[str, Any]] = []
        for row in images:
            serialized = {
                "image_id": row["image_id"],
                "file_name": row["file_name"],
                "mime_type": row["mime_type"],
                "file_path": row["file_path"],
                "uploaded_at": row["uploaded_at"],
            }
            if row["turn_id"]:
                image_map.setdefault(row["turn_id"], []).append(serialized)
            else:
                pending_images.append(serialized)
            analysis = json.loads(row["analysis_json"] or "{}")
            if analysis:
                visual_observations.append(analysis)

        serialized_turns: list[TurnRecord] = []
        for row in turns:
            serialized_turns.append(
                {
                    "turn_id": row["turn_id"],
                    "user_message": row["user_message"],
                    "assistant_message": row["assistant_message"],
                    "status": row["status"],
                    "events": event_map.get(row["turn_id"], []),
                    "images": image_map.get(row["turn_id"], []),
                }
            )

        return {
            "conversation_id": conversation_id,
            "title": conversation["title"],
            "messages": [dict(row) for row in messages],
            "slots": json.loads(conversation["slots_json"]),
            "last_state": json.loads(conversation["last_state_json"]),
            "processing": False,
            "turns": serialized_turns,
            "pending_images": pending_images,
            "visual_observations": visual_observations,
            "subject_id": conversation["subject_id"],
            "subject_label": conversation["subject_label"] or "临时咨询对象",
            "subject_confidence": conversation["subject_confidence"] or "low",
            "subjects": [
                {
                    "subject_id": row["subject_id"],
                    "label": row["label"],
                    "kind": row["kind"],
                    "confidence": row["confidence"],
                    "is_temporary": bool(row["is_temporary"]),
                    "summary": (json.loads(row["memory_json"] or "{}") or {}).get("summary", ""),
                }
                for row in subjects
            ],
            "long_term_memory": self.get_subject_memory(conversation["subject_id"]),
        }

    def get_subject(self, user_id: int, subject_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT subject_id, label, kind, confidence, is_temporary, created_at, updated_at
                FROM subjects
                WHERE user_id = ? AND subject_id = ?
                """,
                (user_id, subject_id),
            ).fetchone()
        return dict(row) if row else None

    def list_subjects(self, user_id: int) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT subjects.subject_id, subjects.label, subjects.kind, subjects.confidence, subjects.is_temporary,
                       COALESCE(subject_memory.memory_json, '{}') AS memory_json
                FROM subjects
                LEFT JOIN subject_memory ON subject_memory.subject_id = subjects.subject_id
                WHERE subjects.user_id = ?
                ORDER BY subjects.updated_at DESC, subjects.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [
            {
                "subject_id": row["subject_id"],
                "label": row["label"],
                "kind": row["kind"],
                "confidence": row["confidence"],
                "is_temporary": bool(row["is_temporary"]),
                "summary": (json.loads(row["memory_json"] or "{}") or {}).get("summary", ""),
            }
            for row in rows
        ]

    def update_subject(self, user_id: int, subject_id: str, *, label: str, kind: str, confidence: str, is_temporary: bool) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE subjects
                SET label = ?, kind = ?, confidence = ?, is_temporary = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND subject_id = ?
                """,
                (label, kind, confidence, 1 if is_temporary else 0, user_id, subject_id),
            )

    def assign_conversation_subject(self, user_id: int, conversation_id: str, subject_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE conversations SET subject_id = ? WHERE id = ? AND user_id = ?",
                (subject_id, conversation_id, user_id),
            )

    def get_subject_memory(self, subject_id: str | None) -> dict[str, Any]:
        if not subject_id:
            return {}
        with self._connect() as connection:
            row = connection.execute(
                "SELECT memory_json FROM subject_memory WHERE subject_id = ?",
                (subject_id,),
            ).fetchone()
        if row is None:
            return {}
        return json.loads(row["memory_json"] or "{}")

    def upsert_subject_memory(self, subject_id: str, memory: dict[str, Any], updated_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO subject_memory (subject_id, memory_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(subject_id) DO UPDATE SET
                    memory_json = excluded.memory_json,
                    updated_at = excluded.updated_at
                """,
                (subject_id, json.dumps(memory, ensure_ascii=False), updated_at),
            )

    def create_turn(self, conversation_id: str, turn_id: str, user_message: str, created_at: str) -> None:
        title = user_message[:24].strip() or "新对话"
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO turns (turn_id, conversation_id, user_message, assistant_message, status, created_at, updated_at) VALUES (?, ?, ?, '', 'streaming', ?, ?)",
                (turn_id, conversation_id, user_message, created_at, created_at),
            )
            connection.execute(
                "INSERT INTO messages (conversation_id, turn_id, role, content, created_at) VALUES (?, ?, 'user', ?, ?)",
                (conversation_id, turn_id, user_message, created_at),
            )
            connection.execute(
                "UPDATE conversations SET updated_at = ?, title = CASE WHEN title = '新对话' THEN ? ELSE title END WHERE id = ?",
                (created_at, title, conversation_id),
            )

    def create_image(
        self,
        image_id: str,
        conversation_id: str,
        file_name: str,
        mime_type: str,
        file_path: str,
        uploaded_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO images (image_id, conversation_id, turn_id, file_name, mime_type, file_path, analysis_json, uploaded_at)
                VALUES (?, ?, NULL, ?, ?, ?, '{}', ?)
                """,
                (image_id, conversation_id, file_name, mime_type, file_path, uploaded_at),
            )
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (uploaded_at, conversation_id),
            )

    def assign_images_to_turn(self, conversation_id: str, turn_id: str, image_ids: list[str]) -> None:
        if not image_ids:
            return
        with self._connect() as connection:
            placeholders = ",".join("?" for _ in image_ids)
            connection.execute(
                f"UPDATE images SET turn_id = ? WHERE conversation_id = ? AND image_id IN ({placeholders})",
                [turn_id, conversation_id, *image_ids],
            )

    def update_image_analysis(self, image_id: str, analysis: dict[str, Any]) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE images SET analysis_json = ? WHERE image_id = ?",
                (json.dumps(analysis, ensure_ascii=False), image_id),
            )

    def get_images(self, conversation_id: str, image_ids: list[str]) -> list[dict[str, Any]]:
        if not image_ids:
            return []
        placeholders = ",".join("?" for _ in image_ids)
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT image_id, conversation_id, turn_id, file_name, mime_type, file_path, analysis_json, uploaded_at
                FROM images
                WHERE conversation_id = ? AND image_id IN ({placeholders})
                ORDER BY uploaded_at ASC
                """,
                [conversation_id, *image_ids],
            ).fetchall()
        return [dict(row) for row in rows]

    def get_image(self, user_id: int, image_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT images.image_id, images.conversation_id, images.turn_id, images.file_name, images.mime_type,
                       images.file_path, images.analysis_json, images.uploaded_at
                FROM images
                JOIN conversations ON conversations.id = images.conversation_id
                WHERE images.image_id = ? AND conversations.user_id = ?
                """,
                (image_id, user_id),
            ).fetchone()
        return dict(row) if row else None

    def delete_image(self, user_id: int, image_id: str) -> dict[str, Any] | None:
        record = self.get_image(user_id, image_id)
        if record is None:
            return None
        with self._connect() as connection:
            connection.execute("DELETE FROM images WHERE image_id = ?", (image_id,))
        return record

    def list_image_paths_for_conversation(self, conversation_id: str) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT file_path FROM images WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchall()
        return [str(row["file_path"]) for row in rows]

    def append_event(self, conversation_id: str, event: TraceEvent) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO events (conversation_id, turn_id, agent, phase, title, message, payload_json, next_action, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    event.get("turn_id", ""),
                    event.get("agent", "System"),
                    event.get("phase", "update"),
                    event.get("title", ""),
                    event.get("message", ""),
                    json.dumps(event.get("payload", {}), ensure_ascii=False),
                    event.get("next_action", ""),
                    event.get("timestamp", ""),
                ),
            )
            if event.get("agent") == "System" and event.get("phase") == "complete":
                connection.execute(
                    "UPDATE turns SET status = 'completed', updated_at = ? WHERE turn_id = ?",
                    (event.get("timestamp", ""), event.get("turn_id", "")),
                )
            elif event.get("phase") == "error":
                connection.execute(
                    "UPDATE turns SET status = 'error', updated_at = ? WHERE turn_id = ?",
                    (event.get("timestamp", ""), event.get("turn_id", "")),
                )

    def complete_turn(
        self,
        conversation_id: str,
        turn_id: str,
        assistant_message: str,
        last_state: dict[str, Any],
        completed_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO messages (conversation_id, turn_id, role, content, created_at) VALUES (?, ?, 'assistant', ?, ?)",
                (conversation_id, turn_id, assistant_message, completed_at),
            )
            connection.execute(
                "UPDATE turns SET assistant_message = ?, status = 'completed', updated_at = ? WHERE turn_id = ?",
                (assistant_message, completed_at, turn_id),
            )
            connection.execute(
                "UPDATE conversations SET slots_json = ?, last_state_json = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps(last_state.get("slots", {}), ensure_ascii=False),
                    json.dumps(last_state, ensure_ascii=False),
                    completed_at,
                    conversation_id,
                ),
            )

    def mark_turn_error(self, conversation_id: str, turn_id: str, updated_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE turns SET status = 'error', updated_at = ? WHERE turn_id = ?",
                (updated_at, turn_id),
            )
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (updated_at, conversation_id),
            )
