from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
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


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or load_settings()
    service = ConversationService(app_settings)
    app = FastAPI(title="Oral Agent API")
    app.state.conversations = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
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
        return FileResponse(image["file_path"], media_type=image["mime_type"], filename=image["file_name"])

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
        "url": f"{request.base_url}api/images/{image.get('image_id', '')}{suffix}",
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
