import json
from datetime import datetime
from decimal import Decimal
from typing import Any, List
import httpx

from app.ingestion.base import (
    BaseSourceAdapter,
    NormalizedObservation,
    ObservationTarget,
    RawFetchResult,
)


class RBIAdapter(BaseSourceAdapter):
    """
    Adapter for Reserve Bank of India (RBI) policy rates (Repo, SDF, MSF, CRR)
    and sovereign benchmark rates.
    """
    adapter_name = "rbi_policy_rates"
    source_name = "Reserve Bank of India"
    source_type = "REGULATOR"
    organization = "Reserve Bank of India"
    country = "IN"
    reliability_tier = "TIER_1_OFFICIAL"
    base_url = "https://www.rbi.org.in"

    async def fetch(self, endpoint_url: str = "", timeout: float = 15.0, **kwargs: Any) -> List[RawFetchResult]:
        url = endpoint_url or f"{self.base_url}/api/policy-rates"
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
        records = payload if isinstance(payload, list) else payload.get("rates", [])
        results: List[NormalizedObservation] = []

        for item in records:
            eff_str = item.get("effective_from")
            pub_str = item.get("published_at") or eff_str
            effective_from = (
                datetime.fromisoformat(eff_str.replace("Z", "+00:00"))
                if eff_str
                else raw.retrieved_at
            )
            published_at = (
                datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                if pub_str
                else raw.retrieved_at
            )
            results.append(
                NormalizedObservation(
                    target=ObservationTarget.INTEREST_RATE,
                    source_name=self.source_name,
                    source_reference=item.get("source_reference", raw.original_url),
                    data={
                        "rate_type": item["rate_type"],
                        "rate": Decimal(str(item["rate"])),
                        "unit": item.get("unit", "PERCENTAGE_PER_ANNUM"),
                        "institution": self.organization,
                        "instrument": item.get("instrument", item["rate_type"]),
                        "effective_from": effective_from,
                        "published_at": published_at,
                    },
                )
            )
        return results
