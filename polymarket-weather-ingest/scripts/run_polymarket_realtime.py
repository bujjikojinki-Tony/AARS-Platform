from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx

from polymarket_weather_ingest.discovery.weather_filter import WeatherFilter
from polymarket_weather_ingest.ingest.gamma_client import GammaClient
from polymarket_weather_ingest.ingest.market_snapshot_builder import MarketSnapshotBuilder
from polymarket_weather_ingest.ingest.market_state_reducer import MarketStateReducer
from polymarket_weather_ingest.ingest.market_band_scheme import derive_market_band_spec
from polymarket_weather_ingest.ingest.realtime_registry import RealtimeRegistry
from polymarket_weather_ingest.ingest.ws_market_stream import PolymarketMarketStream


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "outputs"
SNAPSHOT_PATH = OUTPUT_DIR / "market_realtime_snapshot.json"
SIMPLE_PATH = OUTPUT_DIR / "market_realtime_simple.json"
REGISTRY_PATH = OUTPUT_DIR / "weather_asset_registry.json"
WEATHER_BUNDLES_PATH = OUTPUT_DIR / "weather_realtime_bundles.json"
DISCOVERY_PAGE_SIZE = 100
DISCOVERY_MAX_OFFSET = 1000
PINNED_MARKET_ID = os.getenv("PINNED_MARKET_ID") or None
PINNED_MARKET_FAMILY = os.getenv("PINNED_MARKET_FAMILY") or None
if PINNED_MARKET_FAMILY == "all":
    PINNED_MARKET_FAMILY = None
USE_DISCOVERY_CACHE_FALLBACK = os.getenv("USE_DISCOVERY_CACHE_FALLBACK", "1") != "0"
# Must stay below the polymarket_clob fresh threshold (30s) in the source policy
# registry; quiet markets emit no WS events, so this real Gamma refresh is what
# keeps updated_at honest and prevents healthy/degraded flapping.
GAMMA_FALLBACK_REFRESH_SECONDS = int(os.getenv("GAMMA_FALLBACK_REFRESH_SECONDS", "20"))


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    os.replace(tmp, path)


def read_json(path: Path) -> object | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def extract_asset_ids(registry_rows: list[dict]) -> list[str]:
    asset_ids: list[str] = []
    for row in registry_rows:
        yes_asset_id = row.get("yes_asset_id")
        no_asset_id = row.get("no_asset_id")

        if yes_asset_id:
            asset_ids.append(str(yes_asset_id))
        if no_asset_id:
            asset_ids.append(str(no_asset_id))

    # dedupe but keep order
    seen = set()
    result = []
    for a in asset_ids:
        if a not in seen:
            seen.add(a)
            result.append(a)
    return result


def family_simple_path(market_family: str) -> Path:
    safe_family = market_family or "unknown"
    return OUTPUT_DIR / f"market_realtime_simple_{safe_family}.json"


def has_price_payload(row: dict) -> bool:
    return any(
        row.get(field) is not None
        for field in ("market_probability", "yes_price", "no_price")
    )


def select_preferred_market(
    rows: list[dict],
    pinned_market_id: str | None = None,
    pinned_family: str | None = None,
) -> dict | None:
    if not rows:
        return None

    priced_rows = [row for row in rows if has_price_payload(row)]
    selected_pool = priced_rows or rows

    if pinned_market_id:
        pinned_rows = [row for row in selected_pool if str(row.get("market_id")) == pinned_market_id]
        if pinned_rows:
            return sorted(pinned_rows, key=market_priority)[0]

    if pinned_family:
        family_rows = [row for row in selected_pool if row.get("market_family") == pinned_family]
        if family_rows:
            return sorted(family_rows, key=market_priority)[0]

    weather_rows = [row for row in selected_pool if is_likely_weather_market(row)]
    selected_pool = weather_rows if weather_rows else selected_pool
    return sorted(selected_pool, key=market_priority)[0]


def _parse_iso_ts(value: object) -> float | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).timestamp()


