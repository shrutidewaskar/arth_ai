from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class FutureCostEstimate:
    present_cost: float
    future_cost: float
    years: float
    category: str
    geography: str
    formula: str
    assumptions: Dict[str, Any]
    source_metadata: Dict[str, Any] = field(default_factory=dict)
    limitations: List[str] = field(default_factory=list)


@dataclass
class HousingAffordabilityResult:
    property_cost: float
    down_payment: float
    loan_amount: float
    monthly_emi: float
    post_loan_dti_pct: float
    remaining_monthly_surplus: float
    emergency_fund_after_down_payment: float
    emergency_runway_months_after: float
    stress_emi: float
    stress_dti_pct: float
    affordable: bool
    reasons: List[str]
    limitations: List[str] = field(default_factory=list)


@dataclass
class RetirementProjectionResult:
    years_to_retirement: int
    retirement_duration_years: int
    projected_corpus_at_retirement: float
    required_corpus_at_retirement: float
    funding_gap: float
    monthly_expense_at_retirement: float
    assumptions: Dict[str, Any]
    limitations: List[str] = field(default_factory=list)


class ForecastingEngine:
    """
    Deterministic financial forecasting engine.
    All formulas are documented, pure, and return explicit assumptions and limitations.
    """

    @staticmethod
    def estimate_future_cost(
        present_cost: float,
        years: float,
        annual_inflation: Optional[float] = None,
        period_inflations: Optional[List[float]] = None,
        category: str = "GENERAL",
        geography: str = "IN",
        source_metadata: Optional[Dict[str, Any]] = None,
    ) -> FutureCostEstimate:
        if present_cost < 0 or years < 0:
            raise ValueError("present_cost and years must be non-negative.")

        if period_inflations is not None and len(period_inflations) > 0:
            factor = 1.0
            for r in period_inflations:
                factor *= 1.0 + (float(r) / 100.0)
            fv = present_cost * factor
            formula = "FV = PV * Product(1 + r_t)"
            assumptions = {"period_inflations_pct": period_inflations}
        elif annual_inflation is not None:
            r = float(annual_inflation) / 100.0
            fv = present_cost * ((1.0 + r) ** years)
            formula = "FV = PV * (1 + r)^n"
            assumptions = {"annual_inflation_pct": annual_inflation}
        else:
            raise ValueError("Either annual_inflation or period_inflations must be provided.")

        return FutureCostEstimate(
            present_cost=round(present_cost, 2),
            future_cost=round(fv, 2),
            years=years,
            category=category.upper(),
            geography=geography,
            formula=formula,
            assumptions=assumptions,
            source_metadata=source_metadata or {},
            limitations=[
                "Projected future cost is an estimate based on assumed inflation, not a guaranteed institutional fee or price."
            ],
        )

    @staticmethod
    def calculate_emi(principal: float, annual_rate_pct: float, tenure_years: int) -> float:
        if principal <= 0 or tenure_years <= 0:
            return 0.0
        n = tenure_years * 12
        r = (annual_rate_pct / 100.0) / 12.0
        if r == 0:
            return round(principal / n, 2)
        emi = principal * r * ((1 + r) ** n) / (((1 + r) ** n) - 1)
        return round(emi, 2)

    @classmethod
    def assess_housing_affordability(
        cls,
        property_cost: float,
        down_payment: float,
        annual_interest_rate: float,
        tenure_years: int,
        monthly_income: float,
        existing_monthly_expenses: float,
        existing_monthly_emi: float,
        emergency_fund: float,
        stress_rate_delta: float = 1.5,
    ) -> HousingAffordabilityResult:
        loan_amount = max(0.0, property_cost - down_payment)
        emi = cls.calculate_emi(loan_amount, annual_interest_rate, tenure_years)
        stress_emi = cls.calculate_emi(loan_amount, annual_interest_rate + stress_rate_delta, tenure_years)

        total_emi = existing_monthly_emi + emi
        stress_total_emi = existing_monthly_emi + stress_emi

        dti = (total_emi / monthly_income * 100.0) if monthly_income > 0 else 100.0
        stress_dti = (stress_total_emi / monthly_income * 100.0) if monthly_income > 0 else 100.0
        surplus = monthly_income - existing_monthly_expenses - total_emi

        ef_after = max(0.0, emergency_fund - down_payment)
        runway_after = (ef_after / existing_monthly_expenses) if existing_monthly_expenses > 0 else 0.0

        reasons: List[str] = []
        affordable = True
        if dti > 40.0:
            affordable = False
            reasons.append(f"Post-loan DTI ({dti:.1f}%) exceeds 40% prudence threshold.")
        if surplus < 0:
            affordable = False
            reasons.append(f"Negative monthly cashflow surplus (₹{surplus:,.2f}) after EMI.")
        if runway_after < 3.0:
            affordable = False
            reasons.append(f"Emergency runway drops to {runway_after:.1f} months (< 3 months minimum) after down payment.")
        if affordable:
            reasons.append("DTI, monthly surplus, and post-down-payment emergency runway remain within prudent bounds.")

        return HousingAffordabilityResult(
            property_cost=round(property_cost, 2),
            down_payment=round(down_payment, 2),
            loan_amount=round(loan_amount, 2),
            monthly_emi=emi,
            post_loan_dti_pct=round(dti, 2),
            remaining_monthly_surplus=round(surplus, 2),
            emergency_fund_after_down_payment=round(ef_after, 2),
            emergency_runway_months_after=round(runway_after, 2),
            stress_emi=stress_emi,
            stress_dti_pct=round(stress_dti, 2),
            affordable=affordable,
            reasons=reasons,
            limitations=[
                "Excludes stamp duty, registration, maintenance, and property tax.",
                f"Stress scenario assumes +{stress_rate_delta}% interest rate.",
            ],
        )

    @staticmethod
    def model_retirement(
        current_age: int,
        retirement_age: int,
        life_expectancy: int,
        current_corpus: float,
        monthly_contribution: float,
        current_monthly_expenses: float,
        inflation_rate: float,
        pre_retirement_return: float,
        post_retirement_return: float,
    ) -> RetirementProjectionResult:
        years_to_ret = max(0, retirement_age - current_age)
        ret_years = max(1, life_expectancy - retirement_age)

        r_pre_m = (pre_retirement_return / 100.0) / 12.0
        n_m = years_to_ret * 12

        # Future value of current corpus + monthly SIP
        fv_corpus = current_corpus * ((1.0 + (pre_retirement_return / 100.0)) ** years_to_ret)
        if r_pre_m > 0 and n_m > 0:
            fv_sip = monthly_contribution * (((1.0 + r_pre_m) ** n_m - 1.0) / r_pre_m) * (1.0 + r_pre_m)
        else:
            fv_sip = monthly_contribution * n_m
        projected_corpus = fv_corpus + fv_sip

        # Inflation-adjusted monthly expense at retirement
        monthly_exp_ret = current_monthly_expenses * ((1.0 + (inflation_rate / 100.0)) ** years_to_ret)
        annual_exp_ret = monthly_exp_ret * 12.0

        # Real rate of return in retirement
        real_post = ((1.0 + post_retirement_return / 100.0) / (1.0 + inflation_rate / 100.0)) - 1.0
        if abs(real_post) < 1e-6:
            required_corpus = annual_exp_ret * ret_years
        else:
            required_corpus = annual_exp_ret * ((1.0 - ((1.0 + real_post) ** (-ret_years))) / real_post)

        gap = max(0.0, required_corpus - projected_corpus)

        return RetirementProjectionResult(
            years_to_retirement=years_to_ret,
            retirement_duration_years=ret_years,
            projected_corpus_at_retirement=round(projected_corpus, 2),
            required_corpus_at_retirement=round(required_corpus, 2),
            funding_gap=round(gap, 2),
            monthly_expense_at_retirement=round(monthly_exp_ret, 2),
            assumptions={
                "inflation_rate_pct": inflation_rate,
                "pre_retirement_return_pct": pre_retirement_return,
                "post_retirement_return_pct": post_retirement_return,
                "life_expectancy": life_expectancy,
            },
            limitations=[
                "Investment return assumptions are not guaranteed returns.",
                "Does not model sequence-of-returns risk or post-retirement tax changes.",
            ],
        )

    @classmethod
    def run_default_retirement_scenarios(
        cls,
        current_age: int,
        retirement_age: int,
        life_expectancy: int,
        current_corpus: float,
        monthly_contribution: float,
        current_monthly_expenses: float,
    ) -> Dict[str, RetirementProjectionResult]:
        """
        Documented default scenarios:
        - CONSERVATIVE: 7.0% inflation, 9.0% pre-ret, 6.5% post-ret
        - BASE: 6.0% inflation, 11.0% pre-ret, 7.5% post-ret
        - OPTIMISTIC: 5.0% inflation, 13.0% pre-ret, 8.5% post-ret
        """
        presets = {
            "CONSERVATIVE": (7.0, 9.0, 6.5),
            "BASE": (6.0, 11.0, 7.5),
            "OPTIMISTIC": (5.0, 13.0, 8.5),
        }
        return {
            name: cls.model_retirement(
                current_age=current_age,
                retirement_age=retirement_age,
                life_expectancy=life_expectancy,
                current_corpus=current_corpus,
                monthly_contribution=monthly_contribution,
                current_monthly_expenses=current_monthly_expenses,
                inflation_rate=inf,
                pre_retirement_return=pre,
                post_retirement_return=post,
            )
            for name, (inf, pre, post) in presets.items()
        }
