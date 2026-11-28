"use client";

import React, { useState } from "react";
import { Flame, Info } from "lucide-react";
import type { ViralityBreakdown } from "@/types/clipper";

interface ScoreBadgeProps {
  virality: ViralityBreakdown;
  expanded?: boolean;
}

export function ScoreBadge({ virality, expanded = false }: ScoreBadgeProps) {
  const [showDetails, setShowDetails] = useState(expanded);

  const scoreTone =
    virality.overall >= 92
      ? "border-emerald-400/40 bg-emerald-500/15 text-emerald-300"
      : virality.overall >= 82
      ? "border-amber-400/40 bg-amber-500/15 text-amber-300"
      : "border-white/15 bg-white/10 text-zinc-200";

  const metrics = [
    { label: "Hook", value: virality.hook },
    { label: "Flow", value: virality.flow },
    { label: "Engagement", value: virality.engagement },
    { label: "Trend Fit", value: virality.trendFit },
  ];

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div
          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-bold tracking-tight ${scoreTone}`}
        >
          <Flame className="h-3.5 w-3.5" />
          <span>{virality.overall}</span>
          <span className="font-medium opacity-75">/99 Virality</span>
        </div>

        {!expanded && (
          <button
            type="button"
            onClick={() => setShowDetails((v) => !v)}
            className="inline-flex cursor-pointer items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] text-white/55 transition-colors hover:bg-white/10 hover:text-white"
          >
            <Info className="h-3 w-3" />
            <span>{showDetails ? "Hide score" : "Breakdown"}</span>
          </button>
        )}
      </div>

      {showDetails && (
        <div className="rounded-xl border border-white/10 bg-black/40 p-3 text-xs">
          <div className="grid grid-cols-2 gap-x-4 gap-y-2">
            {metrics.map((m) => (
              <div key={m.label} className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-white/60">{m.label}</span>
                  <span className="font-semibold text-white">{m.value}</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-violet-500 to-emerald-400"
                    style={{
                      width: `${Math.min(100, Math.max(0, m.value))}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
          <p className="mt-2.5 text-[11px] leading-4 text-white/60">
            {virality.reason}
          </p>
        </div>
      )}
    </div>
  );
}
