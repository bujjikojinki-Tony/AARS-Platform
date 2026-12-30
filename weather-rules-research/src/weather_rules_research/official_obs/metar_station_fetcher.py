from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

AVIATION_WEATHER_METAR_URL = "https://aviationweather.gov/api/data/metar"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_ZSPD_HISTORY_URL = "https://www.wunderground.com/history/weekly/cn/shanghai/ZSPD"
SHANGHAI_TZ = timezone(timedelta(hours=8))


def _parse_obs_datetime(row: dict[str, Any]) -> datetime | None:
    report_time = row.get("reportTime")
    if isinstance(report_time, str) and report_time.strip():
        candidate = report_time.strip()
        if candidate.endswith("Z"):
            candidate = f"{candidate[:-1]}+00:00"
        try:
            parsed = datetime.fromisoformat(candidate)
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            pass

    obs_time = row.get("obsTime")
    if obs_time is not None and not isinstance(obs_time, bool):
        try:
            return datetime.fromtimestamp(float(obs_time), tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            pass
    return None


def _to_finite_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def build_metar_station_snapshot(
    metar_rows: list[dict[str, Any]],
    *,
    forecast_payload: dict[str, Any] | None = None,
    station_code: str = "ZSPD",
    station_name: str = "Shanghai Pudong Intl Airport Station",
    history_url: str = DEFAULT_ZSPD_HISTORY_URL,
    fetched_at: datetime | None = None,
) -> dict[str, Any]:
    parsed_rows: list[tuple[datetime, dict[str, Any]]] = []
    for row in metar_rows:
        if not isinstance(row, dict):
            continue
        obs_dt = _parse_obs_datetime(row)
        if obs_dt is None:
            continue
        parsed_rows.append((obs_dt, row))

    if not parsed_rows:
        raise ValueError(f"No valid METAR observation rows available for station {station_code}")

    parsed_rows.sort(key=lambda item: item[0], reverse=True)
    latest_dt, latest_row = parsed_rows[0]

    temps = [
        val
        for _, row in parsed_rows
        if (val := _to_finite_float(row.get("temp"))) is not None
    ]
    latest_temp = _to_finite_float(latest_row.get("temp"))
    observed_temp_c = round(latest_temp, 1) if latest_temp is not None else None
    observed_temp_max_24h_c = round(max(temps), 1) if temps else None
    observed_temp_min_24h_c = round(min(temps), 1) if temps else None

    observed_at = latest_dt.astimezone(timezone.utc).isoformat()
    observed_valid_time = latest_dt.astimezone(SHANGHAI_TZ).isoformat()
    local_date = latest_dt.astimezone(SHANGHAI_TZ).date().isoformat()

    forecast_target_date: str | None = None
    forecast_temp_max_c: float | None = None
    forecast_temp_min_c: float | None = None
    forecast_narrative: str | None = None

    daily = forecast_payload.get("daily") if isinstance(forecast_payload, dict) else None
    if isinstance(daily, dict):
        times = daily.get("time") or []
        max_list = daily.get("temperature_2m_max") or []
        min_list = daily.get("temperature_2m_min") or []
        if isinstance(times, list) and times:
            idx = times.index(local_date) if local_date in times else 0
            forecast_target_date = str(times[idx])
            tmax = _to_finite_float(max_list[idx]) if idx < len(max_list) else None
            tmin = _to_finite_float(min_list[idx]) if idx < len(min_list) else None
            forecast_temp_max_c = round(tmax, 1) if tmax is not None else None
            forecast_temp_min_c = round(tmin, 1) if tmin is not None else None
            if forecast_temp_min_c is not None and forecast_temp_max_c is not None:
                forecast_narrative = (
                    f"Open-Meteo {station_code} daily forecast: "
                    f"{forecast_temp_min_c:.1f} C to {forecast_temp_max_c:.1f} C"
                )

    ts = (fetched_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    return {
        "history_url": history_url,
        "source": "noaa_aviationweather_metar",
        "source_mode": f"NOAA Aviation Weather METAR ({station_code})",
        "source_url": f"{AVIATION_WEATHER_METAR_URL}?ids={station_code}&hours=24&format=json",
        "forecast_source": "open_meteo" if forecast_target_date else None,
        "station_name": station_name,
        "station_code": station_code,
        "observed_at": observed_at,
        "observed_valid_time": observed_valid_time,
        "observed_temp_c": observed_temp_c,
        "observed_temp_max_24h_c": observed_temp_max_24h_c,
        "observed_temp_min_24h_c": observed_temp_min_24h_c,
        "observation_count_24h": len(parsed_rows),
        "raw_metar": latest_row.get("rawOb"),
        "forecast_target_date": forecast_target_date,
        "forecast_temp_max_c": forecast_temp_max_c,
        "forecast_temp_min_c": forecast_temp_min_c,
        "forecast_narrative": forecast_narrative,
        "fetched_at": ts,
        "updated_at": ts,
    }


class MetarStationFetcher:
    def __init__(
        self,
        metar_url: str = AVIATION_WEATHER_METAR_URL,
        forecast_url: str = OPEN_METEO_FORECAST_URL,
        timeout: float = 30.0,
        user_agent: str = "weather-rules-research/0.1",
    ) -> None:
        self.metar_url = metar_url
        self.forecast_url = forecast_url
        self.timeout = timeout
        self.user_agent = user_agent

    async def fetch_snapshot(
        self,
        *,
        station_code: str = "ZSPD",
        hours: int = 24,
        latitude: float = 31.146,
        longitude: float = 121.8,
        include_forecast: bool = True,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(
            timeout=self.timeout,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        ) as client:
            resp = await client.get(
                self.metar_url,
                params={"ids": station_code, "hours": hours, "format": "json"},
            )
            resp.raise_for_status()
            metar_rows = resp.json()
            if not isinstance(metar_rows, list):
                raise ValueError("NOAA Aviation Weather METAR response is not a list")

            forecast_payload: dict[str, Any] | None = None
            if include_forecast:
                try:
                    fc_resp = await client.get(
                        self.forecast_url,
                        params={
                            "latitude": latitude,
                            "longitude": longitude,
                            "daily": "temperature_2m_max,temperature_2m_min",
                            "timezone": "Asia/Shanghai",
                            "forecast_days": 5,
                        },
                    )
                    fc_resp.raise_for_status()
                    parsed_fc = fc_resp.json()
                    if isinstance(parsed_fc, dict):
                        forecast_payload = parsed_fc
                except Exception:
                    forecast_payload = None

        snapshot = build_metar_station_snapshot(
            metar_rows,
            forecast_payload=forecast_payload,
            station_code=station_code,
        )
        snapshot["source_url"] = str(resp.url)
        return snapshot