def _write_json_if_not_older(path: Path, payload: dict) -> bool:
    existing = read_json(path)
    if isinstance(existing, dict) and str(existing.get("market_id") or "") == str(payload.get("market_id") or ""):
        existing_ts = _parse_iso_ts(existing.get("updated_at"))
        incoming_ts = _parse_iso_ts(payload.get("updated_at"))
        if existing_ts is not None and incoming_ts is not None and incoming_ts < existing_ts:
            return False
    write_json(path, payload)
    return True


def select_fallback_candidates(
    initial_family_snapshots: dict[str, dict],
    current_snapshot: dict | None,
    registry_rows: list[dict],
    pinned_market_id: str | None = None,
    pinned_family: str | None = None,
) -> list[dict]:
    valid_market_ids = {
        str(row.get("market_id") or "")
        for row in registry_rows
        if row.get("market_id") is not None
    }
    valid_market_ids.update(
        str(snap.get("market_id") or "")
        for snap in initial_family_snapshots.values()
        if isinstance(snap, dict) and snap.get("market_id") is not None
    )

    candidates: list[dict] = []
    seen_ids: set[str] = set()

    def _add(row: dict | None) -> None:
        if not isinstance(row, dict):
            return
        mid = str(row.get("market_id") or "").strip()
        if not mid or mid in seen_ids:
            return
        seen_ids.add(mid)
        candidates.append(row)

    if isinstance(current_snapshot, dict):
        current_id = str(current_snapshot.get("market_id") or "").strip()
        current_family = current_snapshot.get("market_family") or "unknown"
        if (
            current_id
            and current_id in valid_market_ids
            and not (current_family == "unknown" and "unknown" not in initial_family_snapshots)
        ):
            _add(current_snapshot)

    remaining = [snap for snap in initial_family_snapshots.values() if isinstance(snap, dict)]
    if pinned_market_id:
        for row in remaining:
            if str(row.get("market_id") or "") == str(pinned_market_id):
                _add(row)
    if pinned_family:
        for row in remaining:
            if (row.get("market_family") or "unknown") == pinned_family:
                _add(row)

    family_rank = {
        "global_temperature_index": 0,
        "station_temperature": 1,
        "sea_ice_extent": 2,
        "weather_metric": 3,
        "unknown": 9,
    }
    for row in sorted(
        remaining,
        key=lambda item: (
            family_rank.get(str(item.get("market_family") or "unknown"), 9),
            market_priority(item),
        ),
    ):
        _add(row)

    return candidates


def write_family_simple_snapshots(rows: list[dict]) -> dict[str, dict]:
    selected_by_family: dict[str, dict] = {}
    grouped: dict[str, list[dict]] = {}

    for row in rows:
        family = row.get("market_family") or "unknown"
        grouped.setdefault(family, []).append(row)

    for family, family_rows in grouped.items():
        selected = select_preferred_market(
            family_rows,
            pinned_market_id=PINNED_MARKET_ID,
            pinned_family=PINNED_MARKET_FAMILY,
        )
        if selected is None:
            continue
        selected_by_family[family] = selected
        _write_json_if_not_older(family_simple_path(family), selected)

    return selected_by_family


def build_initial_simple_from_bundles(bundles: list[dict]) -> dict | None:
    if not bundles:
        return None

    selected = select_preferred_bundle(bundles)
    market = selected.get("market") or {}
    question = market.get("market_question")

    return {
        "market_id": market.get("market_id"),
        "market_question": question,
        "location_name": extract_location_name(question),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "favored_side": None,
        "market_probability": None,
        "market_family": classify_market_family(question),
        "market_band": derive_market_band_spec(question, None).band,
        "market_band_scheme": derive_market_band_spec(question, None).scheme,
        "yes_price": None,
        "no_price": None,
    }


def build_initial_family_snapshots(bundles: list[dict]) -> dict[str, dict]:
    snapshots: dict[str, dict] = {}
    grouped: dict[str, list[dict]] = {}

    for bundle in bundles:
        market = bundle.get("market") or {}
        question = market.get("market_question")
        family = classify_market_family(question)
        grouped.setdefault(family, []).append(bundle)

    for family, family_bundles in grouped.items():
        selected = select_preferred_bundle(family_bundles)
        market = selected.get("market") or {}
        question = market.get("market_question")
        snapshots[family] = {
            "market_id": market.get("market_id"),
            "market_question": question,
            "location_name": extract_location_name(question),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "favored_side": None,
            "market_probability": None,
            "market_family": classify_market_family(question),
            "market_band": derive_market_band_spec(question, None).band,
            "market_band_scheme": derive_market_band_spec(question, None).scheme,
            "yes_price": None,
            "no_price": None,
        }

    return snapshots


