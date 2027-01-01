from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional


class ObservationTarget(str, Enum):
    ECONOMIC = "economic"
    INFLATION = "inflation"
    COST_INDEX = "cost_index"
    GDP = "gdp"
    INTEREST_RATE = "interest_rate"
    TAX_RULE = "tax_rule"


@dataclass
class RawFetchResult:
    """Raw payload retrieved from an external source before parsing."""
    source_name: str
    original_url: str
    content_type: str
    raw_payload: str
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    published_at: Optional[datetime] = None
    source_document_id: Optional[str] = None
    http_status: int = 200

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.raw_payload.encode("utf-8")).hexdigest()


@dataclass
class NormalizedObservation:
    """Normalized observation ready for validation and persistence."""
    target: ObservationTarget
    source_name: str
    data: Dict[str, Any]
    source_reference: Optional[str] = None
    revision_number: int = 0


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str] = field(default_factory=list)


@dataclass
class IngestionReport:
    adapter_name: str
    trigger_type: str
    status: str
    records_fetched: int = 0
    records_inserted: int = 0
    records_updated: int = 0
    records_skipped_duplicate: int = 0
    records_quarantined: int = 0
    errors: List[str] = field(default_factory=list)
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None


class BaseSourceAdapter:
    """Base interface for all official and secondary economic data adapters."""
    adapter_name: str = "base"
    source_name: str = "Unknown"
    source_type: str = "OTHER"
    organization: str = "Unknown"
    country: str = "IN"
    reliability_tier: str = "TIER_3_SECONDARY"
    base_url: str = ""

    async def fetch(self, **kwargs: Any) -> List[RawFetchResult]:
        raise NotImplementedError

    def parse_and_normalize(self, raw: RawFetchResult) -> List[NormalizedObservation]:
        raise NotImplementedError
