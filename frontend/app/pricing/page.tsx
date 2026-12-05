"use client";

import React, { useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { SummaryCard } from "@/components/SummaryCard";
import {
  ApiClientError,
  calculatePricing,
  listBonds,
  listPricingHistory,
} from "@/lib/api-client";
import { SAMPLE_BONDS } from "@/lib/sample-data";
import type {
  BondRecord,
  CompoundingConvention,
  CouponFrequency,
  DayCountConvention,
  PricingCalculationResult,
  PricingHistoryItem,
} from "@/types/api";

const COMPOUNDING_OPTIONS: CompoundingConvention[] = [
  "PERIODIC",
  "SEMI_ANNUAL",
  "ANNUAL",
  "QUARTERLY",
  "MONTHLY",
  "CONTINUOUS",
];

const DAY_COUNTS: DayCountConvention[] = [
  "ACT/ACT_ICMA",
  "ACT/ACT_ISDA",
  "ACT/360",
  "ACT/365",
  "US_30/360",
  "30E/360",
];

const FREQUENCIES: CouponFrequency[] = [
  "ANNUAL",
  "SEMI_ANNUAL",
  "QUARTERLY",
  "MONTHLY",
  "ZERO",
];

export default function PricingWorkspacePage() {
  const [dbBonds, setDbBonds] = useState<BondRecord[]>([]);
  const [dbConfigured, setDbConfigured] = useState(false);
  const [history, setHistory] = useState<PricingHistoryItem[]>([]);

  const [sourceMode, setSourceMode] = useState<"SAMPLE_OR_DB" | "CUSTOM">(
    "SAMPLE_OR_DB"
  );
  const [selectedBondId, setSelectedBondId] = useState(SAMPLE_BONDS[0].id);

  // Custom inline bond fields (also editable for quick convention testing)
  const [customBond, setCustomBond] = useState({
    isin_or_code: "CUSTOM-2031",
    issuer: "Custom Inline Bond",
    face_value: "1000.00",
    coupon_rate: "0.0750",
    issue_date: "2025-01-15",
    maturity_date: "2031-01-15",
    coupon_frequency: "SEMI_ANNUAL" as CouponFrequency,
    day_count_convention: "ACT/ACT_ICMA" as DayCountConvention,
    currency: "INR",
  });

  const [settlementDate, setSettlementDate] = useState("2026-12-04");
  const [inputMode, setInputMode] = useState<"YIELD_TO_PRICE" | "PRICE_TO_YTM">(
    "YIELD_TO_PRICE"
  );
  const [marketYield, setMarketYield] = useState("0.0705");
  const [targetCleanPrice, setTargetCleanPrice] = useState("1000.00");
  const [compounding, setCompounding] =
    useState<CompoundingConvention>("PERIODIC");
  const [persistResult, setPersistResult] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PricingCalculationResult | null>(null);

  useEffect(() => {
    let active = true;
    listBonds()
      .then((res) => {
        if (!active) return;
        setDbConfigured(true);
        setDbBonds(res.items);
        if (res.items.length > 0) {
          setSelectedBondId(res.items[0].id);
          if (res.items[0].default_market_yield) {
            setMarketYield(res.items[0].default_market_yield);
          }
        }
        return listPricingHistory(10).then((hist) => {
          if (active) setHistory(hist.items);
        });
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiClientError && err.code === "database_not_configured") {
          setDbConfigured(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const availableBonds = dbBonds.length > 0 ? dbBonds : SAMPLE_BONDS;
  const selectedBond =
    availableBonds.find((b) => b.id === selectedBondId) ?? availableBonds[0];
  const isPersistedDbBond = dbBonds.some((b) => b.id === selectedBond?.id);

  async function handleCalculate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const useDbBondId =
        sourceMode === "SAMPLE_OR_DB" && isPersistedDbBond ? selectedBond.id : null;

      const inlineBondPayload =
        useDbBondId === null
          ? sourceMode === "CUSTOM"
            ? customBond
            : {
                isin_or_code: selectedBond.isin_or_code,
                issuer: selectedBond.issuer,
                face_value: selectedBond.face_value,
                coupon_rate: selectedBond.coupon_rate,
                issue_date: selectedBond.issue_date,
                maturity_date: selectedBond.maturity_date,
                coupon_frequency: selectedBond.coupon_frequency,
                day_count_convention: selectedBond.day_count_convention,
                currency: selectedBond.currency,
              }
          : null;

      const priced = await calculatePricing({
        bond_id: useDbBondId,
        bond: inlineBondPayload,
        settlement_date: settlementDate,
        input_mode: inputMode,
        market_yield: inputMode === "YIELD_TO_PRICE" ? marketYield.trim() : null,
        target_clean_price:
          inputMode === "PRICE_TO_YTM" ? targetCleanPrice.trim() : null,
        compounding_convention: compounding,
        persist: persistResult && dbConfigured,
      });

      setResult(priced);
      if (priced.persisted && dbConfigured) {
        const hist = await listPricingHistory(10);
        setHistory(hist.items);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Pricing calculation failed."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-6 xl:grid-cols-12">
        <form
          onSubmit={(e) => void handleCalculate(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs xl:col-span-4"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Valuation Parameters
            </h2>
            <StatusBadge label="PYTHON DECIMAL" tone="emerald" />
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <button
              type="button"
              onClick={() => setSourceMode("SAMPLE_OR_DB")}
              className={`rounded-lg border px-3 py-2 font-medium ${
                sourceMode === "SAMPLE_OR_DB"
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {dbBonds.length > 0 ? "DB Bonds" : "Sample Bonds"}
            </button>
            <button
              type="button"
              onClick={() => setSourceMode("CUSTOM")}
              className={`rounded-lg border px-3 py-2 font-medium ${
                sourceMode === "CUSTOM"
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Custom Inline Bond
            </button>
          </div>

          {sourceMode === "SAMPLE_OR_DB" ? (
            <>
              <label className="block space-y-1 text-xs">
                <span className="font-semibold text-slate-700">
                  Select Bond ({dbBonds.length > 0 ? "PostgreSQL" : "Sample"})
                </span>
                <select
                  value={selectedBond.id}
                  onChange={(e) => {
                    const next = availableBonds.find(
                      (b) => b.id === e.target.value
                    );
                    setSelectedBondId(e.target.value);
                    if (next?.default_market_yield) {
                      setMarketYield(next.default_market_yield);
                    }
                  }}
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-900"
                >
                  {availableBonds.map((bond) => (
                    <option key={bond.id} value={bond.id}>
                      {bond.isin_or_code} — {bond.issuer}
                    </option>
                  ))}
                </select>
              </label>

              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-500">Face / Coupon</span>
                  <span className="font-mono font-medium text-slate-800">
                    {selectedBond.currency} {selectedBond.face_value} @{" "}
                    {(Number(selectedBond.coupon_rate) * 100).toFixed(2)}%
                  </span>
                </div>
                <div className="mt-1 flex justify-between">
                  <span className="text-slate-500">Convention</span>
                  <span className="font-mono font-medium text-slate-800">
                    {selectedBond.day_count_convention} ({selectedBond.coupon_frequency})
                  </span>
                </div>
                <div className="mt-1 flex justify-between">
                  <span className="text-slate-500">Dates</span>
                  <span className="font-mono font-medium text-slate-800">
                    {selectedBond.issue_date} → {selectedBond.maturity_date}
                  </span>
                </div>
              </div>
            </>
          ) : (
            <div className="space-y-2.5 rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Code
                  </span>
                  <input
                    type="text"
                    value={customBond.isin_or_code}
                    onChange={(e) =>
                      setCustomBond({ ...customBond, isin_or_code: e.target.value })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Face Value
                  </span>
                  <input
                    type="text"
                    value={customBond.face_value}
                    onChange={(e) =>
                      setCustomBond({ ...customBond, face_value: e.target.value })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  />
                </label>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Coupon Rate (Dec)
                  </span>
                  <input
                    type="text"
                    value={customBond.coupon_rate}
                    onChange={(e) =>
                      setCustomBond({ ...customBond, coupon_rate: e.target.value })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Frequency
                  </span>
                  <select
                    value={customBond.coupon_frequency}
                    onChange={(e) =>
                      setCustomBond({
                        ...customBond,
                        coupon_frequency: e.target.value as CouponFrequency,
                      })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  >
                    {FREQUENCIES.map((f) => (
                      <option key={f} value={f}>
                        {f}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Issue Date
                  </span>
                  <input
                    type="date"
                    value={customBond.issue_date}
                    onChange={(e) =>
                      setCustomBond({ ...customBond, issue_date: e.target.value })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-600">
                    Maturity Date
                  </span>
                  <input
                    type="date"
                    value={customBond.maturity_date}
                    onChange={(e) =>
                      setCustomBond({
                        ...customBond,
                        maturity_date: e.target.value,
                      })
                    }
                    className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                  />
                </label>
              </div>
              <label className="block space-y-1">
                <span className="text-[11px] font-semibold text-slate-600">
                  Day Count Convention
                </span>
                <select
                  value={customBond.day_count_convention}
                  onChange={(e) =>
                    setCustomBond({
                      ...customBond,
                      day_count_convention: e.target.value as DayCountConvention,
                    })
                  }
                  className="w-full rounded border border-slate-200 bg-white px-2 py-1.5 font-mono"
                >
                  {DAY_COUNTS.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Settlement Date</span>
            <input
              type="date"
              value={settlementDate}
              onChange={(e) => setSettlementDate(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            />
          </label>

          <div className="space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Valuation Mode</span>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setInputMode("YIELD_TO_PRICE")}
                className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                  inputMode === "YIELD_TO_PRICE"
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                Yield → Price
              </button>
              <button
                type="button"
                onClick={() => setInputMode("PRICE_TO_YTM")}
                className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                  inputMode === "PRICE_TO_YTM"
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                Price → YTM
              </button>
            </div>
          </div>

          {inputMode === "YIELD_TO_PRICE" ? (
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-slate-700">
                Market Yield (Decimal, e.g. 0.0705 = 7.05%)
              </span>
              <input
                type="text"
                value={marketYield}
                onChange={(e) => setMarketYield(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
              />
            </label>
          ) : (
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-slate-700">
                Target Clean Price
              </span>
              <input
                type="text"
                value={targetCleanPrice}
                onChange={(e) => setTargetCleanPrice(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
              />
            </label>
          )}

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">
              Compounding Convention
            </span>
            <select
              value={compounding}
              onChange={(e) =>
                setCompounding(e.target.value as CompoundingConvention)
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            >
              {COMPOUNDING_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={persistResult && dbConfigured}
              disabled={!dbConfigured}
              onChange={(e) => setPersistResult(e.target.checked)}
              className="rounded border-slate-300"
            />
            <span>
              Save valuation & schedule to PostgreSQL{" "}
              {!dbConfigured && "(requires DATABASE_URL)"}
            </span>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {loading ? "Computing in Python Decimal..." : "Calculate Valuation"}
          </button>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs leading-relaxed text-rose-800">
              {error}
            </div>
          )}
        </form>

        <div className="space-y-6 xl:col-span-8">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <SummaryCard
              title="Clean Price"
              value={result ? `${result.currency} ${Number(result.clean_price).toFixed(4)}` : "—"}
              subtitle={result ? `Exact: ${result.clean_price}` : "Dirty Price minus Accrued Interest"}
              badge={
                <StatusBadge
                  label={result ? "COMPUTED" : "READY"}
                  tone={result ? "emerald" : "neutral"}
                />
              }
            />
            <SummaryCard
              title="Dirty Price"
              value={result ? `${result.currency} ${Number(result.dirty_price).toFixed(4)}` : "—"}
              subtitle={result ? `Exact: ${result.dirty_price}` : "Sum of discounted future cash flows"}
            />
            <SummaryCard
              title="Accrued Interest"
              value={result ? `${result.currency} ${Number(result.accrued_interest).toFixed(4)}` : "—"}
              subtitle={result ? `Exact: ${result.accrued_interest}` : "Period day-count accrual"}
            />
            <SummaryCard
              title="Yield to Maturity"
              value={result ? `${(Number(result.ytm) * 100).toFixed(4)}%` : "—"}
              subtitle={
                result
                  ? `Compounding: ${result.compounding_convention} (${result.computation_time_us} μs)`
                  : `Compounding: ${compounding}`
              }
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <SummaryCard
              title="Macaulay Duration"
              value={result ? `${Number(result.macaulay_duration).toFixed(4)} yrs` : "—"}
              subtitle="PV-weighted time to cash flows"
            />
            <SummaryCard
              title="Modified Duration"
              value={result ? Number(result.modified_duration).toFixed(4) : "—"}
              subtitle="First-order yield sensitivity"
            />
            <SummaryCard
              title="Convexity"
              value={result ? Number(result.convexity).toFixed(4) : "—"}
              subtitle="Second-order curvature term"
            />
            <SummaryCard
              title="DV01"
              value={result ? `${result.currency} ${Number(result.dv01).toFixed(4)}` : "—"}
              subtitle="Price impact per 1 bp shift"
            />
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Cash-Flow Schedule & Present Value Breakdown
                </h3>
                <p className="text-xs text-slate-500">
                  {result
                    ? result.schedule_convention_note
                    : "Click Calculate Valuation to generate future coupons, discount factors, and PVs."}
                </p>
              </div>
              {result && (
                <StatusBadge
                  label={`${result.cash_flows.length} PERIODS`}
                  tone="sky"
                />
              )}
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="pb-2 pr-3 font-semibold">#</th>
                    <th className="pb-2 pr-3 font-semibold">Accrual Start</th>
                    <th className="pb-2 pr-3 font-semibold">Payment Date</th>
                    <th className="pb-2 pr-3 font-semibold">DCF</th>
                    <th className="pb-2 pr-3 font-semibold">Coupon</th>
                    <th className="pb-2 pr-3 font-semibold">Principal</th>
                    <th className="pb-2 pr-3 font-semibold">Total CF</th>
                    <th className="pb-2 pr-3 font-semibold">Discount Factor</th>
                    <th className="pb-2 font-semibold">Present Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                  {!result ? (
                    <tr>
                      <td
                        colSpan={9}
                        className="py-10 text-center font-sans text-xs text-slate-500"
                      >
                        Run a valuation to inspect every cash flow, year
                        fraction, discount factor, and present value computed in
                        Python Decimal.
                      </td>
                    </tr>
                  ) : (
                    result.cash_flows.map((cf) => (
                      <tr key={cf.period_index} className="hover:bg-slate-50/70">
                        <td className="py-2.5 pr-3 text-slate-700">
                          {cf.period_index}{" "}
                          {cf.is_stub && (
                            <span className="ml-1 rounded bg-amber-100 px-1 py-0.5 font-sans text-[10px] font-semibold text-amber-800">
                              STUB
                            </span>
                          )}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600">
                          {cf.accrual_start_date}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-900">
                          {cf.payment_date}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600">
                          {Number(cf.day_count_fraction).toFixed(6)}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-700">
                          {Number(cf.coupon_amount).toFixed(4)}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-700">
                          {Number(cf.principal_amount).toFixed(2)}
                        </td>
                        <td className="py-2.5 pr-3 font-semibold text-slate-900">
                          {Number(cf.total_cash_flow).toFixed(4)}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600">
                          {Number(cf.discount_factor).toFixed(8)}
                        </td>
                        <td className="py-2.5 font-semibold text-sky-800">
                          {Number(cf.present_value).toFixed(4)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Yield-Shift Price Sensitivity Grid
                </h3>
                <p className="text-xs text-slate-500">
                  Full Decimal repricing vs. Duration + Convexity Taylor
                  approximation
                </p>
              </div>
              {result && <StatusBadge label="PARALLEL SHOCKS" tone="sky" />}
            </div>

            {!result ? (
              <p className="py-8 text-center text-xs text-slate-500">
                Parallel yield shock results (-200 bp to +200 bp) will populate
                after calculation.
              </p>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                      <th className="pb-2 pr-3 font-semibold">Shock (bps)</th>
                      <th className="pb-2 pr-3 font-semibold">Shifted Yield</th>
                      <th className="pb-2 pr-3 font-semibold">Dirty Price</th>
                      <th className="pb-2 pr-3 font-semibold">Clean Price</th>
                      <th className="pb-2 pr-3 font-semibold">Exact ΔDirty</th>
                      <th className="pb-2 font-semibold">Taylor Approx Δ</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                    {result.sensitivity_profile.map((pt) => (
                      <tr key={pt.shift_bps} className="hover:bg-slate-50/70">
                        <td className="py-2 pr-3 font-semibold text-slate-900">
                          {pt.shift_bps > 0 ? `+${pt.shift_bps}` : pt.shift_bps}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          {(Number(pt.shifted_yield) * 100).toFixed(2)}%
                        </td>
                        <td className="py-2 pr-3 text-slate-900">
                          {Number(pt.dirty_price).toFixed(4)}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          {Number(pt.clean_price).toFixed(4)}
                        </td>
                        <td
                          className={`py-2 pr-3 font-semibold ${
                            Number(pt.dirty_price_change) >= 0
                              ? "text-emerald-700"
                              : "text-rose-700"
                          }`}
                        >
                          {Number(pt.dirty_price_change) >= 0 ? "+" : ""}
                          {Number(pt.dirty_price_change).toFixed(4)}
                        </td>
                        <td className="py-2 text-slate-600">
                          {Number(pt.taylor_approx_change) >= 0 ? "+" : ""}
                          {Number(pt.taylor_approx_change).toFixed(4)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {history.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="border-b border-slate-100 pb-3 text-sm font-semibold text-slate-900">
                Recent Persisted Runs (PostgreSQL)
              </h3>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                      <th className="pb-2 pr-3 font-semibold">Bond</th>
                      <th className="pb-2 pr-3 font-semibold">Settle</th>
                      <th className="pb-2 pr-3 font-semibold">Clean</th>
                      <th className="pb-2 pr-3 font-semibold">Dirty</th>
                      <th className="pb-2 pr-3 font-semibold">YTM</th>
                      <th className="pb-2 font-semibold">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                    {history.map((h) => (
                      <tr key={h.result_id}>
                        <td className="py-2 pr-3 font-semibold text-slate-900">
                          {h.bond_identifier}
                        </td>
                        <td className="py-2 pr-3 text-slate-600">
                          {h.settlement_date}
                        </td>
                        <td className="py-2 pr-3 text-slate-800">
                          {Number(h.clean_price).toFixed(4)}
                        </td>
                        <td className="py-2 pr-3 text-slate-800">
                          {Number(h.dirty_price).toFixed(4)}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          {(Number(h.ytm) * 100).toFixed(3)}%
                        </td>
                        <td className="py-2 text-slate-500">
                          {h.computation_time_us} μs
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
