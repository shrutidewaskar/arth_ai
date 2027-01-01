import pytest
from app.engine.economic_intelligence import EconomicIntelligenceEngine


def test_yoy_and_mom_and_base_year_guard():
    e = EconomicIntelligenceEngine()
    assert e.compute_yoy_inflation(110.0, 100.0) == 10.0
    assert e.compute_mom_change(102.0, 100.0) == 2.0
    assert e.compute_cagr_inflation(100.0, 121.0, 2.0) == 10.0

    with pytest.raises(ValueError):
        e.compute_yoy_inflation(110.0, 100.0, current_base_year="2024=100", previous_base_year="2012=100")

    # With explicit linking factor
    assert e.compute_yoy_inflation(110.0, 50.0, "2024=100", "2012=100", linking_factor=2.0) == 10.0


def test_personal_inflation_complete_and_incomplete():
    e = EconomicIntelligenceEngine()
    res_complete = e.compute_personal_inflation(
        spending_by_category={"FOOD": 50000, "EDUCATION": 50000},
        category_inflation_rates={"FOOD": 6.0, "EDUCATION": 10.0},
    )
    assert res_complete.incomplete_data is False
    assert res_complete.personal_inflation_rate == 8.0
    assert res_complete.is_official_cpi is False

    res_incomplete = e.compute_personal_inflation(
        spending_by_category={"FOOD": 50000, "TRAVEL": 50000},
        category_inflation_rates={"FOOD": 6.0},
    )
    assert res_incomplete.incomplete_data is True
    assert "TRAVEL" in res_incomplete.missing_categories
    assert res_incomplete.coverage_ratio == 0.5


def test_economic_regime_classification():
    e = EconomicIntelligenceEngine()
    assert e.classify_economic_regime(None, 6.5).regime == "UNKNOWN"
    assert e.classify_economic_regime(6.5, 4.5).regime == "STAGFLATION_RISK"
    assert e.classify_economic_regime(6.5, 6.8).regime == "INFLATIONARY"
    assert e.classify_economic_regime(4.5, 7.5).regime == "HIGH_GROWTH"
    assert e.classify_economic_regime(4.8, 6.2).regime == "NORMAL"
