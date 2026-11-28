"use client";

import React, { useRef, useState } from "react";
import Link from "next/link";
import { Captions, Sparkles, Upload } from "lucide-react";
import { ClipPreviewPlayer } from "@/components/ClipPreviewPlayer";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { CAPTION_PRESETS } from "@/lib/presets";
import { useStudio } from "@/lib/store";
import type { AspectRatio } from "@/types/clipper";

export default function CaptionsStudioPage() {
  const { projects } = useStudio();
  const baseClip = projects[0]?.clips[0];
  const fileRef = useRef<HTMLInputElement | null>(null);

  const [selectedPresetId, setSelectedPresetId] = useState(
    CAPTION_PRESETS[0].id
  );
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>("9:16");
  const [uploadedName, setUploadedName] = useState<string | null>(null);

  const activePreset =
    CAPTION_PRESETS.find((p) => p.id === selectedPresetId) ??
    CAPTION_PRESETS[0];

  const previewClip = baseClip
    ? {
        ...baseClip,
        captionStyle: activePreset.config,
        layout: { ...baseClip.layout, aspectRatio },
      }
    : null;

  return (
    <WorkspaceShell>
      <div className="opus-hero-glow min-h-full px-6 py-10">
        <div className="mx-auto max-w-5xl space-y-10 text-center">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-3 py-1 text-xs font-medium text-white/80">
              <Captions className="h-3.5 w-3.5 text-yellow-400" />
              <span>ClipperMotion AI | Captions • Free Forever • 0 Watermark</span>
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-white sm:text-5xl">
              Caption your videos for{" "}
              <span className="text-yellow-300">FREE</span> like Alex Hormozi
            </h1>
            <p className="text-sm text-white/55">
              Powered by faster-Whisper word-by-word timing. Supports 9:16, 1:1,
              and 16:9 with 1080p/2K clean burn-in.
            </p>
          </div>

          <div className="grid items-center gap-8 lg:grid-cols-[1fr_280px]">
            <div className="space-y-6 text-left">
              {/* Drop Box matching clip.opus.pro/captions */}
              <div
                onClick={() => fileRef.current?.click()}
                className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-white/20 bg-[#141418] px-6 py-10 text-center transition-colors hover:border-white/40 hover:bg-[#19191f]"
              >
                <input
                  ref={fileRef}
                  type="file"
                  accept="video/mp4,video/quicktime,video/x-matroska,video/webm"
                  className="hidden"
                  onChange={(e) =>
                    setUploadedName(e.target.files?.[0]?.name ?? null)
                  }
                />
                <Upload className="h-7 w-7 text-white/60" />
                <p className="mt-3 text-sm font-semibold text-white">
                  {uploadedName
                    ? `Selected: ${uploadedName}`
                    : "Drop a file (mp4, mov, mkv, webm)"}
                </p>
                <p className="mt-1 text-xs text-white/50">
                  Aspect ratios: 9:16, 1:1, 16:9 • 0 Watermark
                </p>
                <div className="mt-4 flex gap-2" onClick={(e) => e.stopPropagation()}>
                  {(["9:16", "1:1", "16:9"] as AspectRatio[]).map((ar) => (
                    <button
                      key={ar}
                      type="button"
                      onClick={() => setAspectRatio(ar)}
                      className={`cursor-pointer rounded-lg border px-3 py-1 text-xs font-semibold ${
                        aspectRatio === ar
                          ? "border-white bg-white text-black"
                          : "border-white/15 bg-white/5 text-white/75"
                      }`}
                    >
                      {ar}
                    </button>
                  ))}
                </div>
              </div>

              {/* Post like these top content creators */}
              <div>
                <h2 className="mb-3 text-sm font-semibold text-white/85">
                  Post like these top content creators
                </h2>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {CAPTION_PRESETS.filter((p) => p.id !== "none").map(
                    (preset) => {
                      const active = selectedPresetId === preset.id;
                      return (
                        <button
                          key={preset.id}
                          type="button"
                          onClick={() => setSelectedPresetId(preset.id)}
                          className={`flex h-28 cursor-pointer flex-col justify-between rounded-2xl border p-3 text-left transition-all ${
                            active
                              ? "border-yellow-400 bg-white/10 shadow-lg"
                              : "border-white/10 bg-[#131317] hover:border-white/25"
                          }`}
                        >
                          <div className="text-[11px] font-medium text-white/50">
                            {preset.creatorHint}
                          </div>
                          <div className="text-center text-sm font-black tracking-tight">
                            <span style={{ color: preset.config.primaryColor }}>
                              {preset.sampleLine}{" "}
                            </span>
                            <span style={{ color: preset.config.highlightColor }}>
                              {preset.sampleHighlight}
                            </span>
                          </div>
                          <div className="text-xs font-semibold text-white">
                            {preset.name}
                          </div>
                        </button>
                      );
                    }
                  )}
                </div>
              </div>
            </div>

            {previewClip && (
              <div className="mx-auto w-full max-w-[280px] space-y-3">
                <ClipPreviewPlayer clip={previewClip} />
                <Link
                  href={`/editor/${previewClip.id}`}
                  className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-xl bg-white text-xs font-semibold text-black hover:bg-zinc-200"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Open in Full Clip Editor</span>
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
    </WorkspaceShell>
  );
}
