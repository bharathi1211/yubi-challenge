"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { StatusBadge } from "@/components/StatusBadge";
import {
  ApiClientError,
  createBond,
  deleteBond,
  listBonds,
  updateBond,
} from "@/lib/api-client";
import { SAMPLE_BONDS } from "@/lib/sample-data";
import type {
  BondCreatePayload,
  BondRecord,
  CouponFrequency,
  DayCountConvention,
  MarketDataSource,
} from "@/types/api";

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

const ORIGINS: MarketDataSource[] = ["ACTUAL", "SAMPLE", "SYNTHETIC"];

const EMPTY_FORM: BondCreatePayload = {
  isin_or_code: "",
  issuer: "",
  face_value: "1000.00",
  coupon_rate: "0.0750",
  issue_date: "2026-01-15",
  maturity_date: "2031-01-15",
  coupon_frequency: "SEMI_ANNUAL",
  day_count_convention: "ACT/ACT_ICMA",
  currency: "INR",
  default_market_yield: "0.0725",
  data_origin: "SAMPLE",
};

export default function BondsPage() {
  const [bonds, setBonds] = useState<BondRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [dbConfigured, setDbConfigured] = useState(true);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string>("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState<BondCreatePayload>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);

  const loadBonds = useCallback((query?: string) => {
    setLoading(true);
    listBonds(query)
      .then((res) => {
        setBonds(res.items);
        setDbConfigured(true);
        setStatusError(null);
        if (res.items.length > 0) {
          setSelectedId((prev) => prev || res.items[0].id);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof ApiClientError && err.code === "database_not_configured") {
          setDbConfigured(false);
          setBonds([]);
          setStatusError(err.message);
        } else {
          setStatusError(
            err instanceof Error ? err.message : "Failed to load bonds"
          );
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    let active = true;
    listBonds()
      .then((res) => {
        if (!active) return;
        setBonds(res.items);
        setDbConfigured(true);
        setStatusError(null);
        if (res.items.length > 0) {
          setSelectedId(res.items[0].id);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiClientError && err.code === "database_not_configured") {
          setDbConfigured(false);
          setBonds([]);
          setStatusError(err.message);
        } else {
          setStatusError(
            err instanceof Error ? err.message : "Failed to load bonds"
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

  const selectedBond = bonds.find((b) => b.id === selectedId) ?? bonds[0] ?? null;

  function openCreateModal(prefill?: BondCreatePayload) {
    setEditingId(null);
    setForm(prefill ?? EMPTY_FORM);
    setFormError(null);
    setModalOpen(true);
  }

  function openEditModal(bond: BondRecord) {
    setEditingId(bond.id);
    setForm({
      isin_or_code: bond.isin_or_code,
      issuer: bond.issuer,
      face_value: bond.face_value,
      coupon_rate: bond.coupon_rate,
      issue_date: bond.issue_date,
      maturity_date: bond.maturity_date,
      coupon_frequency: bond.coupon_frequency,
      day_count_convention: bond.day_count_convention,
      currency: bond.currency,
      default_market_yield: bond.default_market_yield ?? "",
      data_origin: bond.data_origin,
    });
    setFormError(null);
    setModalOpen(true);
  }

  async function handleSaveBond(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);

    if (!form.isin_or_code.trim() || !form.issuer.trim()) {
      setFormError("Bond identifier and issuer are required.");
      return;
    }
    if (form.maturity_date <= form.issue_date) {
      setFormError("Maturity date must be strictly after issue date.");
      return;
    }

    const payload: BondCreatePayload = {
      ...form,
      isin_or_code: form.isin_or_code.trim(),
      issuer: form.issuer.trim(),
      currency: form.currency.trim().toUpperCase(),
      default_market_yield: form.default_market_yield?.trim() || null,
    };

    setSubmitting(true);
    try {
      if (editingId) {
        const updated = await updateBond(editingId, payload);
        setSuccessMsg(`Updated bond ${updated.isin_or_code}.`);
      } else {
        const created = await createBond(payload);
        setSelectedId(created.id);
        setSuccessMsg(`Created bond ${created.isin_or_code} in PostgreSQL.`);
      }
      setModalOpen(false);
      loadBonds(search);
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Failed to save bond record."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDeleteBond(bond: BondRecord) {
    setSuccessMsg(null);
    try {
      await deleteBond(bond.id);
      setSuccessMsg(`Deleted bond ${bond.isin_or_code}.`);
      if (selectedId === bond.id) {
        setSelectedId("");
      }
      loadBonds(search);
    } catch (err) {
      setStatusError(
        err instanceof Error ? err.message : "Failed to delete bond."
      );
    }
  }

  async function handleSeedSampleBonds() {
    setSuccessMsg(null);
    setStatusError(null);
    try {
      let inserted = 0;
      for (const sample of SAMPLE_BONDS) {
        try {
          await createBond({
            isin_or_code: sample.isin_or_code,
            issuer: sample.issuer,
            face_value: sample.face_value,
            coupon_rate: sample.coupon_rate,
            issue_date: sample.issue_date,
            maturity_date: sample.maturity_date,
            coupon_frequency: sample.coupon_frequency,
            day_count_convention: sample.day_count_convention,
            currency: sample.currency,
            default_market_yield: sample.default_market_yield,
            data_origin: "SAMPLE",
          });
          inserted += 1;
        } catch (err) {
          if (err instanceof ApiClientError && err.status === 409) {
            continue;
          }
          throw err;
        }
      }
      setSuccessMsg(`Loaded ${inserted} new sample bond(s) into PostgreSQL.`);
      loadBonds(search);
    } catch (err) {
      setStatusError(
        err instanceof Error ? err.message : "Failed to seed sample bonds."
      );
    }
  }

  return (
    <div className="space-y-6">
      {!dbConfigured && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/80 px-5 py-4 text-xs leading-relaxed text-amber-950">
          <p className="font-semibold">
            Supabase / PostgreSQL Not Configured (Honest Readout)
          </p>
          <p className="mt-1">
            {statusError} Set{" "}
            <code className="rounded bg-amber-100 px-1 font-mono">
              DATABASE_URL
            </code>{" "}
            in{" "}
            <code className="rounded bg-amber-100 px-1 font-mono">
              backend/.env
            </code>{" "}
            and run{" "}
            <code className="rounded bg-amber-100 px-1 font-mono">
              alembic -c backend/alembic.ini upgrade head
            </code>{" "}
            to enable persistent Bond CRUD. Meanwhile, you can price sample or
            custom bonds directly in the{" "}
            <Link href="/pricing" className="font-semibold underline">
              Pricing Workspace
            </Link>
            .
          </p>
        </div>
      )}

      {dbConfigured && statusError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-3 text-xs text-rose-800">
          {statusError}
        </div>
      )}

      {successMsg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-5 py-3 text-xs text-emerald-800">
          {successMsg}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3.5 shadow-xs">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ISIN, issuer, or convention..."
            className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-400 focus:outline-none sm:w-72"
          />
          <button
            type="button"
            onClick={() => loadBonds(search)}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Search
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!dbConfigured}
            onClick={() => void handleSeedSampleBonds()}
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Load Sample Bonds
          </button>
          <button
            type="button"
            disabled={!dbConfigured}
            onClick={() => openCreateModal()}
            className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            + Add Bond
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <h2 className="border-b border-slate-100 pb-3 text-sm font-semibold text-slate-900">
            Persisted Bond Instruments ({bonds.length})
          </h2>

          {loading ? (
            <p className="py-12 text-center text-xs text-slate-500">
              Loading bonds from FastAPI backend...
            </p>
          ) : bonds.length === 0 ? (
            <div className="py-12 text-center">
              <p className="text-sm font-medium text-slate-700">
                {dbConfigured
                  ? "No bonds persisted in PostgreSQL yet"
                  : "Database persistence is not configured"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {dbConfigured
                  ? 'Click "Load Sample Bonds" or "+ Add Bond" to register instruments.'
                  : "Configure DATABASE_URL in backend/.env to store bonds in Supabase PostgreSQL."}
              </p>
            </div>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="pb-2.5 pr-3 font-semibold">Identifier</th>
                    <th className="pb-2.5 pr-3 font-semibold">Issuer</th>
                    <th className="pb-2.5 pr-3 font-semibold">Face</th>
                    <th className="pb-2.5 pr-3 font-semibold">Coupon</th>
                    <th className="pb-2.5 pr-3 font-semibold">Maturity</th>
                    <th className="pb-2.5 pr-3 font-semibold">Day Count</th>
                    <th className="pb-2.5 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {bonds.map((bond) => {
                    const isSelected = selectedBond?.id === bond.id;
                    return (
                      <tr
                        key={bond.id}
                        onClick={() => setSelectedId(bond.id)}
                        className={`cursor-pointer transition-colors ${
                          isSelected ? "bg-sky-50/70" : "hover:bg-slate-50"
                        }`}
                      >
                        <td className="py-3 pr-3 font-mono font-semibold text-slate-900">
                          {bond.isin_or_code}
                        </td>
                        <td className="py-3 pr-3 text-slate-700">{bond.issuer}</td>
                        <td className="py-3 pr-3 font-mono tabular-nums text-slate-700">
                          {bond.currency} {Number(bond.face_value).toFixed(2)}
                        </td>
                        <td className="py-3 pr-3 font-mono tabular-nums text-slate-700">
                          {(Number(bond.coupon_rate) * 100).toFixed(2)}%
                        </td>
                        <td className="py-3 pr-3 font-mono text-slate-600">
                          {bond.maturity_date}
                        </td>
                        <td className="py-3 pr-3 font-mono text-slate-600">
                          {bond.day_count_convention}
                        </td>
                        <td
                          className="py-3 text-right"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="inline-flex gap-2">
                            <button
                              type="button"
                              onClick={() => openEditModal(bond)}
                              className="text-xs font-medium text-sky-700 hover:underline"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleDeleteBond(bond)}
                              className="text-xs font-medium text-rose-600 hover:underline"
                            >
                              Delete
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Term Sheet Details
            </h2>
            {selectedBond && (
              <StatusBadge
                label={selectedBond.data_origin}
                tone={selectedBond.data_origin === "ACTUAL" ? "emerald" : "amber"}
              />
            )}
          </div>

          {selectedBond ? (
            <div className="mt-4 space-y-3 text-xs">
              <DetailRow label="Identifier" value={selectedBond.isin_or_code} mono />
              <DetailRow label="Issuer" value={selectedBond.issuer} />
              <DetailRow
                label="Face Value"
                value={`${selectedBond.currency} ${selectedBond.face_value}`}
                mono
              />
              <DetailRow
                label="Coupon Rate"
                value={selectedBond.coupon_rate}
                mono
              />
              <DetailRow label="Issue Date" value={selectedBond.issue_date} mono />
              <DetailRow
                label="Maturity Date"
                value={selectedBond.maturity_date}
                mono
              />
              <DetailRow
                label="Coupon Frequency"
                value={selectedBond.coupon_frequency}
                mono
              />
              <DetailRow
                label="Day-Count"
                value={selectedBond.day_count_convention}
                mono
              />
              <DetailRow
                label="Default Yield"
                value={selectedBond.default_market_yield ?? "Not set"}
                mono
              />
              <div className="pt-3">
                <Link
                  href="/pricing"
                  className="block w-full rounded-lg bg-slate-900 px-4 py-2.5 text-center text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Price in Workspace
                </Link>
              </div>
            </div>
          ) : (
            <p className="mt-6 text-xs text-slate-500">
              Select a persisted bond to inspect its conventions.
            </p>
          )}
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-sm font-semibold text-slate-900">
                {editingId ? "Edit Bond Term Sheet" : "Create Bond in PostgreSQL"}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="text-xs font-medium text-slate-500 hover:text-slate-900"
              >
                Close
              </button>
            </div>

            <form onSubmit={(e) => void handleSaveBond(e)} className="mt-4 space-y-3 text-xs">
              {formError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-rose-700">
                  {formError}
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Identifier / ISIN">
                  <input
                    type="text"
                    value={form.isin_or_code}
                    onChange={(e) =>
                      setForm({ ...form, isin_or_code: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                    placeholder="IN0020260001"
                  />
                </Field>
                <Field label="Currency (ISO 4217)">
                  <input
                    type="text"
                    maxLength={3}
                    value={form.currency}
                    onChange={(e) =>
                      setForm({ ...form, currency: e.target.value.toUpperCase() })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
              </div>

              <Field label="Issuer">
                <input
                  type="text"
                  value={form.issuer}
                  onChange={(e) => setForm({ ...form, issuer: e.target.value })}
                  className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs"
                />
              </Field>

              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Face Value">
                  <input
                    type="text"
                    value={form.face_value}
                    onChange={(e) =>
                      setForm({ ...form, face_value: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
                <Field label="Coupon Rate (Decimal)">
                  <input
                    type="text"
                    value={form.coupon_rate}
                    onChange={(e) =>
                      setForm({ ...form, coupon_rate: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
                <Field label="Default Yield">
                  <input
                    type="text"
                    value={form.default_market_yield ?? ""}
                    onChange={(e) =>
                      setForm({ ...form, default_market_yield: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Issue Date">
                  <input
                    type="date"
                    value={form.issue_date}
                    onChange={(e) =>
                      setForm({ ...form, issue_date: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
                <Field label="Maturity Date">
                  <input
                    type="date"
                    value={form.maturity_date}
                    onChange={(e) =>
                      setForm({ ...form, maturity_date: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-200 px-3 py-2 font-mono text-xs"
                  />
                </Field>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Frequency">
                  <select
                    value={form.coupon_frequency}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        coupon_frequency: e.target.value as CouponFrequency,
                      })
                    }
                    className="w-full rounded-lg border border-slate-200 px-2 py-2 font-mono text-xs"
                  >
                    {FREQUENCIES.map((f) => (
                      <option key={f} value={f}>
                        {f}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Day Count">
                  <select
                    value={form.day_count_convention}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        day_count_convention: e.target.value as DayCountConvention,
                      })
                    }
                    className="w-full rounded-lg border border-slate-200 px-2 py-2 font-mono text-xs"
                  >
                    {DAY_COUNTS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Data Origin">
                  <select
                    value={form.data_origin}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        data_origin: e.target.value as MarketDataSource,
                      })
                    }
                    className="w-full rounded-lg border border-slate-200 px-2 py-2 font-mono text-xs"
                  >
                    {ORIGINS.map((o) => (
                      <option key={o} value={o}>
                        {o}
                      </option>
                    ))}
                  </select>
                </Field>
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {submitting ? "Saving..." : editingId ? "Save Changes" : "Create Bond"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function DetailRow({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-slate-100 pb-2">
      <span className="text-slate-500">{label}</span>
      <span
        className={`text-right font-medium text-slate-900 ${
          mono ? "font-mono tabular-nums" : ""
        }`}
      >
        {value}
      </span>
    </div>
  );
}

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1">
      <span className="block text-[11px] font-semibold text-slate-600">
        {label}
      </span>
      {children}
    </label>
  );
}