def load_existing_simple_snapshots(output_dir: Path) -> list[dict]:
    snapshots: list[dict] = []
    for path in sorted(output_dir.glob("market_realtime_simple*.json")):
        payload = read_json(path)
        if isinstance(payload, dict):
            snapshots.append(payload)
    return snapshots


def select_startup_simple_snapshot(
    initial_family_snapshots: dict[str, dict],
    output_dir: Path,
    pinned_market_id: str | None = None,
    pinned_family: str | None = None,
) -> dict | None:
    startup_candidates = list(initial_family_snapshots.values())
    startup_candidates.extend(load_existing_simple_snapshots(output_dir))
    selected = select_preferred_market(
        startup_candidates,
        pinned_market_id=pinned_market_id,
        pinned_family=pinned_family,
    )
    if selected is not None and has_price_payload(selected):
        return selected
    return None


def select_preferred_bundle(bundles: list[dict]) -> dict:
    def sort_key(bundle: dict) -> tuple[float, int]:
        market = bundle.get("market") or {}
        question = market.get("market_question")
        updated_at = market.get("updated_at") or bundle.get("price_state", {}).get("observed_at") or ""
        try:
            updated_at_ts = datetime.fromisoformat(updated_at.replace("Z", "+00:00")).timestamp() if updated_at else 0.0
        except ValueError:
            updated_at_ts = 0.0
        family = classify_market_family(question)
        family_priority = {
            "global_temperature_index": 0,
            "station_temperature": 1,
            "sea_ice_extent": 2,
            "weather_metric": 3,
            "unknown": 9,
        }.get(family, 9)
        return -updated_at_ts, family_priority

    return sorted(bundles, key=sort_key)[0]


def build_market_lookup(registry_rows: list[dict]) -> dict[str, dict]:
    """
    Build asset_id -> market info lookup.
    """
    lookup: dict[str, dict] = {}

    for row in registry_rows:
        yes_asset_id = row.get("yes_asset_id")
        no_asset_id = row.get("no_asset_id")

        if yes_asset_id:
            lookup[str(yes_asset_id)] = {
                "market_id": row.get("market_id"),
                "market_question": row.get("market_question"),
                "event_title": row.get("event_title"),
                "side": "yes",
            }

        if no_asset_id:
            lookup[str(no_asset_id)] = {
                "market_id": row.get("market_id"),
                "market_question": row.get("market_question"),
                "event_title": row.get("event_title"),
                "side": "no",
            }

    return lookup


def extract_location_name(question: str | None) -> str:
    if not question:
        return "UNKNOWN"

    lower = question.lower()
    if " in " in lower:
        start = lower.index(" in ") + 4
        tail = question[start:]
        tail_lower = tail.lower()
        stop_tokens = (" be ", " reach ", " exceed ", " drop ", " fall ", " rise ", " on ", " before ", "?")
        end = len(tail)
        for token in stop_tokens:
            idx = tail_lower.find(token)
            if idx != -1 and idx < end:
                end = idx
        candidate = tail[:end].strip(" ,.?")
        if candidate:
            return candidate

    return "UNKNOWN"


def classify_market_family(question: str | None) -> str:
    q = (question or "").lower()

    if "hottest year" in q or "rank among the hottest years" in q:
        return "global_temperature_index"
    if "sea ice" in q and "extent" in q:
        return "sea_ice_extent"
    if any(keyword in q for keyword in ("temperature", "highest temperature", "lowest temperature")):
        return "station_temperature"
    if any(keyword in q for keyword in ("precipitation", "rainfall", "snowfall", "wind", "humidity")):
        return "weather_metric"
    return "unknown"


