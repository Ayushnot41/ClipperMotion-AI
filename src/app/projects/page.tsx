"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Clapperboard,
  Flame,
  FolderKanban,
  LayoutGrid,
  List,
  Plus,
  Trash2,
} from "lucide-react";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { formatDuration } from "@/lib/platforms";
import { useStudio } from "@/lib/store";

export default function ProjectsIndexPage() {
  const { projects, deleteProject } = useStudio();
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    if (!search.trim()) return projects;
    const q = search.toLowerCase();
    return projects.filter(
      (p) =>
        p.title.toLowerCase().includes(q) ||
        p.channelName.toLowerCase().includes(q)
    );
  }, [projects, search]);

  return (
    <WorkspaceShell>
      <div className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="flex items-center gap-2.5 text-2xl font-bold tracking-tight text-white">
              <FolderKanban className="h-6 w-6 text-violet-400" />
              <span>Projects</span>
            </h1>
            <p className="mt-1 text-sm text-white/55">
              All long-form streams, YouTube videos, and uploads with zero-watermark exports.
            </p>
          </div>

          <div className="flex items-center gap-2.5">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search projects..."
              className="h-9 w-52 rounded-xl border border-white/10 bg-white/[0.04] px-3 text-xs text-white placeholder:text-white/40 focus:border-white/25 focus:outline-none"
            />
            <div className="flex items-center rounded-xl border border-white/10 bg-white/[0.04] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("grid")}
                className={`cursor-pointer rounded-lg p-1.5 ${
                  viewMode === "grid"
                    ? "bg-white/15 text-white"
                    : "text-white/50 hover:text-white"
                }`}
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                className={`cursor-pointer rounded-lg p-1.5 ${
                  viewMode === "list"
                    ? "bg-white/15 text-white"
                    : "text-white/50 hover:text-white"
                }`}
              >
                <List className="h-4 w-4" />
              </button>
            </div>
            <Link
              href="/dashboard"
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-white px-4 text-xs font-semibold text-black hover:bg-zinc-200"
            >
              <Plus className="h-4 w-4" />
              <span>New Clip Project</span>
            </Link>
          </div>
        </div>

        <div
          className={
            viewMode === "grid"
              ? "grid gap-5 sm:grid-cols-2 lg:grid-cols-3"
              : "space-y-3"
          }
        >
          {filtered.map((project) => {
            const topScore = Math.max(
              0,
              ...project.clips.map((c) => c.virality.overall)
            );
            const thumb =
              project.thumbnailUrl || project.clips[0]?.thumbnailUrl || "";
            return (
              <div
                key={project.id}
                className={`group overflow-hidden rounded-2xl border border-white/10 bg-[#121216] transition-colors hover:border-white/25 ${
                  viewMode === "list"
                    ? "flex items-center justify-between gap-4 p-3"
                    : "flex flex-col"
                }`}
              >
                <Link
                  href={`/projects/${project.id}`}
                  className={`relative block overflow-hidden bg-zinc-900 ${
                    viewMode === "list"
                      ? "h-24 w-40 shrink-0 rounded-xl"
                      : "aspect-video w-full"
                  }`}
                >
                  {thumb ? (
                    <img
                      src={thumb}
                      alt={project.title}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-violet-950/80 via-zinc-900 to-emerald-950/60">
                      <Clapperboard className="h-7 w-7 text-white/40" />
                    </div>
                  )}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/25" />
                  <span className="absolute bottom-2 right-2 rounded bg-black/75 px-1.5 py-0.5 font-mono text-[10px] text-white">
                    {formatDuration(project.durationSec)}
                  </span>
                  <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-black/75 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 backdrop-blur">
                    <CheckCircle2 className="h-3 w-3" />
                    {project.clips.length} clips
                  </span>
                </Link>

                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <Link
                      href={`/projects/${project.id}`}
                      className="line-clamp-2 text-sm font-semibold text-white hover:text-violet-200"
                    >
                      {project.title}
                    </Link>
                    <p className="mt-1 text-xs text-white/50">
                      {project.channelName} • {project.exportQuality.toUpperCase()} • 0 Watermark
                    </p>
                  </div>
                  <div className="mt-4 flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1 font-semibold text-emerald-300">
                      <Flame className="h-3.5 w-3.5" />
                      Top Score {topScore}/99
                    </span>
                    <div className="flex items-center gap-2">
                      <Link
                        href={`/projects/${project.id}`}
                        className="inline-flex items-center gap-1 rounded-lg bg-white/10 px-2.5 py-1 font-medium text-white hover:bg-white/20"
                      >
                        <Clapperboard className="h-3.5 w-3.5" />
                        <span>View</span>
                      </Link>
                      <button
                        type="button"
                        onClick={() => deleteProject(project.id)}
                        title="Delete project"
                        className="cursor-pointer rounded-lg p-1.5 text-white/40 hover:bg-rose-500/15 hover:text-rose-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </WorkspaceShell>
  );
}
