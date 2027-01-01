from dataclasses import asdict
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.config import settings
from app.engine.economic_intelligence import EconomicIntelligenceEngine
from app.engine.forecasting_engine import ForecastingEngine
from app.engine.tax_engine import IndianTaxEngine, TAX_RULES_REGISTRY

router = APIRouter(prefix="/intelligence", tags=["Financial Intelligence"])


class PersonalInflationRequest(BaseModel):
    spending_by_category: Dict[str, float]
    category_inflation_rates: Dict[str, float]


class FutureCostRequest(BaseModel):
    present_cost: float = Field(..., ge=0)
    years: float = Field(..., ge=0)
    annual_inflation: Optional[float] = None
    period_inflations: Optional[List[float]] = None
    category: str = "GENERAL"
    geography: str = "IN"


class HousingAffordabilityRequest(BaseModel):
    property_cost: float = Field(..., gt=0)
    down_payment: float = Field(..., ge=0)
    annual_interest_rate: float = Field(..., ge=0)
    tenure_years: int = Field(..., gt=0)
    monthly_income: float = Field(..., gt=0)
    existing_monthly_expenses: float = Field(..., ge=0)
    existing_monthly_emi: float = Field(0.0, ge=0)
    emergency_fund: float = Field(0.0, ge=0)


class RetirementRequest(BaseModel):
    current_age: int = Field(..., ge=18, le=80)
    retirement_age: int = Field(..., ge=30, le=85)
    life_expectancy: int = Field(85, ge=50, le=110)
    current_corpus: float = Field(0.0, ge=0)
    monthly_contribution: float = Field(0.0, ge=0)
    current_monthly_expenses: float = Field(..., ge=0)


class TaxCompareRequest(BaseModel):
    gross_salary_income: float = Field(..., ge=0)
    financial_year: str = "FY 2025-26"
    deductions_80c: float = Field(0.0, ge=0)
    deductions_80d: float = Field(0.0, ge=0)
    hra_exemption: float = Field(0.0, ge=0)
    other_deductions: float = Field(0.0, ge=0)
    is_salaried: bool = True


@router.post("/personal-inflation")
def calculate_personal_inflation(req: PersonalInflationRequest):
    res = EconomicIntelligenceEngine.compute_personal_inflation(
        spending_by_category=req.spending_by_category,
        category_inflation_rates=req.category_inflation_rates,
    )
    return asdict(res)


@router.post("/forecast/future-cost")
def forecast_future_cost(req: FutureCostRequest):
    try:
        res = ForecastingEngine.estimate_future_cost(
            present_cost=req.present_cost,
            years=req.years,
            annual_inflation=req.annual_inflation,
            period_inflations=req.period_inflations,
            category=req.category,
            geography=req.geography,
        )
        return asdict(res)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/forecast/housing-affordability")
def forecast_housing_affordability(req: HousingAffordabilityRequest):
    res = ForecastingEngine.assess_housing_affordability(
        property_cost=req.property_cost,
        down_payment=req.down_payment,
        annual_interest_rate=req.annual_interest_rate,
        tenure_years=req.tenure_years,
        monthly_income=req.monthly_income,
        existing_monthly_expenses=req.existing_monthly_expenses,
        existing_monthly_emi=req.existing_monthly_emi,
        emergency_fund=req.emergency_fund,
    )
    return asdict(res)


@router.post("/forecast/retirement")
def forecast_retirement(req: RetirementRequest):
    scenarios = ForecastingEngine.run_default_retirement_scenarios(
        current_age=req.current_age,
        retirement_age=req.retirement_age,
        life_expectancy=req.life_expectancy,
        current_corpus=req.current_corpus,
        monthly_contribution=req.monthly_contribution,
        current_monthly_expenses=req.current_monthly_expenses,
    )
    return {k: asdict(v) for k, v in scenarios.items()}


@router.post("/tax/compare")
def compare_tax_regimes(req: TaxCompareRequest):
    try:
        res = IndianTaxEngine.compare_regimes(
            gross_salary_income=req.gross_salary_income,
            financial_year=req.financial_year,
            deductions_80c=req.deductions_80c,
            deductions_80d=req.deductions_80d,
            hra_exemption=req.hra_exemption,
            other_deductions=req.other_deductions,
            is_salaried=req.is_salaried,
        )
        return asdict(res)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/admin/status")
def operational_status():
    """Operational diagnostics for LLM, Embeddings, and Tax Rule versions."""
    gemini_configured = bool(settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("sk-dummy"))
    openai_configured = bool(settings.OPENAI_API_KEY and not settings.OPENAI_API_KEY.startswith("sk-dummy"))
    groq_configured = bool(settings.GROQ_API_KEY and not settings.GROQ_API_KEY.startswith("sk-dummy"))
    return {
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
        "providers_configured": {
            "gemini": gemini_configured,
            "openai": openai_configured,
            "groq": groq_configured,
        },
        "embeddings_configured": gemini_configured or openai_configured,
        "tax_rule_versions": [f"{fy}:{reg}" for (fy, reg) in TAX_RULES_REGISTRY.keys()],
    }
