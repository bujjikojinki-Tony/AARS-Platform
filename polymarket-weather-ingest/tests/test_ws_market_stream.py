from __future__ import annotations

import asyncio
import json

from polymarket_weather_ingest.ingest import ws_market_stream as ws_mod
from polymarket_weather_ingest.ingest.ws_market_stream import PolymarketMarketStream


class _FakeWS:
    def __init__(self, messages: list[str], fail_after: bool = False) -> None:
        self.messages = list(messages)
        self.fail_after = fail_after
        self.sent: list[str] = []

    async def __aenter__(self) -> _FakeWS:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False

    async def send(self, payload: str) -> None:
        self.sent.append(payload)

    async def recv(self) -> str:
        if self.messages:
            return self.messages.pop(0)
        if self.fail_after:
            raise RuntimeError("simulated disconnect")
        raise asyncio.CancelledError()


def test_ws_stream_skips_pong_unpacks_batches_and_reconnects(monkeypatch) -> None:
    sessions = [
        _FakeWS(
            [
                "PONG",
                "PING",
                "   ",
                "{invalid-json",
                json.dumps([{"event_type": "book", "asset_id": "a1"}, {"event_type": "price", "asset_id": "a2"}]),
            ],
            fail_after=True,
        ),
        _FakeWS(
            [json.dumps({"event_type": "book", "asset_id": "a3"})],
            fail_after=False,
        ),
    ]
    call_count = 0

    def fake_connect(url: str, **kwargs):
        nonlocal call_count
        session = sessions[call_count]
        call_count += 1
        return session

    monkeypatch.setattr(ws_mod.websockets, "connect", fake_connect)

    received: list[dict] = []

    async def on_event(event: dict) -> None:
        received.append(event)

    stream = PolymarketMarketStream(
        asset_ids=["a1", "a2", "a3"],
        reconnect_delay_seconds=0.0,
        max_reconnect_delay_seconds=0.0,
        max_reconnects=1,
    )

    try:
        asyncio.run(stream.run(on_event))
    except asyncio.CancelledError:
        pass

    assert call_count == 2
    assert received == [
        {"event_type": "book", "asset_id": "a1"},
        {"event_type": "price", "asset_id": "a2"},
        {"event_type": "book", "asset_id": "a3"},
    ]
