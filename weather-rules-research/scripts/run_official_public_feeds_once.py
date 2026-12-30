from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from weather_rules_research.climate_index import NasaGissTemperatureFetcher
from weather_rules_research.official_obs import MetarStationFetcher
from weather_rules_research.sea_ice import NsidcSeaIceFetcher
from weather_rules_research.settings import (
    GLOBAL_TEMPERATURE_INDEX_JSON,
    SEA_ICE_EXTENT_JSON,
    WORKSPACE_ROOT,
)

DEFAULT_ZSPD_METAR_JSON = Path(
    os.getenv(
        "ZSPD_METAR_SNAPSHOT_JSON",
        str(
            WORKSPACE_ROOT
            / "weather-dashboard"
            / "data"
            / "outputs"
            / "wunderground_shanghai_snapshot.json"
        ),
    )
)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f"{path.suffix}.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(path)


async def run_once(*, strict: bool = False) -> tuple[dict[str, Any], int]:
    results: dict[str, Any] = {}
    ok_count = 0
    fail_count = 0

    try:
        giss_snapshot = await NasaGissTemperatureFetcher().fetch_snapshot()
        _write_json(GLOBAL_TEMPERATURE_INDEX_JSON, giss_snapshot)
        results["global_temperature_index"] = {
            "status": "ok",
            "output_path": str(GLOBAL_TEMPERATURE_INDEX_JSON),
            "source": giss_snapshot.get("source"),
            "year": giss_snapshot.get("year"),
            "data_as_of": giss_snapshot.get("data_as_of"),
            "ytd_anomaly_c": giss_snapshot.get("ytd_anomaly_c"),
            "ordinal_rank": giss_snapshot.get("ordinal_rank"),
            "band": giss_snapshot.get("band"),
        }
        ok_count += 1
    except Exception as exc:
        results["global_temperature_index"] = {
            "status": "error",
            "output_path": str(GLOBAL_TEMPERATURE_INDEX_JSON),
            "error": str(exc),
        }
        fail_count += 1

    try:
        nsidc_snapshot = await NsidcSeaIceFetcher().fetch_snapshot()
        _write_json(SEA_ICE_EXTENT_JSON, nsidc_snapshot)
        results["sea_ice_extent"] = {
            "status": "ok",
            "output_path": str(SEA_ICE_EXTENT_JSON),
            "source": nsidc_snapshot.get("source"),
            "season_year": nsidc_snapshot.get("season_year"),
            "minimum_extent": nsidc_snapshot.get("minimum_extent"),
            "minimum_date": nsidc_snapshot.get("minimum_date"),
            "latest_extent": nsidc_snapshot.get("latest_extent"),
            "latest_date": nsidc_snapshot.get("latest_date"),
        }
        ok_count += 1
    except Exception as exc:
        results["sea_ice_extent"] = {
            "status": "error",
            "output_path": str(SEA_ICE_EXTENT_JSON),
            "error": str(exc),
        }
        fail_count += 1

    try:
        metar_snapshot = await MetarStationFetcher().fetch_snapshot()
        _write_json(DEFAULT_ZSPD_METAR_JSON, metar_snapshot)
        results["zspd_metar"] = {
            "status": "ok",
            "output_path": str(DEFAULT_ZSPD_METAR_JSON),
            "source": metar_snapshot.get("source"),
            "observed_at": metar_snapshot.get("observed_at"),
            "observed_temp_c": metar_snapshot.get("observed_temp_c"),
            "observed_temp_min_24h_c": metar_snapshot.get("observed_temp_min_24h_c"),
            "observed_temp_max_24h_c": metar_snapshot.get("observed_temp_max_24h_c"),
            "observation_count_24h": metar_snapshot.get("observation_count_24h"),
        }
        ok_count += 1
    except Exception as exc:
        results["zspd_metar"] = {
            "status": "error",
            "output_path": str(DEFAULT_ZSPD_METAR_JSON),
            "error": str(exc),
        }
        fail_count += 1

    if strict and fail_count > 0:
        return results, 1
    if ok_count == 0:
        return results, 1
    return results, 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch live official public weather/climate feeds.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if any feed fails instead of only when all feeds fail.",
    )
    args = parser.parse_args()
    results, code = asyncio.run(run_once(strict=args.strict))
    print(json.dumps(results, indent=2, ensure_ascii=False))
    if code != 0:
        raise SystemExit(code)


if __name__ == "__main__":
    main()
