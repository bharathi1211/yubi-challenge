"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useBackendHealth } from "@/components/BackendHealthContext";
import { StatusBadge } from "@/components/StatusBadge";
import { SummaryCard } from "@/components/SummaryCard";
import { fetchDashboardSummary } from "@/lib/api-client";
import { SAMPLE_BONDS, SAMPLE_MARKET_DATA } from "@/lib/sample-data";
import type { DashboardSummaryResponse } from "@/types/api";

export default function DashboardPage() {
  const { phase, data: healthData, lastCheckedAt, apiBaseUrl } = useBackendHealth();
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchDashboardSummary()
      .then((res) => {
        if (!active) return;
        setSummary(res);
        setSummaryError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setSummaryError(
          err instanceof Error ? err.message : "Failed to load dashboard summary"
        );
      })
      .finally(() => {
        if (active) setSummaryLoading(false);
      });
    return () => {
      active = false;
    };
  }, [phase]);

  const backendValue =
    phase === "loading"
      ? "Checking..."
      : phase === "connected"
        ? "Online"
        : "Offline";

  const backendTone =
    phase === "connected" ? "emerald" : phase === "error" ? "rose" : "amber";

  const dbConnected = summary?.database_status === "connected";
  const displayedBonds = dbConnected ? summary.recent_bonds : SAMPLE_BONDS;
  const displayedMarket = dbConnected
    ? summary.recent_market_snapshots
    : SAMPLE_MARKET_DATA;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Engine & Persistence Status
          </p>
          <p className="mt-1 text-sm text-slate-700">
            Pure Python{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-xs">
              Decimal
            </code>{" "}
            pricing engine is active.{" "}
            {dbConnected
              ? "Connected to PostgreSQL / Supabase persistence."
              : summary?.database_message ??
                "Configure DATABASE_URL in backend/.env to enable PostgreSQL persistence; stateless pricing and elasticity calculations remain available immediately."}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/bonds"
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Bond Registry
          </Link>
          <Link
            href="/pricing"
            className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Open Pricing Workspace
          </Link>
        </div>
      </div>

      {summaryError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-3 text-xs text-rose-800">
          {summaryError}
        </div>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryCard
          title="FastAPI Backend"
          value={backendValue}
          subtitle={
            healthData
              ? `Endpoint ${apiBaseUrl}/api/v1/health • Checked ${lastCheckedAt ?? "just now"}`
              : `Target: ${apiBaseUrl}/api/v1/health`
          }
          badge={
            <StatusBadge
              label={
                phase === "connected"
                  ? `v${healthData?.version ?? "0.1.0"}`
                  : phase.toUpperCase()
              }
              tone={backendTone}
              dot
            />
          }
        />

        <SummaryCard
          title="Stored Bonds"
          value={
            summaryLoading
              ? "Loading..."
              : dbConnected
                ? String(summary.bond_count)
                : "DB Unset"
          }
          subtitle={
            dbConnected
              ? "Registered instruments in PostgreSQL"
              : `${SAMPLE_BONDS.length} labelled sample instruments available for stateless pricing`
          }
          badge={
            <StatusBadge
              label={dbConnected ? "POSTGRESQL" : "SAMPLE PREVIEW"}
              tone={dbConnected ? "emerald" : "amber"}
            />
          }
        />

        <SummaryCard
          title="Persisted Pricing Runs"
          value={
            summaryLoading
              ? "Loading..."
              : dbConnected
                ? String(summary?.pricing_run_count ?? 0)
                : "0 DB"
          }
          subtitle="All pricing, YTM, duration, and convexity run on the Python Decimal engine"
          badge={<StatusBadge label="ENGINE READY" tone="emerald" />}
        />

        <SummaryCard
          title="Market Snapshots"
          value={
            summaryLoading
              ? "Loading..."
              : dbConnected
                ? String(summary?.market_snapshot_count ?? 0)
                : `${SAMPLE_MARKET_DATA.length} Ref`
          }
          subtitle={
            dbConnected
              ? "Stored snapshots tagged ACTUAL / SAMPLE / SYNTHETIC"
              : "Explicitly labelled sample & synthetic reference entries"
          }
          badge={
            <StatusBadge
              label={dbConnected ? "POSTGRESQL" : "SYNTHETIC / SAMPLE"}
              tone={dbConnected ? "emerald" : "sky"}
            />
          }
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                {dbConnected ? "Registered Bonds" : "Sample Bond Term Sheets"}
              </h2>
              <p className="text-xs text-slate-500">
                {dbConnected
                  ? "Live records loaded from PostgreSQL"
                  : "Sample instruments ready for stateless pricing (DB unconfigured)"}
              </p>
            </div>
            <Link
              href="/bonds"
              className="text-xs font-semibold text-sky-700 hover:text-sky-800"
            >
              Manage Bonds →
            </Link>
          </div>

          {displayedBonds.length === 0 ? (
            <p className="py-10 text-center text-xs text-slate-500">
              No bonds stored in PostgreSQL yet. Add one in the Bond Registry.
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="pb-2.5 pr-4 font-semibold">Identifier</th>
                    <th className="pb-2.5 pr-4 font-semibold">Issuer</th>
                    <th className="pb-2.5 pr-4 font-semibold">Coupon</th>
                    <th className="pb-2.5 pr-4 font-semibold">Convention</th>
                    <th className="pb-2.5 font-semibold">Origin</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {displayedBonds.map((bond) => (
                    <tr key={bond.id} className="hover:bg-slate-50/70">
                      <td className="py-3 pr-4 font-mono font-medium text-slate-900">
                        {bond.isin_or_code}
                      </td>
                      <td className="py-3 pr-4 text-slate-700">{bond.issuer}</td>
                      <td className="py-3 pr-4 font-mono tabular-nums text-slate-700">
                        {(Number(bond.coupon_rate) * 100).toFixed(2)}%{" "}
                        <span className="text-slate-400">
                          ({bond.coupon_frequency})
                        </span>
                      </td>
                      <td className="py-3 pr-4 font-mono text-slate-600">
                        {bond.day_count_convention}
                      </td>
                      <td className="py-3">
                        <StatusBadge
                          label={bond.data_origin}
                          tone={bond.data_origin === "ACTUAL" ? "emerald" : "amber"}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Backend Module Readiness
            </h2>
            <p className="text-xs text-slate-500">
              Reported by GET /api/v1/health
            </p>
          </div>

          <div className="mt-4 space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
              <span className="font-medium text-slate-700">FastAPI REST Layer</span>
              <StatusBadge
                label={healthData?.modules.api ?? (phase === "error" ? "offline" : "checking")}
                tone={healthData ? "emerald" : phase === "error" ? "rose" : "amber"}
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
              <span className="font-medium text-slate-700">
                Decimal Pricing Engine
              </span>
              <StatusBadge
                label={healthData?.modules.pricing_engine ?? "checking"}
                tone={healthData?.modules.pricing_engine === "ready" ? "emerald" : "neutral"}
              />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
              <span className="font-medium text-slate-700">
                Supabase PostgreSQL
              </span>
              <StatusBadge
                label={healthData?.modules.database ?? "checking"}
                tone={
                  healthData?.modules.database === "connected"
                    ? "emerald"
                    : healthData?.modules.database === "error"
                      ? "rose"
                      : "amber"
                }
              />
            </div>
          </div>

          <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <p className="text-xs font-semibold text-slate-800">
              Recent Pricing Activity
            </p>
            {summary && summary.recent_pricing_runs.length > 0 ? (
              <ul className="mt-2 space-y-2 text-xs">
                {summary.recent_pricing_runs.map((run) => (
                  <li
                    key={run.result_id}
                    className="flex items-center justify-between border-b border-slate-200/70 pb-1.5 last:border-b-0 last:pb-0"
                  >
                    <span className="font-mono font-medium text-slate-800">
                      {run.bond_identifier}
                    </span>
                    <span className="font-mono tabular-nums text-slate-600">
                      Dirty {Number(run.dirty_price).toFixed(4)}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-1 text-xs leading-relaxed text-slate-500">
                No persisted pricing runs recorded in PostgreSQL yet. Run a
                valuation in the{" "}
                <Link href="/pricing" className="font-semibold text-sky-700 underline">
                  Pricing Workspace
                </Link>
                .
              </p>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Market Data Overview
            </h2>
            <p className="text-xs text-slate-500">
              Reference rates and yield inputs — explicitly labelled by provenance
            </p>
          </div>
          <Link
            href="/market-data"
            className="text-xs font-semibold text-sky-700 hover:text-sky-800"
          >
            Inspect Market Data →
          </Link>
        </div>

        {displayedMarket.length === 0 ? (
          <p className="py-8 text-center text-xs text-slate-500">
            No market snapshots saved in PostgreSQL yet.
          </p>
        ) : (
          <div className="mt-4 grid gap-3 md:grid-cols-3">
            {displayedMarket.slice(0, 6).map((item) => (
              <div
                key={item.id}
                className="rounded-lg border border-slate-200 bg-slate-50/50 p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-700">
                    {item.currency} • {item.valuation_date}
                  </span>
                  <StatusBadge
                    label={item.data_source}
                    tone={
                      item.data_source === "ACTUAL"
                        ? "emerald"
                        : item.data_source === "SAMPLE"
                          ? "amber"
                          : "sky"
                    }
                  />
                </div>
                <p className="mt-2 text-sm font-semibold text-slate-900">
                  {item.instrument_or_tenor}
                </p>
                <div className="mt-2 flex items-baseline justify-between text-xs">
                  <span className="text-slate-500">Market Yield</span>
                  <span className="font-mono font-semibold text-slate-900 tabular-nums">
                    {item.market_yield}
                  </span>
                </div>
                {item.reference_rate_name && (
                  <div className="mt-1 flex items-baseline justify-between text-xs">
                    <span className="text-slate-500">{item.reference_rate_name}</span>
                    <span className="font-mono text-slate-700 tabular-nums">
                      {item.reference_rate_value ?? "—"}
                    </span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
