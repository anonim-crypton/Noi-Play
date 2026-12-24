from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core.manager import GameManager
from db.repositories import GameRepository

DIST_DIR = Path(__file__).resolve().parent / "frontend" / "dist"
LEGACY_STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_webapp(manager: GameManager) -> FastAPI:
    """Create the FastAPI + WebSocket server serving the compiled React Mini App."""
    app = FastAPI(title="Noi Play Hybrid Mini App", docs_url=None, redoc_url=None)

    assets_dir = DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    elif LEGACY_STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(LEGACY_STATIC_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        target = DIST_DIR / "index.html"
        if not target.exists():
            target = LEGACY_STATIC_DIR / "index.html"
        return FileResponse(
            str(target),
            headers={"Cache-Control": "no-store, max-age=0"},
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/admin/users")
    async def admin_users(user_id: int = Query(...)) -> dict:
        if user_id not in manager.settings.get_admin_ids():
            raise HTTPException(status_code=403, detail="Ruxsat yo‘q")
        async with manager.reward_service.session_factory() as session:
            return await GameRepository.get_admin_users_summary(session, limit=250)

    @app.websocket("/ws/{chat_id}/{user_id}")
    async def game_ws(websocket: WebSocket, chat_id: int, user_id: int) -> None:
        await websocket.accept()
        manager.register_ws(chat_id, user_id, websocket)
        try:
            await websocket.send_json(manager.get_webapp_snapshot(chat_id, user_id))
            while True:
                data = await websocket.receive_json()
                act = str(data.get("act", ""))
                val = str(data.get("val", ""))
                if act == "ping":
                    await websocket.send_json({"type": "pong"})
                    continue
                res = await manager.handle_webapp_action(chat_id, user_id, act, val)
                if not res.get("ok") or res.get("alert"):
                    await websocket.send_json({"type": "toast", **res})
        except WebSocketDisconnect:
            pass
        finally:
            manager.unregister_ws(chat_id, user_id, websocket)

    return app
