from __future__ import annotations

import asyncio
import json
import websockets


class PolymarketMarketStream:
    WS_URL = "wss://ws-subscriptions-clob.polymarket.com/ws/market"

    def __init__(
        self,
        asset_ids: list[str],
        reconnect_delay_seconds: float = 2.0,
        max_reconnect_delay_seconds: float = 30.0,
        max_reconnects: int | None = None,
    ) -> None:
        self.asset_ids = [a for a in asset_ids if a]
        self.reconnect_delay_seconds = reconnect_delay_seconds
        self.max_reconnect_delay_seconds = max_reconnect_delay_seconds
        self.max_reconnects = max_reconnects

    async def run(self, on_event) -> None:
        if not self.asset_ids:
            raise RuntimeError("No asset_ids to subscribe")

        delay = self.reconnect_delay_seconds
        reconnects = 0

        while True:
            try:
                async with websockets.connect(
                    self.WS_URL,
                    ping_interval=20,
                    ping_timeout=20,
                ) as ws:
                    delay = self.reconnect_delay_seconds
                    await ws.send(
                        json.dumps(
                            {
                                "assets_ids": self.asset_ids,
                                "type": "market",
                            }
                        )
                    )

                    while True:
                        raw = await ws.recv()
                        if not raw or (isinstance(raw, str) and raw.strip() in {"", "PING", "PONG"}):
                            continue
                        try:
                            event = json.loads(raw)
                        except (json.JSONDecodeError, TypeError):
                            continue
                        if isinstance(event, list):
                            for item in event:
                                if isinstance(item, dict):
                                    await on_event(item)
                        elif isinstance(event, dict):
                            await on_event(event)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                reconnects += 1
                if self.max_reconnects is not None and reconnects > self.max_reconnects:
                    raise
                print(f"[ws-stream] connection lost ({exc}); reconnecting in {delay:.1f}s")
                await asyncio.sleep(delay)
                delay = min(delay * 2, self.max_reconnect_delay_seconds)
