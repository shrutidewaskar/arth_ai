import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List
import httpx

from app.ingestion.base import (
    BaseSourceAdapter,
    NormalizedObservation,
    ObservationTarget,
    RawFetchResult,
)


class WorldBankAdapter(BaseSourceAdapter):
    """
    Adapter for World Bank Open Data API (e.g., India CPI, GDP growth).
    Categorized as TIER_1_OFFICIAL / INTERNATIONAL_ORGANIZATION.
    """
    adapter_name = "worldbank_indicators"
    source_name = "World Bank"
    source_type = "INTERNATIONAL_ORGANIZATION"
    organization = "The World Bank Group"
    country = "GLOBAL"
    reliability_tier = "TIER_1_OFFICIAL"
    base_url = "https://api.worldbank.org/v2"

    async def fetch(
        self,
        country_code: str = "IND",
        indicator: str = "FP.CPI.TOTL.ZG",
        timeout: float = 15.0,
        **kwargs: Any,
    ) -> List[RawFetchResult]:
        url = f"{self.base_url}/country/{country_code}/indicator/{indicator}?format=json&per_page=10"
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return [
                RawFetchResult(
                    source_name=self.source_name,
                    original_url=url,
                    content_type=resp.headers.get("content-type", "application/json"),
                    raw_payload=resp.text,
                    source_document_id=f"{country_code}:{indicator}",
                    http_status=resp.status_code,
                )
            ]

    def parse_and_normalize(self, raw: RawFetchResult) -> List[NormalizedObservation]:
        payload = json.loads(raw.raw_payload)
        if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
            return []

        results: List[NormalizedObservation] = []
        for entry in payload[1]:
            if entry.get("value") is None:
                continue
            year = str(entry.get("date", ""))
            indicator_id = entry.get("indicator", {}).get("id", "UNKNOWN")
            results.append(
                NormalizedObservation(
                    target=ObservationTarget.ECONOMIC,
                    source_name=self.source_name,
                    source_reference=raw.original_url,
                    data={
                        "indicator": indicator_id,
                        "value": Decimal(str(entry["value"])),
                        "unit": "PERCENTAGE",
                        "geography": "IN" if entry.get("countryiso3code") == "IND" else "GLOBAL",
                        "frequency": "ANNUAL",
                        "observation_period": year,
                        "published_at": datetime(int(year), 12, 31, tzinfo=timezone.utc) if year.isdigit() else raw.retrieved_at,
                        "status": "FINAL",
                    },
                )
            )
        return results
