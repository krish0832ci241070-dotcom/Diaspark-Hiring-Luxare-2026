import asyncio
import json
import logging
from contextlib import suppress
from typing import List
from fastapi import WebSocket
from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


class MonitoringWebSocketManager:
    channel = "diaspark:monitoring-events"

    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self._redis: Redis | None = None
        self._subscriber_task: asyncio.Task | None = None

    async def start(self, redis_url: str):
        client = Redis.from_url(redis_url, decode_responses=True)
        try:
            await client.ping()
        except Exception:
            await client.aclose()
            raise
        self._redis = client
        self._subscriber_task = asyncio.create_task(self._consume_events(client))

    async def stop(self):
        subscriber = self._subscriber_task
        self._subscriber_task = None
        if subscriber:
            subscriber.cancel()
            with suppress(asyncio.CancelledError):
                await subscriber
        client = self._redis
        self._redis = None
        if client:
            await client.aclose()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_event(self, payload: dict):
        message = json.dumps(payload, default=str)
        if self._redis:
            try:
                await self._redis.publish(self.channel, message)
                return
            except RedisError:
                logger.exception("Unable to publish monitoring event through Redis; broadcasting locally")
        await self._broadcast_local(message)

    async def _consume_events(self, client: Redis):
        retry_delay = 1
        while True:
            try:
                async with client.pubsub() as pubsub:
                    await pubsub.subscribe(self.channel)
                    retry_delay = 1
                    async for message in pubsub.listen():
                        if message["type"] == "message":
                            await self._broadcast_local(message["data"])
            except asyncio.CancelledError:
                raise
            except RedisError:
                logger.exception("Redis monitoring subscription failed; retrying")
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 30)

    async def _broadcast_local(self, message: str):
        dead: List[WebSocket] = []
        for ws in self.active_connections:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = MonitoringWebSocketManager()
