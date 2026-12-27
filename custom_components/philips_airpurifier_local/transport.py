"""Serialized, bounded local CoAP operations and reconnection."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from .protocol import Status, identifier, validate


class LocalConnection:
    """Own a client for one device and close it on every failed operation."""

    def __init__(self, host: str, factory: Callable[..., Awaitable[Any]] | None = None):
        self.host = host
        self.factory = factory
        self.client: Any = None
        self.lock = asyncio.Lock()
        self.closed = False
        self.expected_id: str | None = None

    async def _connect(self):
        if self.closed:
            raise RuntimeError("Connection closed")
        if self.client is None:
            if self.factory is None:
                from philips_airctrl import CoAPClient
                self.factory = CoAPClient.create
            self.client = await self.factory(host=self.host)

    async def _disconnect(self):
        client, self.client = self.client, None
        if client:
            try:
                async with asyncio.timeout(5):
                    await client.shutdown()
            except Exception:
                # The next operation must create a fresh client.
                pass

    async def _read(self) -> Status:
        status, _ = await self.client.get_status(observe=False)
        status = validate(status)
        if self.expected_id and identifier(status, self.host) != self.expected_id:
            raise ValueError("Device identity changed")
        return status

    async def read(self) -> Status:
        async with self.lock:
            try:
                async with asyncio.timeout(30):
                    await self._connect()
                    return await self._read()
            except (Exception, asyncio.CancelledError):
                await self._disconnect()
                raise

    async def write(self, values: Status) -> Status:
        """Do not retry a command automatically; confirm by reading actual state."""
        async with self.lock:
            try:
                async with asyncio.timeout(35):
                    await self._connect()
                    if self.expected_id:
                        await self._read()
                    await self.client.set_control_values(data=values)
                    await asyncio.sleep(0.5)
                    return await self._read()
            except (Exception, asyncio.CancelledError):
                await self._disconnect()
                raise

    async def close(self):
        async with self.lock:
            self.closed = True
            await self._disconnect()
