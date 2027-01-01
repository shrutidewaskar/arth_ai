from app.engine.forecasting_engine import ForecastingEngine


def test_future_cost_constant_and_time_varying():
    res = ForecastingEngine.estimate_future_cost(present_cost=1000000, years=2, annual_inflation=10.0, category="EDUCATION")
    assert res.future_cost == 1210000.0
    assert res.formula == "FV = PV * (1 + r)^n"

    res_tv = ForecastingEngine.estimate_future_cost(present_cost=1000000, years=2, period_inflations=[10.0, 10.0])
    assert res_tv.future_cost == 1210000.0
    assert res_tv.formula == "FV = PV * Product(1 + r_t)"


def test_housing_affordability_holistic():
    res = ForecastingEngine.assess_housing_affordability(
        property_cost=10000000,
        down_payment=2000000,
        annual_interest_rate=8.5,
        tenure_years=20,
        monthly_income=200000,
        existing_monthly_expenses=60000,
        existing_monthly_emi=10000,
        emergency_fund=2500000,
    )
    assert res.loan_amount == 8000000.0
    assert res.monthly_emi > 69000
    assert res.stress_emi > res.monthly_emi
    assert res.emergency_fund_after_down_payment == 500000.0


def test_retirement_scenarios():
    scenarios = ForecastingEngine.run_default_retirement_scenarios(
        current_age=30,
        retirement_age=60,
        life_expectancy=85,
        current_corpus=1000000,
        monthly_contribution=30000,
        current_monthly_expenses=50000,
    )
    assert set(scenarios.keys()) == {"CONSERVATIVE", "BASE", "OPTIMISTIC"}
    assert scenarios["OPTIMISTIC"].projected_corpus_at_retirement > scenarios["BASE"].projected_corpus_at_retirement
    assert scenarios["BASE"].projected_corpus_at_retirement > scenarios["CONSERVATIVE"].projected_corpus_at_retirement
