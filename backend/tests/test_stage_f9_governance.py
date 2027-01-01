from datetime import datetime, timezone
from app.engine.model_governance import ForecastRecord, evaluate_forecasts


def test_forecast_evaluation_metrics_and_zero_guard():
    now = datetime.now(timezone.utc)
    records = [
        ForecastRecord("inf_v1", "1.0", "FOOD", "IN", now, "2026-01", 6.0, actual_value=5.0),
        ForecastRecord("inf_v1", "1.0", "FOOD", "IN", now, "2026-02", 5.5, actual_value=5.5),
        ForecastRecord("inf_v1", "1.0", "FOOD", "IN", now, "2026-03", 1.0, actual_value=0.0),
    ]
    metrics = evaluate_forecasts(records, min_samples=3)
    assert metrics.sample_size == 3
    assert metrics.sufficient_observations is True
    assert metrics.mae == round((1.0 + 0.0 + 1.0) / 3, 4)
    assert metrics.mape_excluded_zero_count == 1
    assert metrics.mape_pct == 10.0  # (20% + 0%) / 2
