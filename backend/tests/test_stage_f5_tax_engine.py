import pytest
from app.engine.tax_engine import IndianTaxEngine


def test_new_regime_fy25_26_rebate_87a():
    # ₹12,75,000 gross salary - ₹75,000 std ded = ₹12,00,000 taxable -> 0 tax due to 87A rebate
    res = IndianTaxEngine.calculate_tax(gross_salary_income=1275000, financial_year="FY 2025-26", regime="NEW")
    assert res.taxable_income == 1200000.0
    assert res.rebate_87a == 60000.0
    assert res.final_tax == 0.0


def test_new_regime_fy25_26_marginal_relief():
    # ₹12,85,000 gross - ₹75,000 std ded = ₹12,10,000 taxable -> excess over 12L is ₹10,000
    res = IndianTaxEngine.calculate_tax(gross_salary_income=1285000, financial_year="FY 2025-26", regime="NEW")
    assert res.taxable_income == 1210000.0
    assert res.marginal_relief > 0
    # Tax before cess should be capped at ₹10,000; with 4% cess = ₹10,400
    assert res.final_tax == 10400.0


def test_regime_comparison_old_vs_new():
    comp = IndianTaxEngine.compare_regimes(
        gross_salary_income=1500000,
        financial_year="FY 2025-26",
        deductions_80c=150000,
        deductions_80d=25000,
        hra_exemption=120000,
    )
    assert comp.recommended_regime in {"OLD", "NEW"}
    assert comp.tax_savings >= 0.0


def test_unsupported_fy_raises():
    with pytest.raises(ValueError):
        IndianTaxEngine.calculate_tax(1000000, financial_year="FY 2019-20", regime="NEW")
