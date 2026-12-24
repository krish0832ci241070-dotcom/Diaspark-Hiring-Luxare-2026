from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from app.security.jwt_handler import decode_token
from app.services.websocket_manager import ws_manager

router = APIRouter()


@router.websocket("/ws/monitoring")
async def monitoring_websocket(websocket: WebSocket, token: str = Query(...)):
    try:
        payload = decode_token(token, expected_type="access")
        if payload.get("role") not in {"SUPER_ADMIN", "HR_ADMIN"}:
            await websocket.close(code=1008)
            return
    except Exception:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
