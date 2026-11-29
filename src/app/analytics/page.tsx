"use client";

import React, { useMemo } from "react";
import Link from "next/link";
import { BarChart3, Flame, ShieldCheck, TrendingUp } from "lucide-react";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { useStudio } from "@/lib/store";

export default function AnalyticsPage() {
  const { projects, scheduledPosts } = useStudio();

  const stats = useMemo(() => {
    const allClips = projects.flatMap((p) => p.clips);
    const avgVirality =
      allClips.length > 0
        ? Math.round(
            allClips.reduce((acc, c) => acc + c.virality.overall, 0) /
              allClips.length
          )
        : 0;
    const avgHook =
      allClips.length > 0
        ? Math.round(
            allClips.reduce((acc, c) => acc + c.virality.hook, 0) /
              allClips.length
          )
        : 0;
    return {
      totalProjects: projects.length,
      totalClips: allClips.length,
      avgVirality,
      avgHook,
      scheduledCount: scheduledPosts.length,
      topClips: [...allClips]
        .sort((a, b) => b.virality.overall - a.virality.overall)
        .slice(0, 5),
    };
  }, [projects, scheduledPosts]);

  return (
    <WorkspaceShell>
      <div className="mx-auto max-w-6xl space-y-8 px-6 py-8">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white">
            <BarChart3 className="h-6 w-6 text-violet-400" />
            <span>Virality &amp; Retention Analytics</span>
          </h1>
          <p className="mt-1 text-sm text-white/55">
            Track Hook strength, Trend Fit, and export readiness across all your
            zero-watermark clips.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              label: "Generated Shorts",
              value: String(stats.totalClips),
              hint: `Across ${stats.totalProjects} projects`,
              icon: TrendingUp,
              color: "text-violet-400",
            },
            {
              label: "Avg Virality Score",
              value: `${stats.avgVirality}/99`,
              hint: "AI retention benchmark",
              icon: Flame,
              color: "text-emerald-400",
            },
            {
              label: "Avg 3s Hook Score",
              value: `${stats.avgHook}/99`,
              hint: "Opening scroll-stop rate",
              icon: BarChart3,
              color: "text-sky-400",
            },
            {
              label: "Zero Watermark Exports",
              value: "100% Free",
              hint: `${stats.scheduledCount} posts scheduled`,
              icon: ShieldCheck,
              color: "text-emerald-300",
            },
          ].map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.label}
                className="rounded-2xl border border-white/10 bg-[#121216] p-5"
              >
                <div className="flex items-center justify-between text-xs text-white/55">
                  <span>{card.label}</span>
                  <Icon className={`h-4 w-4 ${card.color}`} />
                </div>
                <div className="mt-2 text-2xl font-bold text-white">
                  {card.value}
                </div>
                <div className="mt-1 text-xs text-white/45">{card.hint}</div>
              </div>
            );
          })}
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-white/10 bg-[#121216] p-5">
            <h2 className="text-sm font-bold text-white">
              Signal Breakdown Chart (Top Clips)
            </h2>
            <p className="mt-0.5 text-xs text-white/50">
              Virality, 3s Hook, and Engagement distribution across top renders.
            </p>
            <svg
              role="img"
              aria-label="Top Clips Virality Bar Chart"
              viewBox="0 0 480 180"
              className="mt-4 h-44 w-full"
            >
              {stats.topClips.map((clip, i) => {
                const y = 14 + i * 33;
                const wOverall = Math.max(8, (clip.virality.overall / 99) * 320);
                const wHook = Math.max(6, (clip.virality.hook / 99) * 320);
                return (
                  <g key={clip.id}>
                    <text x="0" y={y + 11} fill="#a1a1aa" fontSize="10">
                      #{i + 1} {clip.title.slice(0, 14)}
                    </text>
                    <rect x="115" y={y} width="320" height="8" rx="4" fill="#27272a" />
                    <rect x="115" y={y} width={wOverall} height="8" rx="4" fill="#8b5cf6" />
                    <rect x="115" y={y + 11} width="320" height="5" rx="2.5" fill="#18181b" />
                    <rect x="115" y={y + 11} width={wHook} height="5" rx="2.5" fill="#10b981" />
                    <text x="444" y={y + 10} fill="#e4e4e7" fontSize="10" fontWeight="700">
                      {clip.virality.overall}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          <div className="rounded-2xl border border-white/10 bg-[#121216] p-5">
            <h2 className="text-sm font-bold text-white">
              Top Performing Clips by AI Virality Score
            </h2>
            <div className="mt-4 space-y-3">
              {stats.topClips.map((clip) => (
                <Link
                  key={clip.id}
                  href={`/editor/${clip.id}`}
                  className="flex items-center justify-between gap-4 rounded-xl border border-white/10 bg-black/35 p-3 transition-colors hover:border-white/25"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-white">
                      {clip.title}
                    </div>
                    <div className="mt-0.5 text-xs text-white/50">
                      Hook {clip.virality.hook} • Flow {clip.virality.flow} •
                      Engagement {clip.virality.engagement} •{" "}
                      {clip.exportQuality.toUpperCase()}
                    </div>
                  </div>
                  <span className="shrink-0 rounded-full border border-emerald-400/40 bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-300">
                    {clip.virality.overall}/99
                  </span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </div>
    </WorkspaceShell>
  );
}
