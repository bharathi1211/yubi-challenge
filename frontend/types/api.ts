export type DayCountConvention =
  | "ACT/ACT_ICMA"
  | "ACT/ACT_ISDA"
  | "ACT/360"
  | "ACT/365"
  | "US_30/360"
  | "30E/360";

export type CouponFrequency =
  | "ANNUAL"
  | "SEMI_ANNUAL"
  | "QUARTERLY"
  | "MONTHLY"
  | "ZERO";

export type CompoundingConvention =
  | "PERIODIC"
  | "ANNUAL"
  | "SEMI_ANNUAL"
  | "QUARTERLY"
  | "MONTHLY"
  | "CONTINUOUS";

export type ElasticityModelType = "ISOELASTIC" | "LINEAR";

export type MarketDataSource = "ACTUAL" | "SAMPLE" | "SYNTHETIC";

export type DatabaseStatus = "not_configured" | "connected" | "error";

export interface HealthModuleStatus {
  api: "ready";
  pricing_engine: "pending_implementation" | "ready";
  database: DatabaseStatus;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp_utc: string;
  modules: HealthModuleStatus;
  database_detail?: string | null;
}

export type ConnectionPhase = "loading" | "connected" | "error";

export interface BackendConnectionState {
  phase: ConnectionPhase;
  data: HealthResponse | null;
  error: string | null;
  lastCheckedAt: string | null;
}

export interface BondRecord {
  id: string;
  isin_or_code: string;
  issuer: string;
  face_value: string;
  coupon_rate: string;
  issue_date: string;
  dated_date?: string | null;
  first_coupon_date?: string | null;
  maturity_date: string;
  coupon_frequency: CouponFrequency;
  day_count_convention: DayCountConvention;
  currency: string;
  default_market_yield: string | null;
  data_origin: MarketDataSource;
  created_at?: string;
  updated_at?: string;
}

export interface BondCreatePayload {
  isin_or_code: string;
  issuer: string;
  face_value: string;
  coupon_rate: string;
  issue_date: string;
  dated_date?: string | null;
  first_coupon_date?: string | null;
  maturity_date: string;
  coupon_frequency: CouponFrequency;
  day_count_convention: DayCountConvention;
  currency: string;
  default_market_yield?: string | null;
  data_origin: MarketDataSource;
}

export interface BondListResponse {
  items: BondRecord[];
  total: number;
}

export interface MarketDataSnapshot {
  id: string;
  valuation_date: string;
  instrument_or_tenor: string;
  currency: string;
  market_yield: string;
  reference_rate_name: string | null;
  reference_rate_value: string | null;
  data_source: MarketDataSource;
  source_notes: string | null;
  created_at?: string;
}

export interface MarketDataCreatePayload {
  valuation_date: string;
  instrument_or_tenor: string;
  currency: string;
  market_yield: string;
  reference_rate_name?: string | null;
  reference_rate_value?: string | null;
  data_source: MarketDataSource;
  source_notes?: string | null;
}

export interface MarketDataListResponse {
  items: MarketDataSnapshot[];
  total: number;
}

export interface CashFlowRow {
  period_index: number;
  accrual_start_date: string;
  payment_date: string;
  day_count_fraction: string;
  coupon_amount: string;
  principal_amount: string;
  total_cash_flow: string;
  time_to_payment_years: string;
  discount_factor: string;
  present_value: string;
  is_stub: boolean;
}

export interface YieldShiftPoint {
  shift_bps: number;
  shifted_yield: string;
  dirty_price: string;
  clean_price: string;
  dirty_price_change: string;
  taylor_approx_change: string;
}

export interface PricingCalculateRequest {
  bond_id?: string | null;
  bond?: {
    isin_or_code: string;
    issuer: string;
    face_value: string;
    coupon_rate: string;
    issue_date: string;
    dated_date?: string | null;
    first_coupon_date?: string | null;
    maturity_date: string;
    coupon_frequency: CouponFrequency;
    day_count_convention: DayCountConvention;
    currency: string;
  } | null;
  settlement_date: string;
  input_mode: "YIELD_TO_PRICE" | "PRICE_TO_YTM";
  market_yield?: string | null;
  target_clean_price?: string | null;
  compounding_convention: CompoundingConvention;
  persist: boolean;
}

export interface PricingCalculationResult {
  request_id: string | null;
  result_id: string | null;
  persisted: boolean;
  bond_id: string | null;
  bond_identifier: string;
  currency: string;
  settlement_date: string;
  input_mode: "YIELD_TO_PRICE" | "PRICE_TO_YTM";
  compounding_convention: CompoundingConvention;
  compounding_frequency: number | null;
  dirty_price: string;
  clean_price: string;
  accrued_interest: string;
  ytm: string;
  macaulay_duration: string;
  modified_duration: string;
  convexity: string;
  dv01: string;
  cash_flows: CashFlowRow[];
  sensitivity_profile: YieldShiftPoint[];
  computation_time_us: number;
  schedule_convention_note: string;
}

export interface PricingHistoryItem {
  request_id: string;
  result_id: string;
  bond_id: string | null;
  bond_identifier: string;
  settlement_date: string;
  input_mode: string;
  compounding_convention: string;
  dirty_price: string;
  clean_price: string;
  accrued_interest: string;
  ytm: string;
  macaulay_duration: string;
  modified_duration: string;
  convexity: string;
  dv01: string;
  computation_time_us: number;
  created_at: string;
}

export interface PricingHistoryListResponse {
  items: PricingHistoryItem[];
  total: number;
}

export interface CashFlowScheduleResponse {
  pricing_result_id: string;
  items: CashFlowRow[];
}

export interface ElasticityAnalyzeRequest {
  model_type: ElasticityModelType;
  baseline_price: string;
  baseline_quantity: string;
  elasticity_coefficient: string;
  shock_pcts?: string[];
  data_classification: MarketDataSource;
  bond_id?: string | null;
  pricing_result_id?: string | null;
  persist: boolean;
}

export interface ElasticityPoint {
  price_shock_pct: string;
  price: string;
  estimated_quantity: string;
  quantity_pct_change: string;
  point_elasticity: string;
  notional_uptake: string;
}

export interface ElasticityAnalyzeResponse {
  scenario_id: string | null;
  persisted: boolean;
  model_type: ElasticityModelType;
  baseline_price: string;
  baseline_quantity: string;
  elasticity_coefficient: string;
  data_classification: MarketDataSource;
  assumptions: string;
  scenarios: ElasticityPoint[];
}

export interface ElasticityScenarioRecord {
  id: string;
  bond_id: string | null;
  pricing_result_id: string | null;
  model_type: string;
  baseline_price: string;
  baseline_quantity: string;
  elasticity_coefficient: string;
  data_classification: string;
  assumptions: string;
  scenario_points: Record<string, string>[];
  created_at: string;
}

export interface ElasticityScenarioListResponse {
  items: ElasticityScenarioRecord[];
  total: number;
}

export interface DashboardSummaryResponse {
  database_status: DatabaseStatus;
  database_message: string | null;
  bond_count: number;
  pricing_run_count: number;
  market_snapshot_count: number;
  elasticity_scenario_count: number;
  recent_bonds: BondRecord[];
  recent_pricing_runs: PricingHistoryItem[];
  recent_market_snapshots: MarketDataSnapshot[];
}
