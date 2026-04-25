from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, field_validator

from oral_agent.config import Settings, load_settings
from oral_agent.security import generate_token, hash_password, verify_password
from oral_agent.services.conversations import ConversationService
from oral_agent.storage import IntegrityConflict


class MessageRequest(BaseModel):
    message: str
    image_ids: list[str] = []


class CredentialsRequest(BaseModel):
    username: str
    password: str

    @field_validator("username", "password")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value


class SubjectUpdateRequest(BaseModel):
    subject_id: str | None = None
    label: str | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or load_settings()
    service = ConversationService(app_settings)
    app = FastAPI(title="Oral Agent API")
    app.state.conversations = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/")
    async def root() -> JSONResponse:
        return JSONResponse({"service": "oral-agent-api", "status": "ok"})

    @app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @app.post("/api/auth/register")
    async def register(payload: CredentialsRequest) -> dict:
        try:
            user_id = service.storage.create_user(payload.username, hash_password(payload.password), _now())
        except IntegrityConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        token = generate_token()
        service.storage.create_auth_session(user_id, token, _now())
        return {"token": token, "user": {"id": user_id, "username": payload.username}}

    @app.post("/api/auth/login")
    async def login(payload: CredentialsRequest) -> dict:
        user = service.storage.get_user_by_username(payload.username)
        if user is None or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="invalid_credentials")
        token = generate_token()
        service.storage.create_auth_session(int(user["id"]), token, _now())
        return {"token": token, "user": {"id": user["id"], "username": user["username"]}}

    @app.get("/api/auth/me")
    async def me(request: Request) -> dict:
        user = _require_user(service, request)
        return {"user": {"id": user["id"], "username": user["username"]}}

    @app.get("/api/conversations")
    async def list_conversations(request: Request) -> dict:
        user = _require_user(service, request)
        return {"items": service.list_conversations(int(user["id"]))}

    @app.post("/api/conversations")
    async def create_conversation(request: Request) -> dict:
        user = _require_user(service, request)
        return service.create_conversation(int(user["id"]))

    @app.delete("/api/conversations/{conversation_id}")
    async def delete_conversation(conversation_id: str, request: Request) -> dict:
        user = _require_user(service, request)
        deleted = service.delete_conversation(int(user["id"]), conversation_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="conversation_not_found")
        return {"status": "deleted"}

    @app.patch("/api/conversations/{conversation_id}/subject")
    async def update_conversation_subject(conversation_id: str, payload: SubjectUpdateRequest, request: Request) -> dict:
        user = _require_user(service, request)
        if not payload.subject_id and not payload.label:
            raise HTTPException(status_code=400, detail="missing_subject_target")
        try:
            return service.update_conversation_subject(
                int(user["id"]),
                conversation_id,
                subject_id=payload.subject_id,
                label=payload.label,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="subject_not_found") from exc

    @app.post("/api/conversations/{conversation_id}/messages")
    async def send_message(conversation_id: str, payload: MessageRequest, request: Request) -> dict:
        user = _require_user(service, request)
        try:
            await service.submit_message(int(user["id"]), conversation_id, payload.message, payload.image_ids)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"status": "accepted"}

    @app.post("/api/conversations/{conversation_id}/images")
    async def upload_image(conversation_id: str, request: Request, file: UploadFile = File(...)) -> dict:
        user = _require_user(service, request)
        if not (file.content_type or "").startswith("image/"):
            raise HTTPException(status_code=400, detail="unsupported_file_type")
        try:
            resource = service.upload_image(int(user["id"]), conversation_id, file.filename or "image.jpg", file.content_type or "image/jpeg", file.file)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc
        return {"image": _serialize_image(resource, request, resolved_token=_token_from_header(request))}

    @app.get("/api/images/{image_id}")
    async def get_image(image_id: str, request: Request, token: str | None = Query(default=None)):
        user = _require_user(service, request, token)
        image = service.storage.get_image(int(user["id"]), image_id)
        if image is None:
            raise HTTPException(status_code=404, detail="image_not_found")
        image_path = _resolve_image_file_path(image["file_path"], service.settings.app.upload_dir)
        if image_path is None:
            raise HTTPException(status_code=404, detail="image_file_not_found")
        return FileResponse(str(image_path), media_type=image["mime_type"], filename=image["file_name"])

    @app.delete("/api/images/{image_id}")
    async def delete_image(image_id: str, request: Request) -> dict:
        user = _require_user(service, request)
        deleted = service.delete_image(int(user["id"]), image_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="image_not_found")
        return {"status": "deleted"}

    @app.get("/api/conversations/{conversation_id}/state")
    async def get_state(conversation_id: str, request: Request) -> dict:
        user = _require_user(service, request)
        try:
            state = service.get_state(int(user["id"]), conversation_id)
            token = _token_from_header(request)
            all_images: list[dict] = []
            for turn in state.get("turns", []):
                turn["images"] = [_serialize_image(image, request, token) for image in turn.get("images", [])]
                all_images.extend(turn["images"])
            state["pending_images"] = [_serialize_image(image, request, token) for image in state.get("pending_images", [])]
            all_images.extend(state["pending_images"])
            image_map = {image["image_id"]: image for image in all_images}
            if "last_state" in state and isinstance(state["last_state"], dict):
                state["last_state"]["long_term_memory"] = state.get("long_term_memory", {})
                state["last_state"]["subject_id"] = state.get("subject_id", "")
                state["last_state"]["subject_label"] = state.get("subject_label", "")
                state["last_state"]["subject_confidence"] = state.get("subject_confidence", "low")
                explicit_refs = [
                    _serialize_image(image, request, token)
                    for image in state["last_state"].get("image_references", [])
                ]
                for image in explicit_refs:
                    image_map[image["image_id"]] = image
                state["last_state"]["image_references"] = list(image_map.values())
                for observation in state["last_state"].get("visual_observations", []):
                    image_id = observation.get("image_id")
                    if image_id and image_id in image_map:
                        observation["image_url"] = image_map[image_id]["url"]
            return state
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc

    @app.get("/api/conversations/{conversation_id}/export")
    async def export_conversation(conversation_id: str, request: Request) -> Response:
        user = _require_user(service, request)
        try:
            state = service.get_state(int(user["id"]), conversation_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc

        token = _token_from_header(request)
        all_images: list[dict] = []
        for turn in state.get("turns", []):
            turn["images"] = [_serialize_image(image, request, token) for image in turn.get("images", [])]
            all_images.extend(turn["images"])
        state["pending_images"] = [_serialize_image(image, request, token) for image in state.get("pending_images", [])]
        all_images.extend(state["pending_images"])
        markdown = _render_conversation_markdown(state)
        filename = _build_export_filename(state.get("title", "对话记录"))
        headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"}
        return Response(content=markdown, media_type="text/markdown; charset=utf-8", headers=headers)

    @app.get("/api/conversations/{conversation_id}/events")
    async def events(conversation_id: str, request: Request, token: str | None = Query(default=None)) -> StreamingResponse:
        user = _require_user(service, request, token)
        try:
            queue = await service.add_subscriber(int(user["id"]), conversation_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc

        async def event_stream():
            try:
                yield _format_sse(
                    {
                        "agent": "System",
                        "phase": "start",
                        "title": "系统状态",
                        "message": "事件流已连接。",
                        "payload": {},
                        "turn_id": "",
                        "next_action": "",
                        "timestamp": "",
                    }
                )
                while True:
                    event = await queue.get()
                    yield _format_sse(event)
            finally:
                service.remove_subscriber(conversation_id, queue)

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return app


def _require_user(service: ConversationService, request: Request, token: str | None = None) -> dict:
    resolved = token or _token_from_header(request)
    if not resolved:
        raise HTTPException(status_code=401, detail="missing_auth")
    user = service.storage.get_user_by_token(resolved)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid_auth")
    return user


def _token_from_header(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:].strip()
    return ""


def _format_sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def _serialize_image(image: dict, request: Request, resolved_token: str = "") -> dict:
    token = resolved_token or _token_from_header(request)
    suffix = f"?token={token}" if token else ""
    return {
        "image_id": image.get("image_id", ""),
        "file_name": image.get("file_name", ""),
        "mime_type": image.get("mime_type", ""),
        "uploaded_at": image.get("uploaded_at", ""),
        # Use a same-origin relative path so image rendering survives FRP,
        # reverse proxies, and non-default public ports without relying on
        # forwarded host reconstruction.
        "url": f"/api/images/{image.get('image_id', '')}{suffix}",
    }


def _resolve_image_file_path(stored_path: str, upload_dir: str) -> Path | None:
    path = Path(stored_path).expanduser()
    if path.exists():
        return path

    parts = path.parts
    try:
        uploads_index = next(index for index, part in enumerate(parts) if part == "uploads")
    except StopIteration:
        return None

    relative_parts = parts[uploads_index + 1 :]
    if not relative_parts:
        return None
    remapped = Path(upload_dir).expanduser().resolve().joinpath(*relative_parts)
    return remapped if remapped.exists() else None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_export_filename(title: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "-_一二三四五六七八九十口腔问诊记录 " else "-" for ch in (title or "对话记录"))
    cleaned = "-".join(cleaned.split()) or "对话记录"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{cleaned}-{stamp}.md"


def _render_conversation_markdown(state: dict) -> str:
    title = state.get("title") or "未命名对话"
    lines = [
        f"# {title}",
        "",
        f"- 导出时间：{_now()}",
        f"- 会话编号：{state.get('conversation_id', '')}",
        f"- 当前咨询对象：{state.get('subject_label', '未明确')}",
        "",
    ]

    last_state = state.get("last_state") or {}
    summary_lines = _render_summary_section(last_state)
    if summary_lines:
        lines.extend(["## 对话摘要", "", *summary_lines, ""])

    for index, turn in enumerate(state.get("turns", []), start=1):
        lines.extend(_render_turn_section(index, turn))

    return "\n".join(lines).strip() + "\n"


def _render_summary_section(last_state: dict) -> list[str]:
    if not last_state:
        return []
    rows: list[str] = []
    if last_state.get("clinical_summary"):
        rows.append(f"- 当前判断：{last_state['clinical_summary']}")
    if last_state.get("subject_label"):
        rows.append(f"- 当前咨询对象：{last_state['subject_label']}")
    if last_state.get("care_plan"):
        rows.append("- 当前建议：")
        rows.extend(f"  - {item}" for item in last_state["care_plan"])
    if last_state.get("warning_signs"):
        rows.append("- 需要警惕的情况：")
        rows.extend(f"  - {item}" for item in last_state["warning_signs"])
    if last_state.get("long_term_memory", {}).get("summary"):
        rows.append(f"- 长程记忆：{last_state['long_term_memory']['summary']}")
    if last_state.get("visual_observations"):
        rows.append("- 图片观察：")
        for observation in last_state["visual_observations"]:
            if observation.get("image_conclusion"):
                rows.append(f"  - 图像结论：{observation['image_conclusion']}")
            for sign in observation.get("visible_signs", [])[:3]:
                rows.append(f"    - 可见征象：{sign}")
    if last_state.get("knowledge_observations"):
        rows.append("- 知识依据：")
        for item in last_state["knowledge_observations"]:
            if item.get("knowledge_summary"):
                rows.append(f"  - {item['knowledge_summary']}")
    return rows


def _render_turn_section(index: int, turn: dict) -> list[str]:
    lines = [
        f"## 第{index}轮",
        "",
        "### 用户输入",
        "",
        turn.get("user_message", "") or "（空）",
        "",
    ]

    if turn.get("images"):
        lines.extend(["### 相关图片", ""])
        for image in turn["images"]:
            lines.append(f"- {image.get('file_name', '未命名图片')}：{image.get('url', '')}")
        lines.append("")

    if turn.get("events"):
        lines.extend(["### 处理过程", ""])
        for event_idx, event in enumerate(turn["events"], start=1):
            lines.extend(_render_event_block(event_idx, event))
        lines.append("")

    lines.extend([
        "### 最终回复",
        "",
        turn.get("assistant_message", "") or "（暂无最终回复）",
        "",
    ])
    return lines


def _render_event_block(index: int, event: dict) -> list[str]:
    agent_labels = {
        "System": "系统",
        "Visual Tool": "视觉工具",
        "Router Agent": "意图解析",
        "Knowledge Tool": "知识工具",
        "Evidence Planner Agent": "证据评估",
        "Inquiry Agent": "追问生成",
        "Clinical Synthesis Agent": "综合研判",
        "Safety Guard Agent": "安全校验",
    }
    phase_labels = {
        "start": "开始",
        "update": "处理中",
        "complete": "完成",
        "error": "异常",
    }
    title = event.get("title") or agent_labels.get(event.get("agent", ""), event.get("agent", "未命名节点"))
    lines = [
        f"#### 步骤{index}：{agent_labels.get(event.get('agent', ''), event.get('agent', '未命名节点'))}",
        "",
        f"- 阶段：{phase_labels.get(event.get('phase', ''), event.get('phase', '未知'))}",
        f"- 标题：{title}",
    ]
    if event.get("message"):
        lines.append(f"- 说明：{event['message']}")
    if event.get("next_action"):
        lines.append(f"- 下一步：{event['next_action']}")
    payload = event.get("payload") or {}
    if payload:
        lines.extend(["- 结构化输出：", "```json", json.dumps(payload, ensure_ascii=False, indent=2), "```"])
    lines.append("")
    return lines
