from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Dict, List

from app.ingestion.base import NormalizedObservation, ObservationTarget, ValidationResult

SUPPORTED_GEOGRAPHIES = {"IN", "IND", "IN-MH", "IN-DL", "IN-KA", "IN-TN", "IN-GJ", "IN-WB", "GLOBAL"}
SUPPORTED_UNITS = {
    "PERCENTAGE",
    "PERCENTAGE_YOY",
    "PERCENTAGE_PER_ANNUM",
    "INDEX_POINTS",
    "INR_CRORE",
    "INR_PER_YEAR",
    "INR_PER_MONTH",
    "USD_MILLION",
    "USD_BILLION",
}
PERIOD_PATTERN = re.compile(r"^(\d{4}-\d{2}|\d{4}-Q[1-4]|FY\d{4}-\d{2}|\d{4})$")


def validate_observation(obs: NormalizedObservation) -> ValidationResult:
    """
    Validates a normalized observation before persistence.
    Rejects/quarantines invalid units, impossible dates, malformed values,
    missing provenance, unsupported geographies, and invalid periods.
    """
    errors: List[str] = []
    data: Dict[str, Any] = obs.data

    if not obs.source_name or not obs.source_name.strip():
        errors.append("Missing source_name provenance.")

    geography = data.get("geography", "IN")
    if geography not in SUPPORTED_GEOGRAPHIES:
        errors.append(f"Unsupported geography code: {geography}")

    # Validate numeric value fields
    numeric_fields = ["value", "inflation_rate", "index_value", "rate"]
    has_numeric = False
    for field_name in numeric_fields:
        if field_name in data and data[field_name] is not None:
            has_numeric = True
            try:
                val = Decimal(str(data[field_name]))
                if val.is_nan() or val.is_infinite():
                    errors.append(f"Non-finite numeric value in {field_name}.")
            except (InvalidOperation, ValueError, TypeError):
                errors.append(f"Malformed numeric value in {field_name}: {data[field_name]}")

    if obs.target != ObservationTarget.TAX_RULE and not has_numeric:
        errors.append("Observation must contain at least one valid numeric value.")

    # Validate unit if present
    unit = data.get("unit")
    if unit is not None and unit not in SUPPORTED_UNITS:
        errors.append(f"Invalid unit: {unit}")

    # Validate period if present
    period = data.get("period") or data.get("observation_period")
    if period is not None and not PERIOD_PATTERN.match(str(period)):
        errors.append(f"Invalid period format: {period}")

    # Validate published_at / effective_from not impossibly far in the future (> 2 years ahead)
    now = datetime.now(timezone.utc)
    for date_field in ["published_at", "effective_from"]:
        dt = data.get(date_field)
        if dt is not None:
            if not isinstance(dt, datetime):
                errors.append(f"{date_field} must be a datetime object.")
            else:
                dt_utc = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
                if dt_utc.year < 1947 or (dt_utc - now).days > 730:
                    errors.append(f"Impossible date in {date_field}: {dt_utc.isoformat()}")

    return ValidationResult(is_valid=len(errors) == 0, errors=errors)
