from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class ForecastRecord:
    model_id: str
    model_version: str
    category: str
    geography: str
    forecast_date: datetime
    target_period: str
    predicted_value: float
    actual_value: Optional[float] = None
    prediction_low: Optional[float] = None
    prediction_high: Optional[float] = None
    input_assumptions: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ForecastEvaluationMetrics:
    sample_size: int
    mae: Optional[float]
    rmse: Optional[float]
    mape_pct: Optional[float]
    bias: Optional[float]
    mape_excluded_zero_count: int = 0
    sufficient_observations: bool = False
    notes: List[str] = field(default_factory=list)


def evaluate_forecasts(records: List[ForecastRecord], min_samples: int = 3) -> ForecastEvaluationMetrics:
    """
    Evaluates forecast accuracy against actual observations without hindsight contamination.
    Handles zero/near-zero denominators safely for MAPE.
    """
    paired = [r for r in records if r.actual_value is not None]
    n = len(paired)
    if n == 0:
        return ForecastEvaluationMetrics(
            sample_size=0,
            mae=None,
            rmse=None,
            mape_pct=None,
            bias=None,
            sufficient_observations=False,
            notes=["No actual observations available yet to evaluate forecasts."],
        )

    errors = [r.predicted_value - float(r.actual_value) for r in paired]
    abs_errors = [abs(e) for e in errors]
    sq_errors = [e * e for e in errors]

    mae = round(sum(abs_errors) / n, 4)
    rmse = round(math.sqrt(sum(sq_errors) / n), 4)
    bias = round(sum(errors) / n, 4)

    # MAPE: exclude zero or near-zero actuals (< 1e-6)
    ape_values: List[float] = []
    excluded = 0
    for r in paired:
        actual = float(r.actual_value)
        if abs(actual) < 1e-6:
            excluded += 1
        else:
            ape_values.append(abs(r.predicted_value - actual) / abs(actual) * 100.0)

    mape = round(sum(ape_values) / len(ape_values), 2) if ape_values else None
    notes: List[str] = []
    if n < min_samples:
        notes.append(f"Insufficient observations ({n} < {min_samples}) to claim statistical predictive accuracy.")
    if excluded > 0:
        notes.append(f"Excluded {excluded} zero/near-zero actual observation(s) from MAPE calculation.")

    return ForecastEvaluationMetrics(
        sample_size=n,
        mae=mae,
        rmse=rmse,
        mape_pct=mape,
        bias=bias,
        mape_excluded_zero_count=excluded,
        sufficient_observations=n >= min_samples,
        notes=notes,
    )
