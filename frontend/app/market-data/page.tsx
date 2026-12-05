"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiClientError,
  createMarketData,
  listMarketData,
} from "@/lib/api-client";
import { SAMPLE_MARKET_DATA } from "@/lib/sample-data";
import type {
  MarketDataCreatePayload,
  MarketDataSnapshot,
  MarketDataSource,
} from "@/types/api";

export default function MarketDataPage() {
  const [sourceFilter, setSourceFilter] = useState<"ALL" | MarketDataSource>("ALL");
  const [dbRows, setDbRows] = useState<MarketDataSnapshot[]>([]);
  const [dbConfigured, setDbConfigured] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [form, setForm] = useState<MarketDataCreatePayload>({
    valuation_date: "2026-12-04",
    instrument_or_tenor: "10Y Sovereign Benchmark",
    currency: "INR",
    market_yield: "0.0705",
    reference_rate_name: "Repo Rate",
    reference_rate_value: "0.0650",
    data_source: "SYNTHETIC",
    source_notes: "Explicitly labelled scenario input.",
  });

  const loadSnapshots = useCallback(() => {
    setLoading(true);
    listMarketData()
      .then((res) => {
        setDbRows(res.items);
        setDbConfigured(true);
        setError(null);
      })
      .catch((err: unknown) => {
        if (err instanceof ApiClientError && err.code === "database_not_configured") {
          setDbConfigured(false);
          setDbRows([]);
          setError(err.message);
        } else {
          setError(
            err instanceof Error ? err.message : "Failed to load market data."
          );
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let active = true;
    listMarketData()
      .then((res) => {
        if (!active) return;
        setDbRows(res.items);
        setDbConfigured(true);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiClientError && err.code === "database_not_configured") {
          setDbConfigured(false);
          setDbRows([]);
          setError(err.message);
        } else {
          setError(
            err instanceof Error ? err.message : "Failed to load market data."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const displayedRows = useMemo(() => {
    const base = dbConfigured ? dbRows : SAMPLE_MARKET_DATA;
    if (sourceFilter === "ALL") return base;
    return base.filter((row) => row.data_source === sourceFilter);
  }, [dbConfigured, dbRows, sourceFilter]);

  async function handleCreateSnapshot(e: React.FormEvent) {
    e.preventDefault();
    setSuccess(null);
    setError(null);
    try {
      const created = await createMarketData({
        ...form,
        currency: form.currency.trim().toUpperCase(),
        reference_rate_name: form.reference_rate_name?.trim() || null,
        reference_rate_value: form.reference_rate_value?.trim() || null,
        source_notes: form.source_notes?.trim() || null,
      });
      setSuccess(`Saved ${created.instrument_or_tenor} (${created.data_source}).`);
      loadSnapshots();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to create market snapshot."
      );
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-sky-200 bg-sky-50/70 px-5 py-4 text-xs leading-relaxed text-sky-950">
        <p className="font-semibold">Market Data Provenance Policy</p>
        <p className="mt-1">
          Every market yield and reference rate is tagged as{" "}
          <span className="font-mono font-semibold">ACTUAL</span>,{" "}
          <span className="font-mono font-semibold">SAMPLE</span>, or{" "}
          <span className="font-mono font-semibold">SYNTHETIC</span>. Sample and
          synthetic records are never represented as live market feeds.
          {!dbConfigured &&
            " (Database unconfigured: showing labelled local preview entries.)"}
        </p>
      </div>

      {success && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-3 text-xs text-emerald-800">
          {success}
        </div>
      )}

      {dbConfigured && error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={(e) => void handleCreateSnapshot(e)}
          className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-4"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Record Market Snapshot
            </h2>
            <StatusBadge
              label={dbConfigured ? "POSTGRESQL" : "DB UNSET"}
              tone={dbConfigured ? "emerald" : "amber"}
            />
          </div>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Valuation Date</span>
            <input
              type="date"
              value={form.valuation_date}
              onChange={(e) =>
                setForm({ ...form, valuation_date: e.target.value })
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            />
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Instrument / Tenor</span>
            <input
              type="text"
              value={form.instrument_or_tenor}
              onChange={(e) =>
                setForm({ ...form, instrument_or_tenor: e.target.value })
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs"
            />
          </label>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <label className="space-y-1">
              <span className="font-semibold text-slate-700">Currency</span>
              <input
                type="text"
                maxLength={3}
                value={form.currency}
                onChange={(e) =>
                  setForm({ ...form, currency: e.target.value.toUpperCase() })
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
              />
            </label>
            <label className="space-y-1">
              <span className="font-semibold text-slate-700">Market Yield</span>
              <input
                type="text"
                value={form.market_yield}
                onChange={(e) =>
                  setForm({ ...form, market_yield: e.target.value })
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
              />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <label className="space-y-1">
              <span className="font-semibold text-slate-700">Ref Rate Name</span>
              <input
                type="text"
                value={form.reference_rate_name ?? ""}
                onChange={(e) =>
                  setForm({ ...form, reference_rate_name: e.target.value })
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs"
              />
            </label>
            <label className="space-y-1">
              <span className="font-semibold text-slate-700">Ref Rate Value</span>
              <input
                type="text"
                value={form.reference_rate_value ?? ""}
                onChange={(e) =>
                  setForm({ ...form, reference_rate_value: e.target.value })
                }
                className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
              />
            </label>
          </div>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Data Source Tag</span>
            <select
              value={form.data_source}
              onChange={(e) =>
                setForm({
                  ...form,
                  data_source: e.target.value as MarketDataSource,
                })
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            >
              <option value="SYNTHETIC">SYNTHETIC</option>
              <option value="SAMPLE">SAMPLE</option>
              <option value="ACTUAL">ACTUAL</option>
            </select>
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">Source Notes</span>
            <textarea
              rows={2}
              value={form.source_notes ?? ""}
              onChange={(e) =>
                setForm({ ...form, source_notes: e.target.value })
              }
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs"
            />
          </label>

          <button
            type="submit"
            disabled={!dbConfigured}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {dbConfigured
              ? "Save Market Snapshot"
              : "Configure DATABASE_URL to Save"}
          </button>
        </form>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Yield & Reference Rate Snapshots
              </h2>
              <p className="text-xs text-slate-500">
                Showing {displayedRows.length} snapshot(s)
              </p>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {(["ALL", "ACTUAL", "SAMPLE", "SYNTHETIC"] as const).map((src) => (
                <button
                  key={src}
                  type="button"
                  onClick={() => setSourceFilter(src)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                    sourceFilter === src
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {src}
                </button>
              ))}
            </div>
          </div>

          {loading ? (
            <p className="py-12 text-center text-xs text-slate-500">
              Loading market snapshots...
            </p>
          ) : displayedRows.length === 0 ? (
            <div className="py-12 text-center">
              <p className="text-sm font-medium text-slate-700">
                No {sourceFilter} market snapshots found
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Record a snapshot using the form or switch the provenance filter.
              </p>
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="pb-2.5 pr-4 font-semibold">Date</th>
                    <th className="pb-2.5 pr-4 font-semibold">Instrument</th>
                    <th className="pb-2.5 pr-4 font-semibold">Yield</th>
                    <th className="pb-2.5 pr-4 font-semibold">Reference</th>
                    <th className="pb-2.5 pr-4 font-semibold">Provenance</th>
                    <th className="pb-2.5 font-semibold">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {displayedRows.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50/70">
                      <td className="py-3 pr-4 font-mono text-slate-700">
                        {item.valuation_date}
                      </td>
                      <td className="py-3 pr-4 font-medium text-slate-900">
                        {item.instrument_or_tenor}{" "}
                        <span className="font-mono text-slate-400">
                          ({item.currency})
                        </span>
                      </td>
                      <td className="py-3 pr-4 font-mono font-semibold tabular-nums text-slate-900">
                        {item.market_yield}
                      </td>
                      <td className="py-3 pr-4 font-mono tabular-nums text-slate-700">
                        {item.reference_rate_name
                          ? `${item.reference_rate_name}: ${item.reference_rate_value ?? "—"}`
                          : "—"}
                      </td>
                      <td className="py-3 pr-4">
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
                      </td>
                      <td className="py-3 text-slate-500">
                        {item.source_notes ?? "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
