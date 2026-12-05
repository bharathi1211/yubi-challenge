"use client";

import React, { useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  analyzeElasticity,
  ApiClientError,
  listElasticityScenarios,
} from "@/lib/api-client";
import type {
  ElasticityAnalyzeResponse,
  ElasticityModelType,
  ElasticityScenarioRecord,
} from "@/types/api";

export default function ElasticityPage() {
  const [modelType, setModelType] =
    useState<ElasticityModelType>("ISOELASTIC");
  const [baselinePrice, setBaselinePrice] = useState("1000.00");
  const [baselineQuantity, setBaselineQuantity] = useState("10000");
  const [elasticityCoeff, setElasticityCoeff] = useState("-1.25");
  const [persist, setPersist] = useState(false);

  const [dbConfigured, setDbConfigured] = useState(false);
  const [savedScenarios, setSavedScenarios] = useState<
    ElasticityScenarioRecord[]
  >([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ElasticityAnalyzeResponse | null>(null);

  useEffect(() => {
    let active = true;
    listElasticityScenarios(10)
      .then((res) => {
        if (!active) return;
        setDbConfigured(true);
        setSavedScenarios(res.items);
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

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const response = await analyzeElasticity({
        model_type: modelType,
        baseline_price: baselinePrice.trim(),
        baseline_quantity: baselineQuantity.trim(),
        elasticity_coefficient: elasticityCoeff.trim(),
        data_classification: "SYNTHETIC",
        persist: persist && dbConfigured,
      });
      setResult(response);
      if (response.persisted && dbConfigured) {
        const list = await listElasticityScenarios(10);
        setSavedScenarios(list.items);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to analyze elasticity."
      );
    } finally {
      setLoading(false);
    }
  }

  // Simple SVG demand curve polyline coordinates derived solely from backend scenario points
  const svgPoints = (() => {
    if (!result || result.scenarios.length < 2) return "";
    const prices = result.scenarios.map((s) => Number(s.price));
    const qtys = result.scenarios.map((s) => Number(s.estimated_quantity));
    const minP = Math.min(...prices);
    const maxP = Math.max(...prices);
    const minQ = 0;
    const maxQ = Math.max(...qtys, 1);
    const spanP = maxP - minP || 1;
    const spanQ = maxQ - minQ || 1;

    return result.scenarios
      .map((pt) => {
        const x = 30 + ((Number(pt.price) - minP) / spanP) * 340;
        const y = 135 - ((Number(pt.estimated_quantity) - minQ) / spanQ) * 110;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  })();

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-amber-200 bg-amber-50/70 px-5 py-4 text-xs leading-relaxed text-amber-950">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge label="SYNTHETIC DEMAND MODEL" tone="amber" />
          <span className="font-semibold">
            Distinct from Bond Yield Duration
          </span>
        </div>
        <p className="mt-1.5">
          Price elasticity of demand measures how investor quantity demanded{" "}
          <code className="rounded bg-amber-100 px-1 font-mono">Q(P)</code>{" "}
          responds to changes in bond price{" "}
          <code className="rounded bg-amber-100 px-1 font-mono">P</code>—not how
          bond price responds to yield (modified duration). Because real
          bid-book demand curves require proprietary auction data, scenario
          inputs here are explicitly tagged{" "}
          <code className="rounded bg-amber-100 px-1 font-mono">SYNTHETIC</code>.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={(e) => void handleAnalyze(e)}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Demand Model Configuration
            </h2>
            <StatusBadge label="PYTHON DECIMAL" tone="emerald" />
          </div>

          <div className="space-y-1 text-xs">
            <span className="font-semibold text-slate-700">
              Demand Function Specification
            </span>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setModelType("ISOELASTIC")}
                className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                  modelType === "ISOELASTIC"
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                Isoelastic
              </button>
              <button
                type="button"
                onClick={() => setModelType("LINEAR")}
                className={`rounded-lg border px-3 py-2 text-xs font-medium ${
                  modelType === "LINEAR"
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                Linear
              </button>
            </div>
          </div>

          <div className="rounded-lg border border-slate-100 bg-slate-50 p-3 font-mono text-[11px] text-slate-700">
            {modelType === "ISOELASTIC"
              ? "Q(P) = Q0 * (P / P0)^e_d   [constant point elasticity e_d]"
              : "Q(P) = max(0, Q0 + e_d * (Q0 / P0) * (P - P0))   [local elasticity at P0]"}
          </div>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">
              Baseline Bond Price P0 (Synthetic / Priced Value)
            </span>
            <input
              type="text"
              value={baselinePrice}
              onChange={(e) => setBaselinePrice(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            />
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">
              Baseline Quantity Demanded Q0 (Units, Synthetic)
            </span>
            <input
              type="text"
              value={baselineQuantity}
              onChange={(e) => setBaselineQuantity(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            />
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-slate-700">
              Elasticity Coefficient e_d (e.g. -1.25)
            </span>
            <input
              type="text"
              value={elasticityCoeff}
              onChange={(e) => setElasticityCoeff(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
            />
          </label>

          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={persist && dbConfigured}
              disabled={!dbConfigured}
              onChange={(e) => setPersist(e.target.checked)}
              className="rounded border-slate-300"
            />
            <span>
              Save scenario to PostgreSQL{" "}
              {!dbConfigured && "(requires DATABASE_URL)"}
            </span>
          </label>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {loading ? "Evaluating in Python Decimal..." : "Run Demand Scenario"}
          </button>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
              {error}
            </div>
          )}
        </form>

        <div className="space-y-6 lg:col-span-7">
          {result && svgPoints && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h3 className="text-sm font-semibold text-slate-900">
                  Demand Curve Q(P) — {result.model_type}
                </h3>
                <StatusBadge label={result.data_classification} tone="amber" />
              </div>
              <div className="mt-3">
                <svg
                  viewBox="0 0 400 160"
                  className="h-44 w-full rounded-lg border border-slate-100 bg-slate-50"
                  role="img"
                  aria-label="Demand curve chart"
                >
                  <line
                    x1="30"
                    y1="135"
                    x2="375"
                    y2="135"
                    stroke="#94a3b8"
                    strokeWidth="1"
                  />
                  <line
                    x1="30"
                    y1="20"
                    x2="30"
                    y2="135"
                    stroke="#94a3b8"
                    strokeWidth="1"
                  />
                  <polyline
                    fill="none"
                    stroke="#0284c7"
                    strokeWidth="2.5"
                    points={svgPoints}
                  />
                  <text x="180" y="152" fontSize="10" fill="#475569">
                    Bond Price P
                  </text>
                  <text x="6" y="14" fontSize="10" fill="#475569">
                    Q(P)
                  </text>
                </svg>
              </div>
              <p className="mt-2 text-xs text-slate-500">{result.assumptions}</p>
            </div>
          )}

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Scenario Output Table
                </h3>
                <p className="text-xs text-slate-500">
                  Estimated demand quantity, point elasticity, and notional uptake
                </p>
              </div>
              {result && (
                <StatusBadge
                  label={`${result.scenarios.length} SHOCKS`}
                  tone="sky"
                />
              )}
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="pb-2 pr-3 font-semibold">Shock (%)</th>
                    <th className="pb-2 pr-3 font-semibold">Bond Price P</th>
                    <th className="pb-2 pr-3 font-semibold">Est. Q(P)</th>
                    <th className="pb-2 pr-3 font-semibold">ΔQ (%)</th>
                    <th className="pb-2 pr-3 font-semibold">Point e_d</th>
                    <th className="pb-2 font-semibold">Notional (P×Q)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono tabular-nums">
                  {!result ? (
                    <tr>
                      <td
                        colSpan={6}
                        className="py-10 text-center font-sans text-xs text-slate-500"
                      >
                        Run a demand scenario to evaluate price shocks via the
                        Python Decimal backend.
                      </td>
                    </tr>
                  ) : (
                    result.scenarios.map((pt) => (
                      <tr key={pt.price_shock_pct} className="hover:bg-slate-50/70">
                        <td className="py-2 pr-3 font-semibold text-slate-900">
                          {Number(pt.price_shock_pct) > 0
                            ? `+${Number(pt.price_shock_pct).toFixed(1)}%`
                            : `${Number(pt.price_shock_pct).toFixed(1)}%`}
                        </td>
                        <td className="py-2 pr-3 text-slate-800">
                          {Number(pt.price).toFixed(2)}
                        </td>
                        <td className="py-2 pr-3 font-semibold text-sky-800">
                          {Number(pt.estimated_quantity).toFixed(2)}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          {Number(pt.quantity_pct_change).toFixed(2)}%
                        </td>
                        <td className="py-2 pr-3 text-slate-600">
                          {Number(pt.point_elasticity).toFixed(4)}
                        </td>
                        <td className="py-2 text-slate-800">
                          {Number(pt.notional_uptake).toFixed(2)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {savedScenarios.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="border-b border-slate-100 pb-3 text-sm font-semibold text-slate-900">
                Saved Scenarios (PostgreSQL)
              </h3>
              <ul className="mt-3 space-y-2 text-xs">
                {savedScenarios.map((sc) => (
                  <li
                    key={sc.id}
                    className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
                  >
                    <span className="font-mono font-medium text-slate-800">
                      {sc.model_type} • P0={Number(sc.baseline_price).toFixed(2)} • Q0=
                      {Number(sc.baseline_quantity).toFixed(0)} • e_d=
                      {Number(sc.elasticity_coefficient).toFixed(2)}
                    </span>
                    <StatusBadge label={sc.data_classification} tone="amber" />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
