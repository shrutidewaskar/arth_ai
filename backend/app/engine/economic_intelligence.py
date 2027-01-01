from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class InflationSeriesPoint:
    period: str
    index_value: Optional[float]
    inflation_rate: Optional[float]
    base_year: str = "2012=100"
    category: str = "GENERAL"


@dataclass
class PersonalInflationResult:
    personal_inflation_rate: Optional[float]
    coverage_ratio: float
    incomplete_data: bool
    missing_categories: List[str] = field(default_factory=list)
    category_contributions: Dict[str, float] = field(default_factory=dict)
    is_official_cpi: bool = False
    methodology: str = "Spending-weighted household inflation: Sum(Spending_Weight_i * Category_Inflation_i)"
    limitations: List[str] = field(default_factory=list)


@dataclass
class EconomicRegimeResult:
    regime: str  # NORMAL, HIGH_GROWTH, INFLATIONARY, SLOWDOWN, STAGFLATION_RISK, DEFENSIVE, UNKNOWN
    basis: List[str] = field(default_factory=list)
    inputs: Dict[str, Optional[float]] = field(default_factory=dict)
    limitations: List[str] = field(default_factory=list)


class EconomicIntelligenceEngine:
    """
    Deterministic economic intelligence & inflation engine.
    Distinguishes index values from inflation rates, enforces base-year compatibility,
    and never fabricates missing category data.
    """

    @staticmethod
    def compute_yoy_inflation(
        current_index: float,
        previous_year_index: float,
        current_base_year: str = "2012=100",
        previous_base_year: str = "2012=100",
        linking_factor: Optional[float] = None,
    ) -> float:
        if current_base_year != previous_base_year:
            if linking_factor is None or linking_factor <= 0:
                raise ValueError(
                    f"Incompatible CPI base years ({current_base_year} vs {previous_base_year}) "
                    "without an explicit positive linking_factor."
                )
            previous_year_index = previous_year_index * linking_factor
        if previous_year_index <= 0:
            raise ValueError("previous_year_index must be positive.")
        return round(((current_index - previous_year_index) / previous_year_index) * 100.0, 2)

    @staticmethod
    def compute_mom_change(current_index: float, previous_month_index: float) -> float:
        if previous_month_index <= 0:
            raise ValueError("previous_month_index must be positive.")
        return round(((current_index - previous_month_index) / previous_month_index) * 100.0, 2)

    @staticmethod
    def compute_cagr_inflation(start_index: float, end_index: float, years: float) -> float:
        if start_index <= 0 or end_index <= 0 or years <= 0:
            raise ValueError("start_index, end_index, and years must be positive.")
        return round((((end_index / start_index) ** (1.0 / years)) - 1.0) * 100.0, 2)

    @staticmethod
    def get_category_inflation(
        category: str,
        category_rates: Dict[str, float],
        headline_cpi: Optional[float] = None,
    ) -> Dict[str, Any]:
        cat_upper = category.upper()
        if cat_upper in category_rates:
            return {
                "category": cat_upper,
                "inflation_rate": round(float(category_rates[cat_upper]), 2),
                "is_category_specific": True,
                "disclosure": None,
            }
        if headline_cpi is not None:
            return {
                "category": cat_upper,
                "inflation_rate": round(float(headline_cpi), 2),
                "is_category_specific": False,
                "disclosure": f"Category-specific inflation for {cat_upper} unavailable; using headline CPI as fallback.",
            }
        return {
            "category": cat_upper,
            "inflation_rate": None,
            "is_category_specific": False,
            "disclosure": f"No inflation data available for {cat_upper}.",
        }

    @staticmethod
    def compute_personal_inflation(
        spending_by_category: Dict[str, float],
        category_inflation_rates: Dict[str, float],
    ) -> PersonalInflationResult:
        """
        Formula: Personal Inflation = Sum(Household Spending Weight_i * Category Inflation Rate_i)
        """
        positive_spending = {k.upper(): float(v) for k, v in spending_by_category.items() if v and float(v) > 0}
        total_spending = sum(positive_spending.values())
        if total_spending <= 0:
            return PersonalInflationResult(
                personal_inflation_rate=None,
                coverage_ratio=0.0,
                incomplete_data=True,
                missing_categories=list(positive_spending.keys()),
                limitations=["No positive household spending data provided."],
            )

        missing: List[str] = []
        covered_spending = 0.0
        weighted_sum = 0.0
        contributions: Dict[str, float] = {}

        rates_upper = {k.upper(): float(v) for k, v in category_inflation_rates.items()}

        for cat, amount in positive_spending.items():
            if cat not in rates_upper:
                missing.append(cat)
                continue
            weight = amount / total_spending
            contrib = weight * rates_upper[cat]
            weighted_sum += contrib
            covered_spending += amount
            contributions[cat] = round(contrib, 4)

        coverage_ratio = round(covered_spending / total_spending, 4)
        incomplete = len(missing) > 0 or coverage_ratio < 0.9999

        if covered_spending <= 0:
            return PersonalInflationResult(
                personal_inflation_rate=None,
                coverage_ratio=0.0,
                incomplete_data=True,
                missing_categories=missing,
                limitations=["None of the household spending categories have matching inflation rates."],
            )

        # Normalize over covered spending if partial, while explicitly flagging incomplete_data
        effective_rate = round(weighted_sum / coverage_ratio, 2) if coverage_ratio > 0 else None
        limitations = ["Personal inflation is an ArthAI estimate, not official CPI."]
        if incomplete:
            limitations.append(
                f"Incomplete data: missing inflation rates for categories {', '.join(missing)} "
                f"(coverage {coverage_ratio * 100:.1f}%)."
            )

        return PersonalInflationResult(
            personal_inflation_rate=effective_rate,
            coverage_ratio=coverage_ratio,
            incomplete_data=incomplete,
            missing_categories=missing,
            category_contributions=contributions,
            is_official_cpi=False,
            limitations=limitations,
        )

    @staticmethod
    def classify_economic_regime(
        cpi_yoy: Optional[float],
        gdp_yoy: Optional[float],
        repo_rate: Optional[float] = None,
        food_inflation_yoy: Optional[float] = None,
    ) -> EconomicRegimeResult:
        """
        Transparent macroeconomic regime classification using explicit thresholds.
        Returns UNKNOWN if insufficient data exists.
        """
        inputs = {
            "cpi_yoy": cpi_yoy,
            "gdp_yoy": gdp_yoy,
            "repo_rate": repo_rate,
            "food_inflation_yoy": food_inflation_yoy,
        }
        if cpi_yoy is None or gdp_yoy is None:
            return EconomicRegimeResult(
                regime="UNKNOWN",
                basis=["Insufficient data: both CPI YoY and GDP YoY are required."],
                inputs=inputs,
                limitations=["Cannot classify macroeconomic regime without CPI and GDP observations."],
            )

        basis: List[str] = []
        if cpi_yoy >= 6.0 and gdp_yoy < 5.0:
            regime = "STAGFLATION_RISK"
            basis.append(f"CPI YoY ({cpi_yoy}%) >= 6.0% upper RBI tolerance with GDP YoY ({gdp_yoy}%) < 5.0%.")
        elif cpi_yoy >= 6.0:
            regime = "INFLATIONARY"
            basis.append(f"CPI YoY ({cpi_yoy}%) >= 6.0% upper RBI tolerance band.")
        elif gdp_yoy < 5.0:
            regime = "SLOWDOWN"
            basis.append(f"GDP YoY ({gdp_yoy}%) < 5.0%.")
        elif gdp_yoy >= 7.0 and cpi_yoy <= 5.0:
            regime = "HIGH_GROWTH"
            basis.append(f"GDP YoY ({gdp_yoy}%) >= 7.0% with contained CPI YoY ({cpi_yoy}%) <= 5.0%.")
        elif repo_rate is not None and repo_rate >= 6.5 and cpi_yoy > 5.0:
            regime = "DEFENSIVE"
            basis.append(f"Tight monetary policy (Repo {repo_rate}% >= 6.5%) with elevated CPI ({cpi_yoy}%).")
        else:
            regime = "NORMAL"
            basis.append(f"CPI YoY ({cpi_yoy}%) and GDP YoY ({gdp_yoy}%) within normal operating bands.")

        return EconomicRegimeResult(
            regime=regime,
            basis=basis,
            inputs=inputs,
            limitations=["Descriptive regime based on historical/latest observations; not a predictive guarantee."],
        )
