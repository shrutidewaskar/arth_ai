from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class TaxBreakdown:
    financial_year: str
    assessment_year: str
    regime: str
    gross_income: float
    standard_deduction: float
    chapter_via_deductions: float
    taxable_income: float
    tax_before_rebate: float
    rebate_87a: float
    marginal_relief: float
    surcharge: float
    cess: float
    final_tax: float
    effective_tax_rate_pct: float
    source_reference: str
    limitations: List[str] = field(default_factory=list)


@dataclass
class TaxComparisonResult:
    financial_year: str
    assessment_year: str
    old_regime: TaxBreakdown
    new_regime: TaxBreakdown
    recommended_regime: str
    tax_savings: float
    disclaimers: List[str] = field(default_factory=list)


# Versioned official slab schedules: (upper_limit_or_None, rate)
TAX_RULES_REGISTRY: Dict[Tuple[str, str], Dict[str, Any]] = {
    ("FY 2024-25", "NEW"): {
        "assessment_year": "AY 2025-26",
        "standard_deduction": 75000.0,
        "slabs": [
            (300000.0, 0.00),
            (700000.0, 0.05),
            (1000000.0, 0.10),
            (1200000.0, 0.15),
            (1500000.0, 0.20),
            (None, 0.30),
        ],
        "rebate_limit": 700000.0,
        "rebate_max": 25000.0,
        "max_surcharge_rate": 0.25,
        "source_reference": "Finance (No. 2) Act, 2024 - Section 115BAC",
    },
    ("FY 2025-26", "NEW"): {
        "assessment_year": "AY 2026-27",
        "standard_deduction": 75000.0,
        "slabs": [
            (400000.0, 0.00),
            (800000.0, 0.05),
            (1200000.0, 0.10),
            (1600000.0, 0.15),
            (2000000.0, 0.20),
            (2400000.0, 0.25),
            (None, 0.30),
        ],
        "rebate_limit": 1200000.0,
        "rebate_max": 60000.0,
        "max_surcharge_rate": 0.25,
        "source_reference": "Finance Act, 2025 - Section 115BAC",
    },
    ("FY 2024-25", "OLD"): {
        "assessment_year": "AY 2025-26",
        "standard_deduction": 50000.0,
        "slabs": [
            (250000.0, 0.00),
            (500000.0, 0.05),
            (1000000.0, 0.20),
            (None, 0.30),
        ],
        "rebate_limit": 500000.0,
        "rebate_max": 12500.0,
        "max_surcharge_rate": 0.37,
        "source_reference": "Income-tax Act, 1961 (Old Regime)",
    },
    ("FY 2025-26", "OLD"): {
        "assessment_year": "AY 2026-27",
        "standard_deduction": 50000.0,
        "slabs": [
            (250000.0, 0.00),
            (500000.0, 0.05),
            (1000000.0, 0.20),
            (None, 0.30),
        ],
        "rebate_limit": 500000.0,
        "rebate_max": 12500.0,
        "max_surcharge_rate": 0.37,
        "source_reference": "Income-tax Act, 1961 (Old Regime)",
    },
}


