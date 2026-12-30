from __future__ import annotations

import importlib.util
import json
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "run_polymarket_realtime.py"


def load_script_module():
    spec = importlib.util.spec_from_file_location("run_polymarket_realtime", SCRIPT_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_select_preferred_market_prefers_priced_row_over_pinned_null() -> None:
    module = load_script_module()
    priced_row = {
        "market_id": "priced",
        "market_family": "station_temperature",
        "updated_at": "2026-04-20T00:00:00+00:00",
        "yes_price": 0.61,
        "no_price": 0.39,
        "market_probability": 0.61,
    }
    pinned_null_row = {
        "market_id": "pinned",
        "market_family": "station_temperature",
        "updated_at": "2026-04-20T01:00:00+00:00",
        "yes_price": None,
        "no_price": None,
        "market_probability": None,
    }

    selected = module.select_preferred_market(
        [pinned_null_row, priced_row],
        pinned_market_id="pinned",
        pinned_family="station_temperature",
    )

    assert selected is not None
    assert selected["market_id"] == "priced"


def test_select_startup_simple_snapshot_uses_existing_priced_snapshot(tmp_path: Path) -> None:
    module = load_script_module()
    existing_snapshot = {
        "market_id": "existing_priced",
        "market_family": "station_temperature",
        "updated_at": "2026-04-20T01:00:00+00:00",
        "yes_price": 0.67,
        "no_price": 0.33,
        "market_probability": 0.67,
    }
    (tmp_path / "market_realtime_simple_station_temperature.json").write_text(
        json.dumps(existing_snapshot),
        encoding="utf-8",
    )
    initial_family_snapshots = {
        "station_temperature": {
            "market_id": "initial_null",
            "market_family": "station_temperature",
            "updated_at": "2026-04-20T00:00:00+00:00",
            "yes_price": None,
            "no_price": None,
            "market_probability": None,
        }
    }

    selected = module.select_startup_simple_snapshot(
        initial_family_snapshots=initial_family_snapshots,
        output_dir=tmp_path,
        pinned_market_id=None,
        pinned_family="station_temperature",
    )

    assert selected is not None
    assert selected["market_id"] == "existing_priced"


def test_select_fallback_candidates_prefers_current_active_then_family_rank() -> None:
    module = load_script_module()
    initial_family_snapshots = {
        "station_temperature": {
            "market_id": "2290078",
            "market_family": "station_temperature",
            "updated_at": "2026-12-29T01:00:00+00:00",
        },
        "global_temperature_index": {
            "market_id": "678686",
            "market_family": "global_temperature_index",
            "updated_at": "2026-12-29T01:00:00+00:00",
        },
    }
    current = {
        "market_id": "678689",
        "market_family": "global_temperature_index",
        "updated_at": "2026-12-29T01:01:00+00:00",
    }
    registry_rows = [{"market_id": "678689"}, {"market_id": "678686"}, {"market_id": "2290078"}]

    candidates = module.select_fallback_candidates(
        initial_family_snapshots=initial_family_snapshots,
        current_snapshot=current,
        registry_rows=registry_rows,
    )

    assert [c["market_id"] for c in candidates] == ["678689", "678686", "2290078"]


def test_write_json_if_not_older_blocks_backward_overwrite_same_market(tmp_path: Path) -> None:
    module = load_script_module()
    target = tmp_path / "market_realtime_simple.json"
    newer = {"market_id": "678689", "updated_at": "2026-12-29T01:25:00+00:00", "yes_price": 0.01}
    older = {"market_id": "678689", "updated_at": "2026-12-29T01:23:00+00:00", "yes_price": 0.02}
    newest = {"market_id": "678689", "updated_at": "2026-12-29T01:26:00+00:00", "yes_price": 0.03}
    other = {"market_id": "678686", "updated_at": "2026-12-29T01:20:00+00:00", "yes_price": 0.98}

    assert module._write_json_if_not_older(target, newer) is True
    assert module._write_json_if_not_older(target, older) is False
    assert json.loads(target.read_text(encoding="utf-8"))["updated_at"] == "2026-12-29T01:25:00+00:00"
    assert module._write_json_if_not_older(target, newest) is True
    assert json.loads(target.read_text(encoding="utf-8"))["updated_at"] == "2026-12-29T01:26:00+00:00"
    assert module._write_json_if_not_older(target, other) is True
    assert json.loads(target.read_text(encoding="utf-8"))["market_id"] == "678686"



def test_gamma_fallback_default_stays_below_clob_fresh_threshold(monkeypatch) -> None:
    monkeypatch.delenv("GAMMA_FALLBACK_REFRESH_SECONDS", raising=False)
    module = load_script_module()
    # polymarket_clob fresh threshold in the source policy registry is 30s.
    assert 0 < module.GAMMA_FALLBACK_REFRESH_SECONDS < 30


def test_write_json_is_atomic_and_leaves_no_tmp(tmp_path) -> None:
    module = load_script_module()
    target = tmp_path / "out.json"
    module.write_json(target, {"a": 1})
    module.write_json(target, {"a": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": 2}
    assert [p.name for p in tmp_path.iterdir()] == ["out.json"]


def test_extract_location_name_strips_threshold_clause() -> None:
    module = load_script_module()
    assert (
        module.extract_location_name(
            "Will the highest temperature in Jinan be 15°C or below on May 20?"
        )
        == "Jinan"
    )
    assert (
        module.extract_location_name(
            "Will the highest temperature in New York City reach 90°F on July 4?"
        )
        == "New York City"
    )


def test_fetch_gamma_market_snapshot_skips_closed_market(monkeypatch) -> None:
    module = load_script_module()

    class _DummyResponse:
        def __init__(self, payload: dict) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._payload

    class _DummyClient:
        def __init__(self, payload: dict) -> None:
            self._payload = payload

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def get(self, url: str) -> _DummyResponse:
            return _DummyResponse(self._payload)

    closed_payload = {
        "id": "1619345",
        "closed": True,
        "question": "Will the highest temperature in Shanghai be 11°C on December 28?",
        "outcomePrices": '["1", "0"]',
    }
    monkeypatch.setattr(module.httpx, "Client", lambda timeout=15: _DummyClient(closed_payload))
    assert module._fetch_gamma_market_snapshot({"market_id": "1619345"}) is None

    open_payload = {
        "id": "1629000",
        "closed": False,
        "question": "Will the highest temperature in Shanghai be 12°C on December 30?",
        "outcomePrices": '["0.42", "0.58"]',
    }
    monkeypatch.setattr(module.httpx, "Client", lambda timeout=15: _DummyClient(open_payload))
    snap = module._fetch_gamma_market_snapshot({"market_id": "1629000"})
    assert snap is not None
    assert snap["market_id"] == "1629000"
    assert snap["yes_price"] == 0.42
    assert snap["no_price"] == 0.58


def test_fetch_first_open_gamma_snapshot_continues_after_error_and_closed(monkeypatch) -> None:
    import asyncio

    module = load_script_module()
    calls: list[str] = []

    def fake_fetch(candidate: dict) -> dict | None:
        mid = candidate["market_id"]
        calls.append(mid)
        if mid == "err_market":
            raise RuntimeError("simulated network timeout")
        if mid == "closed_market":
            return None
        return {
            "market_id": mid,
            "market_family": "station_temperature",
            "market_probability": 0.61,
            "yes_price": 0.61,
            "no_price": 0.39,
        }

    monkeypatch.setattr(module, "_fetch_gamma_market_snapshot", fake_fetch)

    result = asyncio.run(
        module._fetch_first_open_gamma_snapshot(
            [
                {"market_id": "err_market"},
                {"market_id": "closed_market"},
                {"market_id": "open_market"},
            ]
        )
    )
    assert calls == ["err_market", "closed_market", "open_market"]
    assert result is not None
    assert result["market_id"] == "open_market"

