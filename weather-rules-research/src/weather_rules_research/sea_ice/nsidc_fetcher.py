from __future__ import annotations

import csv
import math
from datetime import datetime, timezone
from typing import Any

import httpx

NSIDC_NORTH_DAILY_V4_CSV_URL = (
    "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv"
)


def parse_nsidc_daily_csv(
    csv_text: str,
    *,
    season_year: int | None = None,
    fetched_at: datetime | None = None,
) -> dict[str, Any]:
    parsed: list[tuple[int, str, float]] = []
    reader = csv.reader(csv_text.splitlines())
    for cols in reader:
        if len(cols) < 4:
            continue
        try:
            year_val = int(cols[0].strip())
            month_val = int(cols[1].strip())
            day_val = int(cols[2].strip())
            extent_val = float(cols[3].strip())
        except ValueError:
            continue
        if not (1000 <= year_val <= 9999) or not (1 <= month_val <= 12) or not (1 <= day_val <= 31):
            continue
        if not math.isfinite(extent_val):
            continue
        parsed.append((year_val, f"{year_val:04d}-{month_val:02d}-{day_val:02d}", extent_val))

    if not parsed:
        raise ValueError("NSIDC Sea Ice Index v4.0 CSV contains no valid daily rows")

    year = season_year if season_year is not None else max(item[0] for item in parsed)
    rows_year = sorted(
        ((date_str, extent_val) for y, date_str, extent_val in parsed if y == year),
        key=lambda item: item[0],
    )
    if not rows_year:
        raise ValueError(f"Season year {year} not found in NSIDC Sea Ice Index v4.0 CSV")

    min_date, min_extent = min(rows_year, key=lambda item: (item[1], item[0]))
    latest_date, latest_extent = rows_year[-1]
    ts = (fetched_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()

    return {
        "timestamp": ts,
        "updated_at": ts,
        "fetched_at": ts,
        "season_year": year,
        "minimum_extent": round(min_extent, 3),
        "minimum_date": min_date,
        "latest_extent": round(latest_extent, 3),
        "latest_date": latest_date,
        "data_as_of": latest_date,
        "observation_count": len(rows_year),
        "unit": "million_sq_km",
        "source": "nsidc.sea_ice_index_v4",
        "source_url": NSIDC_NORTH_DAILY_V4_CSV_URL,
        "notes": (
            f"Live NSIDC Sea Ice Index v4.0 Arctic daily extent "
            f"({year} season min {min_extent:.3f} million sq km on {min_date}; "
            f"latest {latest_extent:.3f} on {latest_date})."
        ),
    }


class NsidcSeaIceFetcher:
    def __init__(
        self,
        url: str = NSIDC_NORTH_DAILY_V4_CSV_URL,
        timeout: float = 30.0,
        user_agent: str = "weather-rules-research/0.1",
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.user_agent = user_agent

    async def fetch_snapshot(self, *, season_year: int | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(
            timeout=self.timeout,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        ) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
            snapshot = parse_nsidc_daily_csv(resp.text, season_year=season_year)
        snapshot["source_url"] = str(resp.url)
        return snapshot
