from __future__ import annotations

import json
from datetime import datetime, timezone

from weather_rules_research.climate_index import parse_gistemp_csv
from weather_rules_research.official_obs import build_metar_station_snapshot
from weather_rules_research.outputs.official_label_store import OfficialLabelStoreBuilder
from weather_rules_research.sea_ice import parse_nsidc_daily_csv


def test_parse_gistemp_csv_computes_apples_to_apples_ytd_rank() -> None:
    sample_csv = "\n".join(
        [
            "Land-Ocean: Global Means",
            "Year,Jan,Feb,Mar,Apr,May,Jun,Jul,Aug,Sep,Oct,Nov,Dec,J-D,D-N,DJF,MAM,JJA,SON",
            "2023,0.90,0.95,1.10,1.00,0.95,1.05,1.15,1.20,1.40,1.35,1.38,1.35,1.15,1.10,0.90,1.02,1.13,1.38",
            "2024,1.25,1.40,1.35,1.30,1.15,1.22,1.20,1.28,1.20,1.30,1.28,1.26,1.27,1.28,1.30,1.27,1.23,1.26",
            "2025,1.30,1.22,1.31,1.20,1.08,1.05,1.01,1.15,1.21,1.17,1.19,1.05,1.16,1.18,1.26,1.20,1.07,1.19",
            "2026,1.10,1.25,1.32,1.18,1.14,1.19,1.26,1.45,1.40,1.55,1.72,***,***,1.30,1.13,1.21,1.30,1.56",
        ]
    )
    fetched = datetime(2026, 12, 29, 3, 25, tzinfo=timezone.utc)
    snapshot = parse_gistemp_csv(sample_csv, fetched_at=fetched)

    assert snapshot["source"] == "nasa_giss.gistemp_v4"
    assert snapshot["year"] == 2026
    assert snapshot["data_as_of"] == "2026-11"
    assert snapshot["months_included"] == [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
    ]
    assert snapshot["ordinal_rank"] == 1
    assert snapshot["band"] == "top_1"
    assert snapshot["timestamp"] == fetched.isoformat()
    assert snapshot["updated_at"] == fetched.isoformat()
    assert snapshot["fetched_at"] == fetched.isoformat()
    assert snapshot["top_years"][0]["year"] == 2026
    assert snapshot["top_years"][1]["year"] == 2024


def test_parse_nsidc_daily_csv_skips_headers_and_finds_min_and_latest() -> None:
    sample_csv = "\n".join(
        [
            "Year, Month, Day,     Extent,    Missing, Source Data",
            "YYYY,    MM,  DD, 10^6 sq km, 10^6 sq km, Source data product web sites: http://nsidc.org",
            "2025,    09,  15,      4.200,      0.000, ['prev']",
            "2026,    12,  27,     11.896,      0.000, ['latest']",
            "2026,    09,  12,      4.574,      0.000, ['min']",
            "2026,    01,  05,     13.100,      0.000, ['winter']",
        ]
    )
    fetched = datetime(2026, 12, 29, 3, 25, tzinfo=timezone.utc)
    snapshot = parse_nsidc_daily_csv(sample_csv, fetched_at=fetched)

    assert snapshot["source"] == "nsidc.sea_ice_index_v4"
    assert snapshot["season_year"] == 2026
    assert snapshot["minimum_extent"] == 4.574
    assert snapshot["minimum_date"] == "2026-09-12"
    assert snapshot["latest_extent"] == 11.896
    assert snapshot["latest_date"] == "2026-12-27"
    assert snapshot["data_as_of"] == "2026-12-27"
    assert snapshot["observation_count"] == 3
    assert snapshot["unit"] == "million_sq_km"
    assert snapshot["timestamp"] == fetched.isoformat()


def test_build_metar_station_snapshot_sorts_rows_merges_forecast_and_has_no_secret() -> None:
    metar_rows = [
        {
            "icaoId": "ZSPD",
            "reportTime": "2026-12-29T01:00:00.000Z",
            "temp": 6,
            "rawOb": "METAR ZSPD 290100Z",
        },
        {
            "icaoId": "ZSPD",
            "reportTime": "2026-12-29T03:00:00.000Z",
            "temp": 10,
            "rawOb": "METAR ZSPD 290300Z",
        },
        {
            "icaoId": "ZSPD",
            "obsTime": 1798498800,  # 2026-12-28T23:00:00+00:00
            "temp": 1,
            "rawOb": "METAR ZSPD 282300Z",
        },
    ]
    forecast_payload = {
        "daily": {
            "time": ["2026-12-29", "2026-12-30"],
            "temperature_2m_max": [11.4, 9.2],
            "temperature_2m_min": [2.3, 1.1],
        }
    }
    fetched = datetime(2026, 12, 29, 3, 25, tzinfo=timezone.utc)
    snapshot = build_metar_station_snapshot(
        metar_rows,
        forecast_payload=forecast_payload,
        fetched_at=fetched,
    )

    assert snapshot["source"] == "noaa_aviationweather_metar"
    assert snapshot["observed_at"] == "2026-12-29T03:00:00+00:00"
    assert snapshot["observed_valid_time"] == "2026-12-29T11:00:00+08:00"
    assert snapshot["observed_temp_c"] == 10.0
    assert snapshot["observed_temp_max_24h_c"] == 10.0
    assert snapshot["observed_temp_min_24h_c"] == 1.0
    assert snapshot["observation_count_24h"] == 3
    assert snapshot["forecast_target_date"] == "2026-12-29"
    assert snapshot["forecast_temp_max_c"] == 11.4
    assert snapshot["forecast_temp_min_c"] == 2.3
    assert snapshot["forecast_source"] == "open_meteo"
    assert "apiKey" not in json.dumps(snapshot)

    no_fc = build_metar_station_snapshot(metar_rows, forecast_payload=None, fetched_at=fetched)
    assert no_fc["forecast_source"] is None
    assert no_fc["forecast_target_date"] is None
    assert no_fc["observed_temp_c"] == 10.0


def test_official_label_store_deduplicates_by_data_as_of_and_updates_timestamp(tmp_path) -> None:
    builder = OfficialLabelStoreBuilder()
    out = tmp_path / "official_history.jsonl"

    _, appended_1 = builder.append_history_jsonl(
        [
            {
                "market_id": "678687",
                "target_date": "2026",
                "variable_name": "global_temperature_index",
                "resolved_band": "top_1",
                "official_value": 1.0,
                "data_as_of": "2026-11",
                "source_timestamp": "2026-12-29T03:00:00+00:00",
                "updated_at": "2026-12-29T03:00:00+00:00",
            }
        ],
        out,
    )
    _, appended_2 = builder.append_history_jsonl(
        [
            {
                "market_id": "678687",
                "target_date": "2026",
                "variable_name": "global_temperature_index",
                "resolved_band": "top_1",
                "official_value": 1.0,
                "data_as_of": "2026-11",
                "source_timestamp": "2026-12-29T03:30:00+00:00",
                "updated_at": "2026-12-29T03:30:00+00:00",
            }
        ],
        out,
    )

    loaded = builder.load_history_jsonl(out)
    assert appended_1 == 1
    assert appended_2 == 0
    assert len(loaded) == 1
    assert loaded[0]["updated_at"] == "2026-12-29T03:30:00+00:00"
    assert loaded[0]["source_timestamp"] == "2026-12-29T03:30:00+00:00"