def market_priority(row: dict) -> tuple[int, float, int]:
    updated_at = str(row.get("updated_at") or "")
    try:
        updated_at_ts = datetime.fromisoformat(updated_at.replace("Z", "+00:00")).timestamp() if updated_at else 0.0
    except ValueError:
        updated_at_ts = 0.0
    family = row.get("market_family") or "unknown"
    family_priority = {
        "global_temperature_index": 0,
        "station_temperature": 1,
        "sea_ice_extent": 2,
        "weather_metric": 3,
        "unknown": 9,
    }
    price_priority = 0 if has_price_payload(row) else 1
    return price_priority, -updated_at_ts, family_priority.get(family, 9)


def aggregate_market_simple(
    reducer_snapshot: list[dict],
    asset_lookup: dict[str, dict],
) -> list[dict]:
    """
    Convert asset-level state into market-level simplified state.

    Logic:
    - group yes/no assets by market_id
    - use last_trade_price if available, otherwise midpoint(best_bid, best_ask)
    - favored side = higher current price
    - market_probability = favored side price
    - market_band = derived placeholder band from probability
    """
    grouped: dict[str, dict] = {}

    for asset_state in reducer_snapshot:
        asset_id = str(asset_state.get("asset_id"))
        meta = asset_lookup.get(asset_id)
        if meta is None:
            continue

        market_id = str(meta["market_id"])
        market_question = meta["market_question"]
        side = meta["side"]

        current_price = asset_state.get("last_trade_price")
        if current_price is None:
            best_bid = asset_state.get("best_bid")
            best_ask = asset_state.get("best_ask")
            if best_bid is not None and best_ask is not None:
                try:
                    current_price = (float(best_bid) + float(best_ask)) / 2
                except Exception:
                    current_price = None

        grouped.setdefault(
            market_id,
            {
                "market_id": market_id,
                "market_question": market_question,
                "location_name": extract_location_name(market_question),
                "updated_at": asset_state.get("updated_at"),
                "yes_price": None,
                "no_price": None,
            },
        )

        if side == "yes":
            grouped[market_id]["yes_price"] = current_price
        elif side == "no":
            grouped[market_id]["no_price"] = current_price

        grouped[market_id]["updated_at"] = asset_state.get("updated_at")

    simplified: list[dict] = []

    for market_id, row in grouped.items():
        yes_raw = row.get("yes_price")
        no_raw = row.get("no_price")
        try:
            yes_price = float(yes_raw) if yes_raw not in (None, "") else None
        except (TypeError, ValueError):
            yes_price = None
        try:
            no_price = float(no_raw) if no_raw not in (None, "") else None
        except (TypeError, ValueError):
            no_price = None

        favored_side = None
        market_probability = None

        if yes_price is not None and no_price is not None:
            if yes_price >= no_price:
                favored_side = "yes"
                market_probability = yes_price
            else:
                favored_side = "no"
                market_probability = no_price
        elif yes_price is not None:
            favored_side = "yes"
            market_probability = yes_price
        elif no_price is not None:
            favored_side = "no"
            market_probability = no_price

        spec = derive_market_band_spec(row.get("market_question"), market_probability)

        simplified.append(
            {
                "market_id": row["market_id"],
                "market_question": row["market_question"],
                "location_name": row["location_name"],
                "updated_at": row["updated_at"],
                "favored_side": favored_side,
                "market_probability": market_probability,
                "market_family": classify_market_family(row.get("market_question")),
                "market_band": spec.band,
                "market_band_scheme": spec.scheme,
                "market_band_label": spec.label,
                "market_band_lower": spec.lower_threshold,
                "market_band_upper": spec.upper_threshold,
                "market_band_unit": spec.unit,
                "yes_price": yes_price,
                "no_price": no_price,
            }
        )

    return simplified


def is_likely_weather_market(row: dict) -> bool:
    question = (row.get("market_question") or "").lower()
    location_name = row.get("location_name") or "UNKNOWN"

    if location_name == "UNKNOWN":
        return False

    keywords = [
        "temperature",
        "weather",
        "rain",
        "snow",
        "wind",
        "hurricane",
        "storm",
    ]
    return any(keyword in question for keyword in keywords)


