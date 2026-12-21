"""Client for RTE's eco2mix data on the ODRÉ open data portal (no API key needed)."""
import logging
import time
from datetime import datetime
from typing import Any

import requests

log = logging.getLogger(__name__)

BASE_URL = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets"
DATASETS = {
    # The last weeks, updated during the day, including forecasts for the hours ahead.
    "realtime": "eco2mix-national-tr",
    # Every quarter hour since 2012, published monthly and corrected the year after.
    "consolidated": "eco2mix-national-cons-def",
}
RETRY_STATUS = {429, 500, 502, 503, 504}


class SourceError(Exception):
    pass


def window_filter(start: datetime | None, end: datetime | None) -> str | None:
    """ODSQL condition selecting start <= date_heure < end. Both bounds must be timezone-aware."""
    parts = []
    for bound, op in ((start, ">="), (end, "<")):
        if bound is not None:
            if bound.tzinfo is None:
                raise ValueError("window bounds must be timezone-aware")
            parts.append(f'date_heure {op} "{bound.isoformat()}"')
    return " AND ".join(parts) or None


def fetch_window(
    dataset: str,
    start: datetime | None = None,
    end: datetime | None = None,
    max_retries: int = 4,
    backoff_base: float = 2.0,
    timeout: int = 120,
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """All records of a dataset in [start, end), in one export call, retrying transient errors."""
    url = f"{BASE_URL}/{DATASETS[dataset]}/exports/json"
    params = {"order_by": "date_heure"}
    where = window_filter(start, end)
    if where:
        params["where"] = where
    http = session or requests

    for attempt in range(1, max_retries + 1):
        try:
            resp = http.get(url, params=params, timeout=timeout)
            if resp.status_code not in RETRY_STATUS:
                resp.raise_for_status()
                records = resp.json()
                if not isinstance(records, list):
                    raise SourceError(f"unexpected answer from {url}: {type(records).__name__}")
                return records
            reason = f"HTTP {resp.status_code}"
        except (requests.ConnectionError, requests.Timeout) as e:
            reason = str(e)
        if attempt < max_retries:
            wait = backoff_base ** attempt
            log.warning("%s attempt %d/%d failed: %s (retrying in %.0fs)", dataset, attempt, max_retries, reason, wait)
            time.sleep(wait)
    raise SourceError(f"{dataset}: failed after {max_retries} attempts ({reason})")
