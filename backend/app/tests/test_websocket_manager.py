import asyncio
import json
from unittest.mock import AsyncMock

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.services.websocket_manager import MonitoringWebSocketManager


def test_broadcast_event_publishes_to_redis():
    manager = MonitoringWebSocketManager()
    manager._redis = AsyncMock(spec=Redis)
    manager._redis.publish = AsyncMock()
    payload = {"event": "exam_updated"}

    asyncio.run(manager.broadcast_event(payload))

    manager._redis.publish.assert_awaited_once_with(
        manager.channel, json.dumps(payload, default=str)
    )


def test_broadcast_event_falls_back_to_local_connections_when_redis_fails():
    manager = MonitoringWebSocketManager()
    manager._redis = AsyncMock(spec=Redis)
    manager._redis.publish = AsyncMock()
    manager._redis.publish.side_effect = RedisError("Redis unavailable")
    manager._broadcast_local = AsyncMock()
    payload = {"event": "exam_updated"}

    asyncio.run(manager.broadcast_event(payload))

    manager._broadcast_local.assert_awaited_once_with(
        json.dumps(payload, default=str)
    )