class IndianTaxEngine:
    """
    Deterministic, versioned Indian Income Tax Engine.
    """

    @staticmethod
    def _compute_slab_tax(taxable_income: float, slabs: List[Tuple[Optional[float], float]]) -> float:
        tax = 0.0
        prev_limit = 0.0
        for upper, rate in slabs:
            if taxable_income <= prev_limit:
                break
            if upper is None:
                tax += (taxable_income - prev_limit) * rate
                break
            taxable_in_slab = min(taxable_income, upper) - prev_limit
            if taxable_in_slab > 0:
                tax += taxable_in_slab * rate
            prev_limit = upper
        return round(tax, 2)

    @staticmethod
    def _compute_surcharge(tax_after_rebate: float, taxable_income: float, max_rate: float) -> float:
        if taxable_income <= 5000000.0:
            return 0.0
        if taxable_income <= 10000000.0:
            rate = 0.10
        elif taxable_income <= 20000000.0:
            rate = 0.15
        elif taxable_income <= 50000000.0:
            rate = min(0.25, max_rate)
        else:
            rate = min(0.37, max_rate)
        return round(tax_after_rebate * rate, 2)

    @classmethod
    def calculate_tax(
        cls,
        gross_salary_income: float,
        financial_year: str = "FY 2025-26",
        regime: str = "NEW",
        deductions_80c: float = 0.0,
        deductions_80d: float = 0.0,
        hra_exemption: float = 0.0,
        other_deductions: float = 0.0,
        is_salaried: bool = True,
    ) -> TaxBreakdown:
        regime_upper = regime.upper()
        key = (financial_year, regime_upper)
        if key not in TAX_RULES_REGISTRY:
            raise ValueError(f"Unsupported tax rule version: {financial_year} / {regime_upper}")

        rules = TAX_RULES_REGISTRY[key]
        std_ded = rules["standard_deduction"] if is_salaried else 0.0
        std_ded = min(std_ded, max(0.0, gross_salary_income))

        if regime_upper == "NEW":
            # Chapter VI-A deductions (80C, 80D, HRA) are not available under New Regime
            chap_via = 0.0
        else:
            chap_via = min(deductions_80c, 150000.0) + max(0.0, deductions_80d) + max(0.0, hra_exemption) + max(0.0, other_deductions)

        taxable_income = max(0.0, gross_salary_income - std_ded - chap_via)
        tax_before_rebate = cls._compute_slab_tax(taxable_income, rules["slabs"])

        rebate = 0.0
        marginal_relief = 0.0
        rebate_limit = rules["rebate_limit"]
        if taxable_income <= rebate_limit:
            rebate = min(tax_before_rebate, rules["rebate_max"])
        elif regime_upper == "NEW":
            # Marginal relief u/s 87A: tax payable cannot exceed income above rebate_limit
            excess_income = taxable_income - rebate_limit
            if tax_before_rebate > excess_income:
                marginal_relief = round(tax_before_rebate - excess_income, 2)

        tax_after_rebate = max(0.0, tax_before_rebate - rebate - marginal_relief)
        surcharge = cls._compute_surcharge(tax_after_rebate, taxable_income, rules["max_surcharge_rate"])
        cess = round((tax_after_rebate + surcharge) * 0.04, 2)
        final_tax = round(tax_after_rebate + surcharge + cess, 2)
        effective_rate = round((final_tax / gross_salary_income * 100.0), 2) if gross_salary_income > 0 else 0.0

        return TaxBreakdown(
            financial_year=financial_year,
            assessment_year=rules["assessment_year"],
            regime=regime_upper,
            gross_income=round(gross_salary_income, 2),
            standard_deduction=round(std_ded, 2),
            chapter_via_deductions=round(chap_via, 2),
            taxable_income=round(taxable_income, 2),
            tax_before_rebate=tax_before_rebate,
            rebate_87a=round(rebate, 2),
            marginal_relief=marginal_relief,
            surcharge=surcharge,
            cess=cess,
            final_tax=final_tax,
            effective_tax_rate_pct=effective_rate,
            source_reference=rules["source_reference"],
            limitations=[
                "Covers resident individual salary income below 60 years; capital gains and business income require separate assessment.",
                "ArthAI is not a registered tax advisor and does not file ITRs.",
            ],
        )

    @classmethod
    def compare_regimes(
        cls,
        gross_salary_income: float,
        financial_year: str = "FY 2025-26",
        deductions_80c: float = 0.0,
        deductions_80d: float = 0.0,
        hra_exemption: float = 0.0,
        other_deductions: float = 0.0,
        is_salaried: bool = True,
    ) -> TaxComparisonResult:
        old_res = cls.calculate_tax(
            gross_salary_income=gross_salary_income,
            financial_year=financial_year,
            regime="OLD",
            deductions_80c=deductions_80c,
            deductions_80d=deductions_80d,
            hra_exemption=hra_exemption,
            other_deductions=other_deductions,
            is_salaried=is_salaried,
        )
        new_res = cls.calculate_tax(
            gross_salary_income=gross_salary_income,
            financial_year=financial_year,
            regime="NEW",
            is_salaried=is_salaried,
        )
        if new_res.final_tax <= old_res.final_tax:
            recommended = "NEW"
            savings = round(old_res.final_tax - new_res.final_tax, 2)
        else:
            recommended = "OLD"
            savings = round(new_res.final_tax - old_res.final_tax, 2)

        return TaxComparisonResult(
            financial_year=financial_year,
            assessment_year=new_res.assessment_year,
            old_regime=old_res,
            new_regime=new_res,
            recommended_regime=recommended,
            tax_savings=savings,
            disclaimers=[
                "Comparison assumes all claimed Old Regime deductions are backed by valid documentary proof.",
                "Consult a Chartered Accountant before filing your Income Tax Return.",
            ],
        )
