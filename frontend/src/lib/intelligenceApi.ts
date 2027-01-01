import { apiGet, apiPost } from "./api";

export interface PersonalInflationResponse {
  personal_inflation_rate: number | null;
  coverage_ratio: number;
  incomplete_data: boolean;
  missing_categories: string[];
  category_contributions: Record<string, number>;
  is_official_cpi: boolean;
  methodology: string;
  limitations: string[];
}

export interface FutureCostResponse {
  present_cost: number;
  future_cost: number;
  years: number;
  category: string;
  geography: string;
  formula: string;
  assumptions: Record<string, unknown>;
  limitations: string[];
}

export interface HousingAffordabilityResponse {
  property_cost: number;
  down_payment: number;
  loan_amount: number;
  monthly_emi: number;
  post_loan_dti_pct: number;
  remaining_monthly_surplus: number;
  emergency_fund_after_down_payment: number;
  emergency_runway_months_after: number;
  stress_emi: number;
  stress_dti_pct: number;
  affordable: boolean;
  reasons: string[];
  limitations: string[];
}

export interface TaxBreakdown {
  financial_year: string;
  assessment_year: string;
  regime: string;
  gross_income: number;
  standard_deduction: number;
  chapter_via_deductions: number;
  taxable_income: number;
  tax_before_rebate: number;
  rebate_87a: number;
  marginal_relief: number;
  surcharge: number;
  cess: number;
  final_tax: number;
  effective_tax_rate_pct: number;
  source_reference: string;
  limitations: string[];
}

export interface TaxComparisonResponse {
  financial_year: string;
  assessment_year: string;
  old_regime: TaxBreakdown;
  new_regime: TaxBreakdown;
  recommended_regime: string;
  tax_savings: number;
  disclaimers: string[];
}

export async function calculatePersonalInflation(
  spending_by_category: Record<string, number>,
  category_inflation_rates: Record<string, number>
): Promise<PersonalInflationResponse> {
  const res = await apiPost("/api/v1/intelligence/personal-inflation", {
    spending_by_category,
    category_inflation_rates,
  });
  if (!res.ok) throw new Error("Failed to calculate personal inflation");
  return res.json();
}

export async function forecastFutureCost(payload: {
  present_cost: number;
  years: number;
  annual_inflation?: number;
  period_inflations?: number[];
  category?: string;
  geography?: string;
}): Promise<FutureCostResponse> {
  const res = await apiPost("/api/v1/intelligence/forecast/future-cost", payload);
  if (!res.ok) throw new Error("Failed to forecast future cost");
  return res.json();
}

export async function assessHousingAffordability(payload: {
  property_cost: number;
  down_payment: number;
  annual_interest_rate: number;
  tenure_years: number;
  monthly_income: number;
  existing_monthly_expenses: number;
  existing_monthly_emi?: number;
  emergency_fund?: number;
}): Promise<HousingAffordabilityResponse> {
  const res = await apiPost("/api/v1/intelligence/forecast/housing-affordability", payload);
  if (!res.ok) throw new Error("Failed to assess housing affordability");
  return res.json();
}

export async function forecastRetirement(payload: {
  current_age: number;
  retirement_age: number;
  life_expectancy?: number;
  current_corpus?: number;
  monthly_contribution?: number;
  current_monthly_expenses: number;
}) {
  const res = await apiPost("/api/v1/intelligence/forecast/retirement", payload);
  if (!res.ok) throw new Error("Failed to forecast retirement");
  return res.json();
}

export async function compareTaxRegimes(payload: {
  gross_salary_income: number;
  financial_year?: string;
  deductions_80c?: number;
  deductions_80d?: number;
  hra_exemption?: number;
  other_deductions?: number;
  is_salaried?: boolean;
}): Promise<TaxComparisonResponse> {
  const res = await apiPost("/api/v1/intelligence/tax/compare", payload);
  if (!res.ok) throw new Error("Failed to compare tax regimes");
  return res.json();
}

export async function getIntelligenceAdminStatus() {
  const res = await apiGet("/api/v1/intelligence/admin/status");
  if (!res.ok) throw new Error("Failed to fetch intelligence status");
  return res.json();
}
