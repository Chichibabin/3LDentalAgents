from __future__ import annotations

import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from oral_agent.config import Settings, load_settings
from oral_agent.services.conversations import ConversationService


class MessageRequest(BaseModel):
    message: str


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the backend API used by the standalone React frontend."""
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

    @app.post("/api/conversations")
    async def create_conversation() -> dict:
        session = service.create_conversation()
        return {"conversation_id": session.id}

    @app.post("/api/conversations/{conversation_id}/messages")
    async def send_message(conversation_id: str, payload: MessageRequest) -> dict:
        try:
            await service.submit_message(conversation_id, payload.message)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return {"status": "accepted"}

    @app.get("/api/conversations/{conversation_id}/state")
    async def get_state(conversation_id: str) -> dict:
        try:
            session = service.get_session(conversation_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="conversation_not_found") from exc
        return service.serialize_state(session)

    @app.get("/api/conversations/{conversation_id}/events")
    async def events(conversation_id: str) -> StreamingResponse:
        try:
            queue = await service.add_subscriber(conversation_id)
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


def _format_sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