async def discover_weather_registry() -> tuple[list[dict], list[dict]]:
    gamma = GammaClient()
    weather_filter = WeatherFilter()
    registry_builder = RealtimeRegistry()
    snapshot_builder = MarketSnapshotBuilder()

    events: list[dict] = []
    seen_event_ids: set[str] = set()

    def _extend_unique(batch: list[dict]) -> None:
        for ev in batch:
            ev_id = str(ev.get("id") or "")
            if ev_id and ev_id in seen_event_ids:
                continue
            if ev_id:
                seen_event_ids.add(ev_id)
            events.append(ev)

    try:
        # Weather-tagged active markets (captures live daily Shanghai/HK/NYC station temperature markets)
        for order_field in ("volume24hr", "id"):
            try:
                tagged = gamma.fetch_active_events_sync(
                    limit=50,
                    offset=0,
                    tag_slug="weather",
                    order=order_field,
                    ascending=False,
                )
                if isinstance(tagged, list):
                    _extend_unique(tagged)
            except Exception as tag_exc:
                print(f"[discovery] weather-tag ({order_field}) warn: {tag_exc}")

        for offset in range(0, DISCOVERY_MAX_OFFSET, DISCOVERY_PAGE_SIZE):
            page = gamma.fetch_active_events_sync(limit=DISCOVERY_PAGE_SIZE, offset=offset)
            if not page:
                break
            _extend_unique(page)
    except Exception as exc:
        if not USE_DISCOVERY_CACHE_FALLBACK:
            raise
        cached_registry = read_json(REGISTRY_PATH)
        cached_bundles = read_json(WEATHER_BUNDLES_PATH)
        if isinstance(cached_registry, list) and isinstance(cached_bundles, list):
            print(f"[discovery] Gamma failed; using cache fallback: {exc}")
            return cached_registry, cached_bundles
        raise RuntimeError(
            "Gamma discovery failed and no cached discovery files were available"
        ) from exc

    weather_events = [event for event in events if weather_filter.is_weather_event(event)]
    registry_rows = registry_builder.build_asset_registry(weather_events)
    bundles = [snapshot_builder.build_from_event(event).model_dump() for event in weather_events]

    write_json(REGISTRY_PATH, registry_rows)
    write_json(WEATHER_BUNDLES_PATH, bundles)

    return registry_rows, bundles


async def run_market_stream(asset_ids: list[str], asset_lookup: dict[str, dict]) -> None:
    reducer = MarketStateReducer()

    async def on_event(event: dict) -> None:
        await reducer.on_event(event)

        reducer_snapshot = reducer.snapshot()

        snapshot_payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "asset_count": len(reducer.state_by_asset),
            "states": reducer_snapshot,
        }
        write_json(SNAPSHOT_PATH, snapshot_payload)

        simplified = aggregate_market_simple(
            reducer_snapshot=reducer_snapshot,
            asset_lookup=asset_lookup,
        )

        if simplified:
            write_family_simple_snapshots(simplified)
            selected = select_preferred_market(
                simplified,
                pinned_market_id=PINNED_MARKET_ID,
                pinned_family=PINNED_MARKET_FAMILY,
            )
            if selected is None:
                return
            _write_json_if_not_older(SIMPLE_PATH, selected)

    stream = PolymarketMarketStream(asset_ids=asset_ids)
    await stream.run(on_event)


