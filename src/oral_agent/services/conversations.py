from __future__ import annotations

import asyncio
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from oral_agent.config import Settings
from oral_agent.memory import resolve_subject_binding, update_long_term_memory
from oral_agent.orchestration.runner import run_turn
from oral_agent.state import ImageResource, TraceEvent
from oral_agent.storage import Storage


@dataclass
class RuntimeConversation:
    processing: bool = False
    subscribers: list[asyncio.Queue] = field(default_factory=list)


class ConversationService:
    """Persist conversations in SQLite while keeping live SSE subscribers in memory."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.storage = Storage(settings.app.db_path)
        self.runtime: dict[str, RuntimeConversation] = {}

    def _runtime(self, conversation_id: str) -> RuntimeConversation:
        return self.runtime.setdefault(conversation_id, RuntimeConversation())

    def create_conversation(self, user_id: int) -> dict[str, str]:
        conversation_id = str(uuid4())
        now = _now()
        subject_id = self.storage.create_subject(user_id, "临时咨询对象", "temporary", "low", True, now)
        self.storage.create_conversation(conversation_id, user_id, subject_id, "新对话", now)
        return {"conversation_id": conversation_id}

    def delete_conversation(self, user_id: int, conversation_id: str) -> bool:
        for path in self.storage.list_image_paths_for_conversation(conversation_id):
            Path(path).unlink(missing_ok=True)
        deleted = self.storage.delete_conversation(user_id, conversation_id)
        if deleted and conversation_id in self.runtime:
            self.runtime.pop(conversation_id, None)
        return deleted

    def list_conversations(self, user_id: int) -> list[dict]:
        items = self.storage.list_conversations(user_id)
        for item in items:
            item["processing"] = self._runtime(item["id"]).processing if item["id"] in self.runtime else False
        return items

    def get_state(self, user_id: int, conversation_id: str) -> dict:
        state = self.storage.get_conversation_state(user_id, conversation_id)
        state["processing"] = self._runtime(conversation_id).processing if conversation_id in self.runtime else False
        return state

    def update_conversation_subject(
        self,
        user_id: int,
        conversation_id: str,
        *,
        subject_id: str | None = None,
        label: str | None = None,
    ) -> dict[str, str]:
        state = self.storage.get_conversation_state(user_id, conversation_id)
        if subject_id:
            subject = self.storage.get_subject(user_id, subject_id)
            if subject is None:
                raise KeyError(subject_id)
            self.storage.assign_conversation_subject(user_id, conversation_id, subject_id)
            return {"subject_id": subject["subject_id"], "subject_label": subject["label"]}
        created_at = _now()
        new_label = (label or "新的咨询对象").strip() or "新的咨询对象"
        new_subject_id = self.storage.create_subject(user_id, new_label, "manual", "high", False, created_at)
        self.storage.assign_conversation_subject(user_id, conversation_id, new_subject_id)
        return {"subject_id": new_subject_id, "subject_label": new_label}

    async def add_subscriber(self, user_id: int, conversation_id: str) -> asyncio.Queue:
        if not self.storage.user_owns_conversation(user_id, conversation_id):
            raise KeyError(conversation_id)
        queue: asyncio.Queue = asyncio.Queue()
        self._runtime(conversation_id).subscribers.append(queue)
        return queue

    def remove_subscriber(self, conversation_id: str, queue: asyncio.Queue) -> None:
        runtime = self._runtime(conversation_id)
        if queue in runtime.subscribers:
            runtime.subscribers.remove(queue)

    def broadcast(self, conversation_id: str, event: TraceEvent) -> None:
        self.storage.append_event(conversation_id, event)
        runtime = self._runtime(conversation_id)
        for queue in list(runtime.subscribers):
            queue.put_nowait(event)

    def upload_image(
        self,
        user_id: int,
        conversation_id: str,
        file_name: str,
        mime_type: str,
        file_stream,
    ) -> ImageResource:
        if not self.storage.user_owns_conversation(user_id, conversation_id):
            raise KeyError(conversation_id)
        image_id = str(uuid4())
        suffix = Path(file_name).suffix or ".jpg"
        upload_dir = Path(self.settings.app.upload_dir).expanduser().resolve() / str(user_id) / conversation_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        stored_path = upload_dir / f"{image_id}{suffix.lower()}"
        with stored_path.open("wb") as target:
            shutil.copyfileobj(file_stream, target)
        uploaded_at = _now()
        self.storage.create_image(
            image_id=image_id,
            conversation_id=conversation_id,
            file_name=file_name,
            mime_type=mime_type,
            file_path=str(stored_path),
            uploaded_at=uploaded_at,
        )
        return {
            "image_id": image_id,
            "file_name": file_name,
            "mime_type": mime_type,
            "file_path": str(stored_path),
            "uploaded_at": uploaded_at,
        }

    def delete_image(self, user_id: int, image_id: str) -> bool:
        record = self.storage.delete_image(user_id, image_id)
        if record is None:
            return False
        Path(record["file_path"]).unlink(missing_ok=True)
        return True

    async def submit_message(
        self,
        user_id: int,
        conversation_id: str,
        message: str,
        image_ids: list[str] | None = None,
    ) -> None:
        if not self.storage.user_owns_conversation(user_id, conversation_id):
            raise KeyError(conversation_id)
        runtime = self._runtime(conversation_id)
        if runtime.processing:
            raise RuntimeError("conversation_busy")
        runtime.processing = True
        turn_id = str(uuid4())
        now = _now()
        self.storage.create_turn(conversation_id, turn_id, message, now)
        image_ids = image_ids or []
        self.storage.assign_images_to_turn(conversation_id, turn_id, image_ids)
        self.broadcast(conversation_id, _system_event(turn_id, "update", "已接收你的问题，正在启动多智能体问诊流程。", {}))
        loop = asyncio.get_running_loop()
        asyncio.create_task(self._process_turn(loop, user_id, conversation_id, turn_id, message, image_ids))

    async def _process_turn(
        self,
        loop: asyncio.AbstractEventLoop,
        user_id: int,
        conversation_id: str,
        turn_id: str,
        message: str,
        image_ids: list[str],
    ) -> None:
        def callback(event: TraceEvent) -> None:
            event["turn_id"] = turn_id
            loop.call_soon_threadsafe(self.broadcast, conversation_id, event)

        try:
            state = self.storage.get_conversation_state(user_id, conversation_id)
            subject_resolution = resolve_subject_binding(
                message,
                {
                    "subject_id": state.get("subject_id", ""),
                    "label": state.get("subject_label", ""),
                    "confidence": state.get("subject_confidence", "low"),
                },
                state.get("subjects", []),
            )
            current_subject_id = state.get("subject_id", "")
            if subject_resolution["action"] == "bind_existing" and subject_resolution.get("subject_id"):
                current_subject_id = subject_resolution["subject_id"]
                self.storage.assign_conversation_subject(user_id, conversation_id, current_subject_id)
            elif current_subject_id and subject_resolution["action"] == "update_current":
                self.storage.update_subject(
                    user_id,
                    current_subject_id,
                    label=subject_resolution["label"],
                    kind=subject_resolution["kind"],
                    confidence=subject_resolution["confidence"],
                    is_temporary=subject_resolution["kind"] == "temporary",
                )
            state = self.storage.get_conversation_state(user_id, conversation_id)
            history = state.get("messages", [])
            if history and history[-1].get("role") == "user" and history[-1].get("content") == message:
                history = history[:-1]
            image_rows = self.storage.get_images(conversation_id, image_ids)
            current_images: list[ImageResource] = [
                {
                    "image_id": row["image_id"],
                    "file_name": row["file_name"],
                    "mime_type": row["mime_type"],
                    "file_path": row["file_path"],
                    "uploaded_at": row["uploaded_at"],
                }
                for row in image_rows
            ]
            result = await asyncio.to_thread(
                run_turn,
                message,
                history,
                state.get("slots", {}),
                current_images,
                state.get("visual_observations", []),
                state.get("knowledge_observations", []),
                state.get("last_state", {}).get("followup_history", []),
                state.get("long_term_memory", {}),
                {
                    "subject_id": state.get("subject_id", ""),
                    "subject_label": state.get("subject_label", ""),
                    "subject_confidence": state.get("subject_confidence", "low"),
                    "subject_followup_prompt": subject_resolution.get("subject_followup_prompt", ""),
                },
                self.settings,
                callback,
            )
            for observation in result.get("visual_observations", []):
                if observation.get("image_id") in image_ids:
                    self.storage.update_image_analysis(observation["image_id"], observation)
            updated_memory = update_long_term_memory(
                state.get("long_term_memory", {}),
                result,
                subject_label=state.get("subject_label", ""),
            )
            result["long_term_memory"] = updated_memory
            result["subject_id"] = state.get("subject_id", "")
            result["subject_label"] = state.get("subject_label", "")
            result["subject_confidence"] = state.get("subject_confidence", "low")
            assistant_message = result.get("final_answer", "")
            self.storage.complete_turn(conversation_id, turn_id, assistant_message, result, _now())
            if state.get("subject_id"):
                self.storage.upsert_subject_memory(state["subject_id"], updated_memory, _now())
            branch_taken = "inquiry" if result.get("stop_reason") == "awaiting_more_information" else "synthesis"
            outcome = "followup" if branch_taken == "inquiry" else "final_guidance"
            self.broadcast(
                conversation_id,
                _system_event(
                    turn_id,
                    "complete",
                    "本轮问诊已完成，正在展示最终回复。",
                    {"final_answer": assistant_message, "turn_outcome": outcome, "branch_taken": branch_taken},
                ),
            )
        except Exception as exc:
            now = _now()
            self.storage.mark_turn_error(conversation_id, turn_id, now)
            self.broadcast(conversation_id, _system_event(turn_id, "error", f"问诊流程执行失败：{exc}", {}))
        finally:
            self._runtime(conversation_id).processing = False


def _system_event(turn_id: str, phase: str, message: str, payload: dict) -> TraceEvent:
    return {
        "agent": "System",
        "phase": phase,
        "title": "系统状态",
        "message": message,
        "payload": payload,
        "turn_id": turn_id,
        "next_action": "",
        "timestamp": _now(),
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
