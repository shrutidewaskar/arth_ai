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


class MoSPIAdapter(BaseSourceAdapter):
    """
    Adapter for Ministry of Statistics and Programme Implementation (MoSPI) / NSO.
    Ingests official CPI (Combined/Rural/Urban) and GDP/GVA releases.
    """
    adapter_name = "mospi_cpi_gdp"
    source_name = "MoSPI"
    source_type = "OFFICIAL_GOVERNMENT"
    organization = "Ministry of Statistics and Programme Implementation, Government of India"
    country = "IN"
    reliability_tier = "TIER_1_OFFICIAL"
    base_url = "https://www.mospi.gov.in"

    async def fetch(self, endpoint_url: str = "", timeout: float = 15.0, **kwargs: Any) -> List[RawFetchResult]:
        url = endpoint_url or f"{self.base_url}/api/cpi/latest"
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return [
                RawFetchResult(
                    source_name=self.source_name,
                    original_url=url,
                    content_type=resp.headers.get("content-type", "application/json"),
                    raw_payload=resp.text,
                    http_status=resp.status_code,
                )
            ]

    def parse_and_normalize(self, raw: RawFetchResult) -> List[NormalizedObservation]:
        payload = json.loads(raw.raw_payload)
        records = payload if isinstance(payload, list) else payload.get("data", [])
        results: List[NormalizedObservation] = []

        for item in records:
            obs_type = item.get("type", "inflation").lower()
            pub_str = item.get("published_at")
            published_at = (
                datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                if pub_str
                else raw.retrieved_at
            )
            if obs_type == "gdp":
                results.append(
                    NormalizedObservation(
                        target=ObservationTarget.GDP,
                        source_name=self.source_name,
                        source_reference=item.get("source_reference", raw.original_url),
                        revision_number=int(item.get("revision_number", 0)),
                        data={
                            "metric": item.get("metric", "GDP_GROWTH_YOY"),
                            "value": Decimal(str(item["value"])),
                            "unit": item.get("unit", "PERCENTAGE_YOY"),
                            "real_or_nominal": item.get("real_or_nominal", "REAL"),
                            "geography": item.get("geography", "IN"),
                            "period": item["period"],
                            "frequency": item.get("frequency", "QUARTERLY"),
                            "estimate_stage": item.get("estimate_stage", "FIRST_ADVANCE_ESTIMATE"),
                            "published_at": published_at,
                            "revision_number": int(item.get("revision_number", 0)),
                        },
                    )
                )
            else:
                results.append(
                    NormalizedObservation(
                        target=ObservationTarget.INFLATION,
                        source_name=self.source_name,
                        source_reference=item.get("source_reference", raw.original_url),
                        data={
                            "category": item.get("category", "GENERAL"),
                            "subcategory": item.get("subcategory"),
                            "inflation_rate": Decimal(str(item["inflation_rate"])) if item.get("inflation_rate") is not None else None,
                            "index_value": Decimal(str(item["index_value"])) if item.get("index_value") is not None else None,
                            "base_year": item.get("base_year", "2012=100"),
                            "basket_version": item.get("basket_version", "CPI_2012"),
                            "geography": item.get("geography", "IN"),
                            "sector": item.get("sector", "COMBINED"),
                            "period": item["period"],
                            "is_provisional": bool(item.get("is_provisional", False)),
                            "published_at": published_at,
                        },
                    )
                )
        return results