def _snapshot_age_seconds(path: Path) -> float | None:
    payload = read_json(path)
    if not isinstance(payload, dict):
        return None
    updated_at = payload.get("updated_at")
    if not updated_at or not isinstance(updated_at, str):
        return None
    try:
        parsed = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max((datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds(), 0.0)


def _is_market_closed(market_payload: dict) -> bool:
    closed = market_payload.get("closed")
    if isinstance(closed, bool):
        return closed
    if isinstance(closed, str):
        return closed.strip().lower() == "true"
    return bool(closed)


def _fetch_gamma_market_snapshot(base_row: dict) -> dict | None:
    market_id = str(base_row.get("market_id") or "").strip()
    if not market_id:
        return None
    url = f"https://gamma-api.polymarket.com/markets/{market_id}"
    with httpx.Client(timeout=15) as client:
        resp = client.get(url)
        resp.raise_for_status()
        market_payload = resp.json()
    if not isinstance(market_payload, dict):
        return None
    if _is_market_closed(market_payload):
        return None

    outcome_prices_raw = market_payload.get("outcomePrices")
    if isinstance(outcome_prices_raw, str):
        try:
            outcome_prices = json.loads(outcome_prices_raw)
        except json.JSONDecodeError:
            outcome_prices = []
    elif isinstance(outcome_prices_raw, list):
        outcome_prices = outcome_prices_raw
    else:
        outcome_prices = []

    yes_price: float | None = None
    no_price: float | None = None
    try:
        if len(outcome_prices) >= 1 and outcome_prices[0] not in (None, ""):
            yes_price = float(outcome_prices[0])
        if len(outcome_prices) >= 2 and outcome_prices[1] not in (None, ""):
            no_price = float(outcome_prices[1])
    except (TypeError, ValueError):
        yes_price = None
        no_price = None

    favored_side = None
    market_probability = None
    if yes_price is not None and no_price is not None:
        if yes_price >= no_price:
            favored_side = "yes"
            market_probability = yes_price
        else:
            favored_side = "no"
            market_probability = no_price
    elif yes_price is not None:
        favored_side = "yes"
        market_probability = yes_price
    elif no_price is not None:
        favored_side = "no"
        market_probability = no_price

    question = market_payload.get("question") or base_row.get("market_question")
    family = classify_market_family(question)
    spec = derive_market_band_spec(question, market_probability)
    return {
        "market_id": market_id,
        "market_question": question,
        "location_name": extract_location_name(question),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "favored_side": favored_side,
        "market_probability": market_probability,
        "market_family": family,
        "market_band": spec.band,
        "market_band_scheme": spec.scheme,
        "market_band_label": spec.label,
        "market_band_lower": spec.lower_threshold,
        "market_band_upper": spec.upper_threshold,
        "market_band_unit": spec.unit,
        "yes_price": yes_price,
        "no_price": no_price,
    }


async def _fetch_first_open_gamma_snapshot(
    candidates: list[dict],
    *,
    log_prefix: str = "[gamma-fallback]",
) -> dict | None:
    for candidate in candidates:
        market_id = candidate.get("market_id")
        try:
            fetched = await asyncio.to_thread(_fetch_gamma_market_snapshot, candidate)
        except Exception as exc:
            print(f"{log_prefix} market_id={market_id} fetch warn: {exc}")
            continue
        if fetched is not None and has_price_payload(fetched):
            return fetched
    return None


async def gamma_fallback_loop(
    initial_family_snapshots: dict[str, dict],
    registry_rows: list[dict] | None = None,
    interval_seconds: int = GAMMA_FALLBACK_REFRESH_SECONDS,
) -> None:
    if interval_seconds <= 0:
        return
    rows = registry_rows or []
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            age = _snapshot_age_seconds(SIMPLE_PATH)
            current = read_json(SIMPLE_PATH)
            is_stale_unknown = (
                isinstance(current, dict)
                and (current.get("market_family") or "unknown") == "unknown"
                and "unknown" not in initial_family_snapshots
            )
            if age is not None and age < interval_seconds and not is_stale_unknown:
                continue

            candidates = select_fallback_candidates(
                initial_family_snapshots=initial_family_snapshots,
                current_snapshot=current if isinstance(current, dict) else None,
                registry_rows=rows,
                pinned_market_id=PINNED_MARKET_ID,
                pinned_family=PINNED_MARKET_FAMILY,
            )
            refreshed = await _fetch_first_open_gamma_snapshot(candidates)
            if refreshed is not None:
                _write_json_if_not_older(family_simple_path(refreshed["market_family"]), refreshed)
                _write_json_if_not_older(SIMPLE_PATH, refreshed)
                print(
                    f"[gamma-fallback] refreshed market_id={refreshed['market_id']} "
                    f"family={refreshed['market_family']} prob={refreshed['market_probability']}"
                )

            # Also keep station_temperature family snapshot priced & fresh when available
            station_path = family_simple_path("station_temperature")
            station_cur = read_json(station_path)
            station_needs_refresh = (
                not isinstance(station_cur, dict)
                or not has_price_payload(station_cur)
                or (_snapshot_age_seconds(station_path) or 9999) >= max(interval_seconds * 3, 60)
            )
            if station_needs_refresh:
                station_candidates = [
                    c
                    for c in select_fallback_candidates(
                        initial_family_snapshots=initial_family_snapshots,
                        current_snapshot=station_cur if isinstance(station_cur, dict) else None,
                        registry_rows=rows,
                        pinned_family="station_temperature",
                    )[:6]
                    if c.get("market_family") == "station_temperature"
                ]
                fetched_st = await _fetch_first_open_gamma_snapshot(
                    station_candidates,
                    log_prefix="[gamma-fallback:station_temperature]",
                )
                if fetched_st is not None:
                    _write_json_if_not_older(station_path, fetched_st)
                    print(
                        f"[gamma-fallback] refreshed station_temperature "
                        f"market_id={fetched_st['market_id']} prob={fetched_st['market_probability']}"
                    )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[gamma-fallback] warn: {exc}")


async def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    registry_rows, bundles = await discover_weather_registry()

    print("=" * 80)
    print("DISCOVERY COMPLETE")
    print(f"Weather events bundled : {len(bundles)}")
    print(f"Registry rows          : {len(registry_rows)}")
    print(f"Registry output        : {REGISTRY_PATH}")
    print(f"Bundle output          : {WEATHER_BUNDLES_PATH}")
    print("=" * 80)

    initial_family_snapshots = build_initial_family_snapshots(bundles)
    unknown_path = family_simple_path("unknown")
    if "unknown" not in initial_family_snapshots and unknown_path.exists():
        unknown_path.unlink()
        print(f"[cleanup] removed stale {unknown_path.name}")

    if initial_family_snapshots:
        for family, snapshot in initial_family_snapshots.items():
            existing_family_snapshot = read_json(family_simple_path(family))
            if isinstance(existing_family_snapshot, dict) and has_price_payload(existing_family_snapshot):
                selected_family_snapshot = existing_family_snapshot
            else:
                selected_family_snapshot = snapshot
            if selected_family_snapshot is not None:
                write_json(family_simple_path(family), selected_family_snapshot)

        initial_simple = select_startup_simple_snapshot(
            initial_family_snapshots=initial_family_snapshots,
            output_dir=OUTPUT_DIR,
            pinned_market_id=PINNED_MARKET_ID,
            pinned_family=PINNED_MARKET_FAMILY,
        )
        if (
            initial_simple is None
            or (
                (initial_simple.get("market_family") or "unknown") == "unknown"
                and "unknown" not in initial_family_snapshots
            )
        ):
            candidates = select_fallback_candidates(
                initial_family_snapshots=initial_family_snapshots,
                current_snapshot=None,
                registry_rows=registry_rows,
                pinned_market_id=PINNED_MARKET_ID,
                pinned_family=PINNED_MARKET_FAMILY,
            )
            for candidate in candidates:
                try:
                    fetched = await asyncio.to_thread(_fetch_gamma_market_snapshot, candidate)
                    if fetched is not None and has_price_payload(fetched):
                        initial_simple = fetched
                        write_json(family_simple_path(fetched["market_family"]), fetched)
                        break
                except Exception as exc:
                    print(f"[startup] gamma market price fetch warn: {exc}")
        if initial_simple is not None:
            write_json(SIMPLE_PATH, initial_simple)

    asset_ids = extract_asset_ids(registry_rows)
    asset_lookup = build_market_lookup(registry_rows)

    if not asset_ids:
        raise RuntimeError("No asset_ids found for weather markets")

    print("STARTING MARKET STREAM")
    print(f"Subscribed asset_ids : {len(asset_ids)}")
    print(f"Full snapshot output : {SNAPSHOT_PATH}")
    print(f"Simple state output  : {SIMPLE_PATH}")
    print(f"Gamma fallback (s)   : {GAMMA_FALLBACK_REFRESH_SECONDS}")
    print("=" * 80)

    await asyncio.gather(
        run_market_stream(asset_ids, asset_lookup),
        gamma_fallback_loop(initial_family_snapshots, registry_rows, GAMMA_FALLBACK_REFRESH_SECONDS),
    )


if __name__ == "__main__":
    asyncio.run(main())
