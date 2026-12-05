"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BackendHealthProvider,
  useBackendHealth,
} from "@/components/BackendHealthContext";
import { StatusBadge } from "@/components/StatusBadge";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", shortCode: "01" },
  { href: "/bonds", label: "Bond Registry", shortCode: "02" },
  { href: "/pricing", label: "Pricing Workspace", shortCode: "03" },
  { href: "/market-data", label: "Market Data", shortCode: "04" },
  { href: "/elasticity", label: "Demand Elasticity", shortCode: "05" },
];

const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
  "/": {
    title: "Fixed-Income Analytics Overview",
    subtitle:
      "Deterministic bond pricing engine status, registry preview, and market convention controls",
  },
  "/bonds": {
    title: "Bond Registry & Term Sheets",
    subtitle:
      "Manage bond identifiers, coupon schedules, and day-count conventions",
  },
  "/pricing": {
    title: "Bond Pricing & Risk Workspace",
    subtitle:
      "Clean/dirty pricing, accrued interest, cash-flow schedule, duration, and convexity",
  },
  "/market-data": {
    title: "Market Data & Reference Rates",
    subtitle:
      "Distinguishes verified actual market feeds from sample and synthetic benchmark inputs",
  },
  "/elasticity": {
    title: "Price Elasticity of Demand",
    subtitle:
      "Separate microeconomic demand scenario module (distinct from yield duration sensitivity)",
  },
};

function TopHeader({ onOpenMobileNav }: { onOpenMobileNav: () => void }) {
  const pathname = usePathname();
  const { phase, data, error, apiBaseUrl, refresh } = useBackendHealth();
  const meta = PAGE_TITLES[pathname] ?? PAGE_TITLES["/"];

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
      <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 lg:px-8">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileNav}
            className="inline-flex items-center justify-center rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 lg:hidden"
            aria-label="Open navigation menu"
          >
            Menu
          </button>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900 sm:text-lg">
              {meta.title}
            </h1>
            <p className="text-xs text-slate-500">{meta.subtitle}</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <span className="hidden rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] text-slate-600 md:inline-block">
            API: {apiBaseUrl}
          </span>

          {phase === "loading" && (
            <StatusBadge label="Checking Backend..." tone="amber" dot />
          )}
          {phase === "connected" && data && (
            <StatusBadge
              label={`FastAPI Connected (v${data.version})`}
              tone="emerald"
              dot
            />
          )}
          {phase === "error" && (
            <StatusBadge label="Backend Unreachable" tone="rose" dot />
          )}

          <button
            type="button"
            onClick={() => void refresh()}
            disabled={phase === "loading"}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
            title={error ?? "Re-check FastAPI /api/v1/health"}
          >
            {phase === "loading" ? "Checking..." : "Re-check"}
          </button>
        </div>
      </div>

      {phase === "error" && error && (
        <div className="border-t border-rose-200 bg-rose-50 px-5 py-2 text-xs text-rose-800 lg:px-8">
          <span className="font-semibold">Backend Connection Error:</span>{" "}
          {error}. Start FastAPI with{" "}
          <code className="rounded bg-rose-100 px-1.5 py-0.5 font-mono text-[11px]">
            uvicorn app.main:app --app-dir backend --reload
          </code>{" "}
          to verify live connectivity.
        </div>
      )}
    </header>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <div className="flex h-full flex-col bg-slate-950 text-slate-100">
      <div className="border-b border-slate-800 px-5 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/15 font-mono text-xs font-bold text-sky-400 ring-1 ring-sky-500/30">
            YP
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-white">
              Yubi Pricing Engine
            </p>
            <p className="text-[11px] text-slate-400">
              Fixed-Income Analytics
            </p>
          </div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Primary">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Workspace Modules
        </p>
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);

          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={`flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-slate-800 text-white shadow-xs ring-1 ring-slate-700"
                  : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
              }`}
            >
              <span>{item.label}</span>
              <span
                className={`font-mono text-[11px] ${
                  isActive ? "text-sky-400" : "text-slate-600"
                }`}
              >
                {item.shortCode}
              </span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 px-5 py-4 text-[11px] leading-relaxed text-slate-400">
        <p className="font-semibold text-slate-300">Precision Policy</p>
        <p className="mt-1">
          All calculations run exclusively on the Python{" "}
          <code className="font-mono text-slate-300">Decimal</code> backend. No
          client-side pricing math.
        </p>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <BackendHealthProvider>
      <div className="flex min-h-screen bg-slate-50 text-slate-900">
        <aside className="hidden w-64 shrink-0 border-r border-slate-800 lg:block">
          <div className="sticky top-0 h-screen">
            <SidebarContent />
          </div>
        </aside>

        {mobileOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-950/50"
              onClick={() => setMobileOpen(false)}
            />
            <aside className="relative z-50 w-64 max-w-[80vw]">
              <SidebarContent onNavigate={() => setMobileOpen(false)} />
            </aside>
          </div>
        )}

        <div className="flex min-w-0 flex-1 flex-col">
          <TopHeader onOpenMobileNav={() => setMobileOpen(true)} />
          <main className="flex-1 px-5 py-6 lg:px-8">{children}</main>
        </div>
      </div>
    </BackendHealthProvider>
  );
}
