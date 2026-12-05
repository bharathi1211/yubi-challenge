import React from "react";

type BadgeTone =
  | "neutral"
  | "emerald"
  | "amber"
  | "rose"
  | "sky"
  | "slate";

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  emerald: "bg-emerald-50 text-emerald-700 border-emerald-200",
  amber: "bg-amber-50 text-amber-800 border-amber-200",
  rose: "bg-rose-50 text-rose-700 border-rose-200",
  sky: "bg-sky-50 text-sky-700 border-sky-200",
  slate: "bg-slate-900 text-slate-100 border-slate-800",
};

export function StatusBadge({
  label,
  tone = "neutral",
  dot = false,
}: {
  label: string;
  tone?: BadgeTone;
  dot?: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium tracking-tight ${TONE_CLASSES[tone]}`}
    >
      {dot && (
        <span
          className={`h-1.5 w-1.5 rounded-full ${
            tone === "emerald"
              ? "bg-emerald-500"
              : tone === "rose"
                ? "bg-rose-500"
                : tone === "amber"
                  ? "bg-amber-500"
                  : "bg-slate-400"
          }`}
        />
      )}
      {label}
    </span>
  );
}
