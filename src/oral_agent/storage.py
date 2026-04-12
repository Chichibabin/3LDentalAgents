from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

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
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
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
                """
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

    def create_conversation(self, conversation_id: str, user_id: int, title: str, created_at: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO conversations (id, user_id, title, slots_json, last_state_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (conversation_id, user_id, title, "{}", "{}", created_at, created_at),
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
                       COALESCE((
                           SELECT content FROM messages
                           WHERE messages.conversation_id = conversations.id
                           ORDER BY id DESC LIMIT 1
                       ), '') AS last_preview
                FROM conversations
                WHERE user_id = ?
                ORDER BY updated_at DESC, created_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation_state(self, user_id: int, conversation_id: str) -> dict[str, Any]:
        with self._connect() as connection:
            conversation = connection.execute(
                "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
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

        serialized_turns: list[TurnRecord] = []
        for row in turns:
            serialized_turns.append(
                {
                    "turn_id": row["turn_id"],
                    "user_message": row["user_message"],
                    "assistant_message": row["assistant_message"],
                    "status": row["status"],
                    "events": event_map.get(row["turn_id"], []),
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
        }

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
