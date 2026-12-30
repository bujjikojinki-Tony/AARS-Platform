from __future__ import annotations

import csv
from datetime import datetime, timezone
from typing import Any

import httpx

NASA_GISS_GLB_CSV_URL = "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv"
_MONTHS = (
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
    "Dec",
)


def _parse_anomaly(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text or text == "***":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_gistemp_csv(
    csv_text: str,
    *,
    target_year: int | None = None,
    fetched_at: datetime | None = None,
) -> dict[str, Any]:
    lines = [line.strip() for line in csv_text.splitlines() if line.strip()]
    header_idx = next((idx for idx, line in enumerate(lines) if line.startswith("Year,")), None)
    if header_idx is None:
        raise ValueError("NASA GISS GISTEMP CSV missing 'Year,' header row")

    rows_by_year: dict[int, dict[str, str]] = {}
    reader = csv.DictReader(lines[header_idx:])
    for row in reader:
        raw_year = (row.get("Year") or "").strip()
        try:
            year_val = int(raw_year)
        except ValueError:
            continue
        rows_by_year[year_val] = row

    if not rows_by_year:
        raise ValueError("NASA GISS GISTEMP CSV contains no valid yearly rows")

    year = target_year if target_year is not None else max(rows_by_year)
    if year not in rows_by_year:
        raise ValueError(f"Target year {year} not found in NASA GISS GISTEMP CSV")

    target_row = rows_by_year[year]
    months_included = [m for m in _MONTHS if _parse_anomaly(target_row.get(m)) is not None]
    if not months_included:
        raise ValueError(f"No monthly anomaly values available for year {year}")

    ytd_by_year: dict[int, float] = {}
    for row_year, row in rows_by_year.items():
        vals: list[float] = []
        for month in months_included:
            parsed = _parse_anomaly(row.get(month))
            if parsed is None:
                break
            vals.append(parsed)
        if len(vals) == len(months_included):
            ytd_by_year[row_year] = round(sum(vals) / len(vals), 4)

    ranked = sorted(ytd_by_year.items(), key=lambda kv: (-kv[1], -kv[0]))
    ordinal_rank = next(idx for idx, (yr, _) in enumerate(ranked, start=1) if yr == year)
    last_month_num = _MONTHS.index(months_included[-1]) + 1
    data_as_of = f"{year}-{last_month_num:02d}"
    ts = (fetched_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    anomaly_c = ytd_by_year[year]

    return {
        "timestamp": ts,
        "updated_at": ts,
        "fetched_at": ts,
        "year": year,
        "data_as_of": data_as_of,
        "months_included": months_included,
        "ytd_anomaly_c": anomaly_c,
        "ordinal_rank": ordinal_rank,
        "band": f"top_{ordinal_rank}",
        "top_years": [{"year": yr, "ytd_anomaly_c": val} for yr, val in ranked[:5]],
        "source": "nasa_giss.gistemp_v4",
        "source_url": NASA_GISS_GLB_CSV_URL,
        "notes": (
            f"Live NASA GISS GISTEMP v4 Land-Ocean global temperature anomaly "
            f"({year} {months_included[0]}-{months_included[-1]} YTD rank #{ordinal_rank}, "
            f"{anomaly_c:+.4f} C vs 1951-1980 baseline)."
        ),
    }


class NasaGissTemperatureFetcher:
    def __init__(
        self,
        url: str = NASA_GISS_GLB_CSV_URL,
        timeout: float = 30.0,
        user_agent: str = "weather-rules-research/0.1",
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.user_agent = user_agent

    async def fetch_snapshot(self, *, target_year: int | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(
            timeout=self.timeout,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        ) as client:
            resp = await client.get(self.url)
            resp.raise_for_status()
            snapshot = parse_gistemp_csv(resp.text, target_year=target_year)
        snapshot["source_url"] = str(resp.url)
        return snapshot
