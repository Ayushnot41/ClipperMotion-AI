"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  CalendarPlus,
  Check,
  Copy,
  Download,
  LayoutGrid,
  List,
  Loader2,
  Scissors,
  Search,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { ClipPreviewPlayer } from "@/components/ClipPreviewPlayer";
import { ScoreBadge } from "@/components/ScoreBadge";
import { exportClipFree, rerankProjectClipsApi, searchProjectMomentsApi } from "@/lib/clip-api";
import { formatDuration } from "@/lib/platforms";
import { useStudio } from "@/lib/store";
import type { Clip } from "@/types/clipper";

export function ProjectDetailsView({ projectId }: { projectId: string }) {
  const router = useRouter();
  const { projects, updateProject, updateClip, addScheduledPost, backendOnline } = useStudio();

  const project = useMemo(
    () => projects.find((p) => p.id === projectId) ?? projects[0],
    [projects, projectId]
  );

  const [viewMode, setViewMode] = useState<"grid" | "list">("list");
  const [sortBy, setSortBy] = useState<"virality" | "timeline" | "duration">(
    "virality"
  );
  const [momentSearch, setMomentSearch] = useState("");
  const [rerankPrompt, setRerankPrompt] = useState("");
  const [reranking, setReranking] = useState(false);
  const [exportingId, setExportingId] = useState<string | null>(null);
  const [exportedIds, setExportedIds] = useState<Record<string, boolean>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [scheduledToast, setScheduledToast] = useState<string | null>(null);
  const [matchedClipIds, setMatchedClipIds] = useState<Set<string> | null>(null);

  const sortedClips = useMemo(() => {
    if (!project) return [];
    const base = matchedClipIds
      ? project.clips.filter((c) => matchedClipIds.has(c.id))
      : [...project.clips];
    if (sortBy === "virality") {
      return [...base].sort((a, b) => b.virality.overall - a.virality.overall);
    }
    if (sortBy === "timeline") {
      return [...base].sort((a, b) => a.sourceStartSec - b.sourceStartSec);
    }
    return [...base].sort((a, b) => a.durationSec - b.durationSec);
  }, [project, sortBy, matchedClipIds]);

  const handleMomentSearch = async (query: string) => {
    setMomentSearch(query);
    if (!project || !query.trim()) {
      setMatchedClipIds(null);
      return;
    }
    const q = query.trim().toLowerCase();
    const localIds = project.clips
      .filter(
        (c) =>
          c.title.toLowerCase().includes(q) ||
          c.hookText.toLowerCase().includes(q) ||
          c.transcript.some((w) => w.text.toLowerCase().includes(q))
      )
      .map((c) => c.id);
    if (backendOnline) {
      const hits = await searchProjectMomentsApi(project.id, query.trim());
      if (hits.length > 0) {
        setMatchedClipIds(new Set(hits.map((h) => h.clipId)));
        return;
      }
    }
    setMatchedClipIds(new Set(localIds));
  };

  const handleRerank = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!project || !backendOnline) return;
    setReranking(true);
    try {
      const reranked = await rerankProjectClipsApi(project.id, rerankPrompt.trim());
      if (reranked && reranked.length > 0) {
        updateProject(project.id, { clips: reranked, prompt: rerankPrompt.trim() || project.prompt });
      }
    } finally {
      setReranking(false);
    }
  };

  if (!project) {
    return (
      <div className="p-10 text-center text-white/60">
        Project not found.{" "}
        <Link href="/dashboard" className="text-white underline">
          Go back home
        </Link>
      </div>
    );
  }

  const handleDownload = async (clip: Clip) => {
    setExportingId(clip.id);
    const job = await exportClipFree(clip, clip.exportQuality);
    setExportingId(null);
    setExportedIds((prev) => ({ ...prev, [clip.id]: true }));
    if (job.downloadUrl) {
      const a = document.createElement("a");
      a.href = job.downloadUrl;
      a.download = `${clip.title
        .slice(0, 32)
        .replace(/[^a-z0-9]/gi, "_")}_${clip.exportQuality}_nowatermark.mp4`;
      a.click();
    }
  };

  const handleSchedule = (clip: Clip) => {
    addScheduledPost({
      id: `post-${Date.now()}`,
      clipId: clip.id,
      clipTitle: clip.title,
      platform: "youtube_shorts",
      scheduledDate: new Date().toISOString().slice(0, 10),
      scheduledTime: "18:00",
      status: "scheduled",
      caption: `${clip.hookText} — ${clip.description}`,
      hashtags: clip.hashtags,
    });
    setScheduledToast(clip.title);
    setTimeout(() => setScheduledToast(null), 2600);
  };

  const handleCopyTags = (clip: Clip) => {
    navigator.clipboard?.writeText(
      `${clip.title}\n\n${clip.hashtags.join(" ")}`
    );
    setCopiedId(clip.id);
    setTimeout(() => setCopiedId(null), 1600);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-5 py-7 md:px-8">
      <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 lg:flex-row lg:items-center">
        <div className="space-y-1.5">
          <Link
            href="/projects"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-white/55 hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>All Projects</span>
          </Link>
          <h1 className="text-xl font-bold tracking-tight text-white md:text-2xl">
            {project.title}
          </h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-white/55">
            <span>{project.channelName}</span>
            <span>•</span>
            <span>Source: {formatDuration(project.durationSec)}</span>
            <span>•</span>
            <span className="font-semibold text-emerald-300">
              {project.clips.length} Clips Generated • 0 Watermark •{" "}
              {project.exportQuality.toUpperCase()}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center rounded-xl border border-white/10 bg-white/[0.04] p-0.5">
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                viewMode === "list"
                  ? "bg-white/15 text-white"
                  : "text-white/55 hover:text-white"
              }`}
            >
              <List className="h-3.5 w-3.5" />
              <span>List</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("grid")}
              className={`flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                viewMode === "grid"
                  ? "bg-white/15 text-white"
                  : "text-white/55 hover:text-white"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              <span>Grid</span>
            </button>
          </div>

          <select
            value={sortBy}
            onChange={(e) =>
              setSortBy(e.target.value as "virality" | "timeline" | "duration")
            }
            className="h-9 rounded-xl border border-white/10 bg-[#141417] px-3 text-xs font-medium text-white"
          >
            <option value="virality">Sort: Virality Score (High → Low)</option>
            <option value="timeline">Sort: Stream Timeline Order</option>
            <option value="duration">Sort: Clip Duration</option>
          </select>

          <button
            type="button"
            onClick={() =>
              router.push(`/editor/${sortedClips[0]?.id ?? "clip-101"}`)
            }
            className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl bg-white px-4 text-xs font-semibold text-black hover:bg-zinc-200"
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>Open Top Clip in Studio</span>
          </button>
        </div>
      </div>

      {/* Stream Engagement Timeline Scrubber */}
      <div className="rounded-2xl border border-white/10 bg-[#111114] p-4">
        <div className="mb-2 flex items-center justify-between text-xs">
          <span className="font-semibold text-white/80">
            Source Stream Engagement Timeline
          </span>
          <span className="font-mono text-white/50">
            0:00 — {formatDuration(project.durationSec)}
          </span>
        </div>
        <div className="relative h-8 w-full overflow-hidden rounded-xl border border-white/10 bg-zinc-950">
          {sortedClips.map((clip) => {
            const leftPct = Math.min(
              92,
              Math.max(
                2,
                (clip.sourceStartSec / Math.max(1, project.durationSec)) * 100
              )
            );
            const widthPct = Math.max(
              2.5,
              (clip.durationSec / Math.max(1, project.durationSec)) * 100
            );
            return (
              <button
                key={clip.id}
                type="button"
                onClick={() => router.push(`/editor/${clip.id}`)}
                title={`#${clip.index} ${clip.title} (${clip.virality.overall}/99)`}
                className="absolute bottom-1 top-1 cursor-pointer rounded bg-gradient-to-r from-violet-500 to-emerald-400 opacity-85 transition-opacity hover:opacity-100"
                style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
              />
            );
          })}
        </div>
      </div>

      {/* OpusClip Moment Search & Explainable AI Prompt Rerank */}
      <div className="grid gap-3 rounded-2xl border border-white/10 bg-[#111114] p-4 md:grid-cols-2">
        <div className="relative flex min-w-0 items-center">
          <Search className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-white/45" />
          <input
            type="search"
            value={momentSearch}
            onChange={(e) => void handleMomentSearch(e.target.value)}
            placeholder="Search spoken words, hooks, or moments inside clips..."
            className="h-9 min-w-0 w-full rounded-xl border border-white/10 bg-black/40 pl-9 pr-3 text-xs text-white placeholder:text-white/40 focus:border-violet-400/50 focus:outline-none"
          />
        </div>
        <form onSubmit={handleRerank} className="flex min-w-0 gap-2">
          <input
            type="text"
            value={rerankPrompt}
            onChange={(e) => setRerankPrompt(e.target.value)}
            placeholder="Rerank prompt (e.g. funny clutches, strategy tips)"
            className="h-9 min-w-0 flex-1 rounded-xl border border-white/10 bg-black/40 px-3 text-xs text-white placeholder:text-white/40 focus:border-violet-400/50 focus:outline-none"
          />
          <button
            type="submit"
            disabled={reranking || !backendOnline}
            className="inline-flex h-9 shrink-0 cursor-pointer items-center gap-1.5 whitespace-nowrap rounded-xl border border-violet-400/40 bg-violet-500/20 px-3.5 text-xs font-semibold text-violet-200 hover:bg-violet-500/30 disabled:opacity-50"
          >
            {reranking ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            <span>AI Rerank</span>
          </button>
        </form>
      </div>

      {project.shortfallReason && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
          {project.shortfallReason}
        </div>
      )}

      {scheduledToast && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/15 px-4 py-2.5 text-xs font-medium text-emerald-200">
          Scheduled &ldquo;{scheduledToast}&rdquo; to Social Calendar!
        </div>
      )}

      {matchedClipIds !== null && sortedClips.length === 0 && (
        <div className="flex items-center justify-between rounded-xl border border-white/10 bg-[#121216] px-4 py-3 text-xs text-white/70">
          <span>No generated clips matched &ldquo;{momentSearch}&rdquo;.</span>
          <button
            type="button"
            onClick={() => void handleMomentSearch("")}
            className="cursor-pointer rounded-lg border border-white/15 bg-white/10 px-2.5 py-1 font-semibold text-white hover:bg-white/20"
          >
            Clear Filter
          </button>
        </div>
      )}

      <div
        className={
          viewMode === "grid"
            ? "grid gap-6 sm:grid-cols-2 lg:grid-cols-3"
            : "space-y-6"
        }
      >
        {sortedClips.map((clip) => (
          <div
            key={clip.id}
            className={`rounded-2xl border border-white/10 bg-[#121216] p-5 transition-colors hover:border-white/20 ${
              viewMode === "list"
                ? "grid gap-6 md:grid-cols-[260px_1fr]"
                : "flex flex-col gap-4"
            }`}
          >
            <div className="mx-auto w-full max-w-[260px]">
              <ClipPreviewPlayer clip={clip} compact={viewMode === "grid"} />
            </div>

            <div className="flex min-w-0 flex-1 flex-col justify-between gap-4">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-white/80">
                    #{clip.index} • {formatDuration(clip.sourceStartSec)} →{" "}
                    {formatDuration(clip.sourceEndSec)} ({clip.durationSec}s)
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() =>
                        updateClip(project.id, clip.id, {
                          feedback: clip.feedback === "up" ? null : "up",
                        })
                      }
                      className={`cursor-pointer rounded-lg p-1.5 transition-colors ${
                        clip.feedback === "up"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "text-white/40 hover:bg-white/10 hover:text-white"
                      }`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        updateClip(project.id, clip.id, {
                          feedback: clip.feedback === "down" ? null : "down",
                        })
                      }
                      className={`cursor-pointer rounded-lg p-1.5 transition-colors ${
                        clip.feedback === "down"
                          ? "bg-rose-500/20 text-rose-300"
                          : "text-white/40 hover:bg-white/10 hover:text-white"
                      }`}
                    >
                      <ThumbsDown className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <h2 className="text-lg font-bold tracking-tight text-white">
                  {clip.title}
                </h2>

                <ScoreBadge
                  virality={clip.virality}
                  expanded={viewMode === "list"}
                />

                <div className="flex flex-wrap items-center gap-x-1 gap-y-0.5 rounded-xl border border-white/10 bg-black/35 p-3 text-xs leading-6 text-white/75">
                  {clip.transcript.map((w) => (
                    <span
                      key={w.id}
                      className={
                        w.isKeyword
                          ? "rounded bg-yellow-400/15 px-1 font-semibold text-yellow-300"
                          : ""
                      }
                    >
                      {w.text}
                    </span>
                  ))}
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {clip.hashtags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[11px] text-white/60"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 border-t border-white/10 pt-3">
                <Link
                  href={`/editor/${clip.id}`}
                  className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-white px-4 text-xs font-semibold text-zinc-950 transition-colors hover:bg-zinc-200"
                >
                  <Scissors className="h-3.5 w-3.5" />
                  <span>Edit Clip</span>
                </Link>

                <button
                  type="button"
                  onClick={() => handleDownload(clip)}
                  disabled={exportingId === clip.id}
                  className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl border border-emerald-400/35 bg-emerald-500/15 px-3.5 text-xs font-semibold text-emerald-200 transition-colors hover:bg-emerald-500/25 disabled:opacity-60"
                >
                  {exportingId === clip.id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : exportedIds[clip.id] ? (
                    <Check className="h-3.5 w-3.5" />
                  ) : (
                    <Download className="h-3.5 w-3.5" />
                  )}
                  <span>
                    {exportedIds[clip.id]
                      ? `Exported ${clip.exportQuality.toUpperCase()}`
                      : `Download ${clip.exportQuality.toUpperCase()} (Free)`}
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => handleSchedule(clip)}
                  className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.05] px-3 text-xs font-medium text-white/85 hover:bg-white/10"
                >
                  <CalendarPlus className="h-3.5 w-3.5" />
                  <span>Schedule</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleCopyTags(clip)}
                  className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.05] px-3 text-xs font-medium text-white/75 hover:bg-white/10"
                >
                  {copiedId === clip.id ? (
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" />
                  )}
                  <span>{copiedId === clip.id ? "Copied" : "Copy Title"}</span>
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
