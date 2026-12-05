import type { BondRecord, MarketDataSnapshot } from "@/types/api";

/**
 * Clearly labelled sample term sheets and synthetic market inputs for UI scaffolding.
 * No calculated prices, yields, durations, or cash-flow schedules are stored or fabricated here.
 */
export const SAMPLE_BONDS: BondRecord[] = [
  {
    id: "sample-gsec-2034",
    isin_or_code: "IN0020240019",
    issuer: "Government of India (Sample G-Sec)",
    face_value: "1000.00",
    coupon_rate: "0.0718",
    issue_date: "2024-04-15",
    maturity_date: "2034-04-15",
    coupon_frequency: "SEMI_ANNUAL",
    day_count_convention: "ACT/ACT_ICMA",
    currency: "INR",
    default_market_yield: "0.0705",
    data_origin: "SAMPLE",
  },
  {
    id: "sample-corp-2029",
    isin_or_code: "INE001A07SAMPLE",
    issuer: "Sample AAA Infrastructure Finance Ltd.",
    face_value: "100000.00",
    coupon_rate: "0.0825",
    issue_date: "2024-06-30",
    maturity_date: "2029-06-30",
    coupon_frequency: "ANNUAL",
    day_count_convention: "ACT/365",
    currency: "INR",
    default_market_yield: "0.0810",
    data_origin: "SAMPLE",
  },
  {
    id: "sample-zero-2028",
    isin_or_code: "US912810SAMPLE",
    issuer: "Sample Sovereign Zero-Coupon Strip",
    face_value: "1000.00",
    coupon_rate: "0.0000",
    issue_date: "2025-01-15",
    maturity_date: "2028-01-15",
    coupon_frequency: "ZERO",
    day_count_convention: "ACT/ACT_ISDA",
    currency: "USD",
    default_market_yield: "0.0440",
    data_origin: "SAMPLE",
  },
];

export const SAMPLE_MARKET_DATA: MarketDataSnapshot[] = [
  {
    id: "mkt-sample-1",
    valuation_date: "2026-12-04",
    instrument_or_tenor: "10Y Sovereign Benchmark (Sample)",
    currency: "INR",
    market_yield: "0.0705",
    reference_rate_name: "Repo Reference (Sample)",
    reference_rate_value: "0.0650",
    data_source: "SAMPLE",
    source_notes:
      "Illustrative benchmark reference for UI scaffolding; not a live market feed.",
  },
  {
    id: "mkt-sample-2",
    valuation_date: "2026-12-04",
    instrument_or_tenor: "5Y AAA Corporate Curve (Synthetic)",
    currency: "INR",
    market_yield: "0.0810",
    reference_rate_name: "Overnight MIBOR (Sample)",
    reference_rate_value: "0.0665",
    data_source: "SYNTHETIC",
    source_notes:
      "Synthetic curve point constructed for sensitivity scenario testing.",
  },
  {
    id: "mkt-sample-3",
    valuation_date: "2026-12-04",
    instrument_or_tenor: "3Y USD Strip Reference (Synthetic)",
    currency: "USD",
    market_yield: "0.0440",
    reference_rate_name: "SOFR Proxy (Sample)",
    reference_rate_value: "0.0425",
    data_source: "SYNTHETIC",
    source_notes:
      "Synthetic reference rate used to demonstrate multi-currency zero-coupon conventions.",
  },
];
