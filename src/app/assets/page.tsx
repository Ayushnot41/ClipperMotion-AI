"use client";

import React, { useRef, useState } from "react";
import { Film, Layers, Music, Sparkles, Trash2, Upload, Video } from "lucide-react";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { useStudio } from "@/lib/store";
import type { AssetItem } from "@/types/clipper";

export default function AssetLibraryPage() {
  const { assets, addAsset, removeAsset } = useStudio();
  const [filterKind, setFilterKind] = useState<"all" | AssetItem["kind"]>("all");
  const fileRef = useRef<HTMLInputElement | null>(null);

  const visible = assets.filter(
    (a) => filterKind === "all" || a.kind === filterKind
  );

  const handleUploadAsset = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    addAsset({
      id: `ast-${Date.now()}`,
      name: file.name,
      kind: file.type.startsWith("audio") ? "audio" : "video",
      durationOrSize: `${(file.size / (1024 * 1024)).toFixed(1)} MB`,
      source: "Local Upload",
      createdAt: new Date().toISOString().slice(0, 10),
      previewColor: "from-violet-600/30 to-emerald-600/30",
    });
  };

  const kindIcon = (kind: AssetItem["kind"]) => {
    if (kind === "audio") return Music;
    if (kind === "broll") return Film;
    if (kind === "emote") return Sparkles;
    return Video;
  };

  return (
    <WorkspaceShell>
      <div className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white">
              <Layers className="h-6 w-6 text-violet-400" />
              <span>Asset Library</span>
            </h1>
            <p className="mt-1 text-sm text-white/55">
              Source streams, AI B-Roll, royalty-free soundtracks, and
              StreamLadder reaction emotes.
            </p>
          </div>

          <div>
            <input
              ref={fileRef}
              type="file"
              className="hidden"
              onChange={(e) => handleUploadAsset(e.target.files)}
            />
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-xl bg-white px-4 text-xs font-semibold text-black hover:bg-zinc-200"
            >
              <Upload className="h-4 w-4" />
              <span>Upload Asset</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          {(["all", "video", "broll", "audio", "emote"] as const).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setFilterKind(k)}
              className={`cursor-pointer rounded-xl border px-3 py-1.5 font-medium capitalize ${
                filterKind === k
                  ? "border-white bg-white text-black"
                  : "border-white/10 bg-white/[0.04] text-white/65 hover:text-white"
              }`}
            >
              {k === "broll" ? "AI B-Roll" : k}
            </button>
          ))}
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {visible.map((item) => {
            const Icon = kindIcon(item.kind);
            return (
              <div
                key={item.id}
                className="overflow-hidden rounded-2xl border border-white/10 bg-[#121216]"
              >
                <div
                  className={`flex h-32 items-center justify-center bg-gradient-to-br ${item.previewColor}`}
                >
                  <Icon className="h-9 w-9 text-white/80" />
                </div>
                <div className="flex items-start justify-between gap-2 p-4">
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-white">
                      {item.name}
                    </div>
                    <div className="mt-1 text-xs text-white/55">
                      {item.durationOrSize} • {item.source}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeAsset(item.id)}
                    title="Delete asset"
                    className="cursor-pointer rounded-md p-1 text-white/40 hover:bg-white/10 hover:text-rose-300"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </WorkspaceShell>
  );
}
