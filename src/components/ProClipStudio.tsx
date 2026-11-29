"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Captions,
  Check,
  Download,
  Film,
  Layers,
  Loader2,
  MonitorPlay,
  Music,
  Palette,
  Pause,
  Play,
  Plus,
  Scissors,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import { ClipPreviewPlayer } from "@/components/ClipPreviewPlayer";
import { ScoreBadge } from "@/components/ScoreBadge";
import { exportClipFree, suggestClipBRoll, createClipVariantApi } from "@/lib/clip-api";
import { formatDuration } from "@/lib/platforms";
import { CAPTION_PRESETS } from "@/lib/presets";
import { useStudio } from "@/lib/store";
import type { AspectRatio, ExportQuality, LayoutMode } from "@/types/clipper";

type EditorTab = "captions" | "layout" | "broll" | "hook" | "audio" | "brand";

function selectClipContext(
  projects: ReturnType<typeof useStudio>["projects"],
  clipId: string
) {
  for (const p of projects) {
    const found = p.clips.find((item) => item.id === clipId);
    if (found) return { project: p, clip: found };
  }
  const firstProj = projects[0];
  return firstProj && firstProj.clips[0]
    ? { project: firstProj, clip: firstProj.clips[0] }
    : null;
}

export function ProClipStudio({ clipId }: { clipId: string }) {
  const { projects, templates, updateClip, updateProject, backendOnline } = useStudio();

  const match = selectClipContext(projects, clipId);

  const [activeTab, setActiveTab] = useState<EditorTab>("captions");
  const [playTimeSec, setPlayTimeSec] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [exportModalOpen, setExportModalOpen] = useState(false);
  const [exportStatus, setExportStatus] = useState<
    "idle" | "rendering" | "ready"
  >("idle");
  const [exportFormat, setExportFormat] = useState<"mp4" | "xml">("mp4");
  const [exportUrl, setExportUrl] = useState<string | undefined>(undefined);
  const [variantMsg, setVariantMsg] = useState<string | null>(null);
  const [brollPrompt, setBrollPrompt] = useState("");

  if (!match) {
    return (
      <div className="p-10 text-center text-white/60">
        No clip selected.{" "}
        <Link href="/dashboard" className="text-white underline">
          Return to Dashboard
        </Link>
      </div>
    );
  }

  const { project, clip } = match;

  const patchClip = (patch: Partial<typeof clip>) => {
    updateClip(project.id, clip.id, patch);
  };

  const handleExport = async (quality: ExportQuality, fmt: "mp4" | "xml" = "mp4") => {
    patchClip({ exportQuality: quality });
    setExportFormat(fmt);
    setExportStatus("rendering");
    const job = await exportClipFree(clip, quality, fmt);
    setExportUrl(job.downloadUrl);
    setExportStatus("ready");
  };

  const handleCreateVariant = async (ratio: AspectRatio) => {
    if (backendOnline) {
      const created = await createClipVariantApi(clip.id, ratio);
      if (created) {
        updateProject(project.id, { clips: [...project.clips, created] });
        setVariantMsg(`Added ${ratio} edit variant to project!`);
        setTimeout(() => setVariantMsg(null), 2500);
        return;
      }
    }
    const nextIndex = project.clips.length + 1;
    const localVariant = {
      ...clip,
      id: `${clip.id}-v${nextIndex}`,
      index: nextIndex,
      title: `${clip.title} (${ratio} Variant)`,
      layout: { ...clip.layout, aspectRatio: ratio },
      watermark: false as const,
    };
    updateProject(project.id, { clips: [...project.clips, localVariant] });
    setVariantMsg(`Added ${ratio} edit variant to project!`);
    setTimeout(() => setVariantMsg(null), 2500);
  };

  const tabs: Array<{
    id: EditorTab;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    { id: "captions", label: "Captions", icon: Captions },
    { id: "layout", label: "Layout", icon: MonitorPlay },
    { id: "broll", label: "AI B-Roll", icon: Film },
    { id: "hook", label: "AI Hook", icon: Sparkles },
    { id: "audio", label: "Audio", icon: Music },
    { id: "brand", label: "Style", icon: Palette },
  ];

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] flex-col bg-[#09090b] text-white">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0d0d10] px-5 py-3">
        <div className="flex items-center gap-3">
          <Link
            href={`/projects/${project.id}`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.04] px-2.5 py-1.5 text-xs font-medium text-white/75 hover:bg-white/10 hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back</span>
          </Link>
          <input
            type="text"
            value={clip.title}
            onChange={(e) => patchClip({ title: e.target.value })}
            className="w-56 rounded-lg border border-transparent bg-transparent px-2 py-1 text-sm font-semibold text-white hover:border-white/15 focus:border-white/25 focus:bg-black/40 focus:outline-none sm:w-80"
          />
          <span className="hidden items-center gap-1 rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300 md:inline-flex">
            <Check className="h-3 w-3" />
            Auto-saved
          </span>
        </div>

        <div className="flex items-center gap-2">
          <div className="hidden items-center rounded-lg border border-white/10 bg-white/[0.04] p-0.5 sm:flex">
            {(["9:16", "1:1", "4:5", "16:9"] as AspectRatio[]).map((ar) => (
              <button
                key={ar}
                type="button"
                onClick={() =>
                  patchClip({ layout: { ...clip.layout, aspectRatio: ar } })
                }
                className={`cursor-pointer rounded-md px-2 py-1 text-[11px] font-semibold ${
                  clip.layout.aspectRatio === ar
                    ? "bg-white text-black"
                    : "text-white/60 hover:text-white"
                }`}
              >
                {ar}
              </button>
            ))}
          </div>

          <select
            value={clip.exportQuality}
            onChange={(e) =>
              patchClip({ exportQuality: e.target.value as ExportQuality })
            }
            className="h-8 rounded-lg border border-white/10 bg-[#141418] px-2.5 text-xs font-semibold text-emerald-300"
          >
            <option value="1080p">1080p HD (Free)</option>
            <option value="2k">2K QHD (Free)</option>
          </select>

          <button
            type="button"
            onClick={() => {
              setExportStatus("idle");
              setExportModalOpen(true);
            }}
            className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg bg-white px-4 text-xs font-semibold text-black shadow hover:bg-zinc-200"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export (No Watermark)</span>
          </button>
        </div>
      </div>

      <div className="grid flex-1 grid-cols-1 lg:grid-cols-[76px_380px_1fr]">
        <div className="flex flex-row justify-around border-b border-white/10 bg-[#0d0d10] p-2 lg:flex-col lg:justify-start lg:gap-2 lg:border-b-0 lg:border-r">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`flex cursor-pointer flex-col items-center justify-center gap-1 rounded-xl px-2 py-2.5 text-[11px] font-medium transition-colors ${
                  active
                    ? "bg-white/12 text-white"
                    : "text-white/50 hover:bg-white/[0.05] hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        <div className="max-h-[70vh] overflow-y-auto border-b border-white/10 bg-[#111115] p-5 lg:max-h-none lg:border-b-0 lg:border-r">
          {activeTab === "captions" && (
            <div className="space-y-5">
              <div>
                <h2 className="text-sm font-bold text-white">
                  Animated Caption Presets
                </h2>
                <p className="text-xs text-white/50">
                  OpusClip &amp; 2short kinetic styles synced to word timing.
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  {CAPTION_PRESETS.map((preset) => {
                    const selected =
                      clip.captionStyle.presetId === preset.id;
                    return (
                      <button
                        key={preset.id}
                        type="button"
                        onClick={() =>
                          patchClip({ captionStyle: preset.config })
                        }
                        className={`cursor-pointer rounded-xl border p-2.5 text-left transition-colors ${
                          selected
                            ? "border-violet-400 bg-violet-500/15"
                            : "border-white/10 bg-black/30 hover:border-white/25"
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-white">
                            {preset.name}
                          </span>
                          <span className="text-[10px] text-white/45">
                            {preset.creatorHint}
                          </span>
                        </div>
                        <div className="mt-1.5 text-[11px] font-black tracking-tight">
                          <span style={{ color: preset.config.primaryColor }}>
                            {preset.sampleLine}{" "}
                          </span>
                          <span style={{ color: preset.config.highlightColor }}>
                            {preset.sampleHighlight}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="space-y-3 rounded-xl border border-white/10 bg-black/30 p-3.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-white/70">Caption Position Y</span>
                  <span className="font-mono text-white">
                    {clip.captionStyle.positionYPercent}%
                  </span>
                </div>
                <input
                  type="range"
                  min={15}
                  max={85}
                  value={clip.captionStyle.positionYPercent}
                  onChange={(e) =>
                    patchClip({
                      captionStyle: {
                        ...clip.captionStyle,
                        positionYPercent: Number(e.target.value),
                      },
                    })
                  }
                  className="w-full accent-violet-500"
                />

                <div className="grid grid-cols-2 gap-3 pt-1">
                  <label className="flex items-center justify-between rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-2">
                    <span>Highlight Color</span>
                    <input
                      type="color"
                      value={clip.captionStyle.highlightColor}
                      onChange={(e) =>
                        patchClip({
                          captionStyle: {
                            ...clip.captionStyle,
                            highlightColor: e.target.value,
                          },
                        })
                      }
                      className="h-5 w-7 cursor-pointer bg-transparent"
                    />
                  </label>
                  <label className="flex cursor-pointer items-center justify-between rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-2">
                    <span>Auto Emojis</span>
                    <input
                      type="checkbox"
                      checked={clip.captionStyle.autoEmojis}
                      onChange={(e) =>
                        patchClip({
                          captionStyle: {
                            ...clip.captionStyle,
                            autoEmojis: e.target.checked,
                          },
                        })
                      }
                      className="accent-violet-500"
                    />
                  </label>
                </div>
              </div>

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-white/60">
                    Word-Level Transcript
                  </h3>
                  <span className="text-[11px] text-white/40">
                    Click any word to jump or edit
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5 rounded-xl border border-white/10 bg-black/40 p-3">
                  {clip.transcript.map((w, idx) => (
                    <input
                      key={w.id}
                      type="text"
                      value={w.text}
                      onFocus={() => setPlayTimeSec(w.startSec)}
                      onChange={(e) => {
                        const updated = [...clip.transcript];
                        updated[idx] = { ...w, text: e.target.value };
                        patchClip({ transcript: updated });
                      }}
                      style={{ width: `${Math.max(4, w.text.length + 1)}ch` }}
                      className={`rounded border px-1.5 py-0.5 text-center text-xs font-semibold focus:outline-none ${
                        w.isKeyword
                          ? "border-yellow-400/40 bg-yellow-400/10 text-yellow-200"
                          : "border-white/10 bg-white/[0.04] text-white"
                      }`}
                    />
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === "layout" && (
            <div className="space-y-5">
              <div>
                <h2 className="text-sm font-bold text-white">
                  Layout &amp; Auto-Reframe
                </h2>
                <p className="text-xs text-white/50">
                  OpusClip ReframeAnything + StreamLadder Dual-Screen Facecam.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2">
                {(
                  [
                    { id: "auto_reframe", label: "Auto-Reframe" },
                    { id: "dual_screen", label: "Dual-Cam Split" },
                    { id: "reaction_split", label: "Reaction Split" },
                    { id: "fit", label: "Fit Frame" },
                  ] as Array<{ id: LayoutMode; label: string }>
                ).map((mode) => (
                  <button
                    key={mode.id}
                    type="button"
                    onClick={() =>
                      patchClip({
                        layout: { ...clip.layout, mode: mode.id },
                      })
                    }
                    className={`cursor-pointer rounded-xl border px-3 py-2.5 text-xs font-semibold ${
                      clip.layout.mode === mode.id
                        ? "border-violet-400 bg-violet-500/20 text-white"
                        : "border-white/10 bg-black/30 text-white/65"
                    }`}
                  >
                    {mode.label}
                  </button>
                ))}
              </div>

              <div className="space-y-3 rounded-xl border border-white/10 bg-black/30 p-3.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-white/75">
                    Facecam Split Height (Dual-Screen)
                  </span>
                  <span className="font-mono text-white">
                    {clip.layout.splitRatioPercent}%
                  </span>
                </div>
                <input
                  type="range"
                  min={22}
                  max={60}
                  value={clip.layout.splitRatioPercent}
                  onChange={(e) =>
                    patchClip({
                      layout: {
                        ...clip.layout,
                        splitRatioPercent: Number(e.target.value),
                      },
                    })
                  }
                  className="w-full accent-emerald-400"
                />

                <label className="flex cursor-pointer items-center justify-between pt-1">
                  <span>AI Face &amp; Speaker Tracking</span>
                  <input
                    type="checkbox"
                    checked={clip.layout.faceTracking}
                    onChange={(e) =>
                      patchClip({
                        layout: {
                          ...clip.layout,
                          faceTracking: e.target.checked,
                        },
                      })
                    }
                    className="accent-violet-500"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between">
                  <span>TikTok / Reels / Shorts Safe Zones</span>
                  <input
                    type="checkbox"
                    checked={clip.layout.safeZoneOverlay}
                    onChange={(e) =>
                      patchClip({
                        layout: {
                          ...clip.layout,
                          safeZoneOverlay: e.target.checked,
                        },
                      })
                    }
                    className="accent-cyan-400"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between">
                  <span>Protect Gameplay Bottom HUD Region</span>
                  <input
                    type="checkbox"
                    checked={Boolean(clip.layout.protectedRegion)}
                    onChange={(e) =>
                      patchClip({
                        layout: {
                          ...clip.layout,
                          protectedRegion: e.target.checked
                            ? { yPercent: 68, heightPercent: 26 }
                            : undefined,
                        },
                      })
                    }
                    className="accent-emerald-400"
                  />
                </label>

                <div className="border-t border-white/10 pt-2.5">
                  <div className="mb-1.5 text-[11px] font-semibold text-white/70">
                    1-Click Multi-Ratio Edit Variants
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(["9:16", "1:1", "4:5", "16:9"] as AspectRatio[]).map((ar) => (
                      <button
                        key={ar}
                        type="button"
                        onClick={() => void handleCreateVariant(ar)}
                        className="cursor-pointer rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1 text-[11px] font-semibold text-white/80 hover:border-violet-400/50 hover:text-white"
                      >
                        + {ar} Variant
                      </button>
                    ))}
                  </div>
                  {variantMsg && (
                    <p className="mt-1.5 text-[11px] text-emerald-300">{variantMsg}</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {activeTab === "broll" && (
            <div className="space-y-4">
              <div>
                <h2 className="text-sm font-bold text-white">AI B-Roll</h2>
                <p className="text-xs text-white/50">
                  Add contextual stock or AI visual cutaways over your clip.
                </p>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={brollPrompt}
                  onChange={(e) => setBrollPrompt(e.target.value)}
                  placeholder="Describe B-roll (e.g. neon gaming desk)"
                  className="h-9 flex-1 rounded-xl border border-white/10 bg-black/40 px-3 text-xs text-white focus:outline-none"
                />
                <button
                  type="button"
                  onClick={async () => {
                    const start = Number(playTimeSec.toFixed(1));
                    const promptText = brollPrompt.trim() || "AI Stock Cutaway";
                    setBrollPrompt("");
                    const suggested = await suggestClipBRoll(
                      clip.id,
                      promptText,
                      start
                    );
                    if (suggested && suggested.length > 0) {
                      patchClip({ bRoll: [...clip.bRoll, ...suggested] });
                      return;
                    }
                    patchClip({
                      bRoll: [
                        ...clip.bRoll,
                        {
                          id: `br-${Date.now()}`,
                          title: promptText,
                          startSec: start,
                          endSec: Number((start + 2.5).toFixed(1)),
                          thumbnailUrl:
                            "https://images.unsplash.com/photo-1550745165-9bc0b252726f?w=500&auto=format&fit=crop&q=80",
                          style: "pip_top",
                          source: "ai_stock",
                        },
                      ],
                    });
                  }}
                  className="inline-flex h-9 cursor-pointer items-center gap-1 rounded-xl bg-white px-3 text-xs font-semibold text-black hover:bg-zinc-200"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Add</span>
                </button>
              </div>

              <div className="space-y-2">
                {clip.bRoll.map((br) => (
                  <div
                    key={br.id}
                    className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 p-2.5 text-xs"
                  >
                    <div className="flex items-center gap-2.5">
                      <img
                        src={br.thumbnailUrl}
                        alt={br.title}
                        className="h-10 w-14 rounded-lg object-cover"
                      />
                      <div>
                        <div className="font-semibold text-white">
                          {br.title}
                        </div>
                        <div className="font-mono text-[11px] text-white/50">
                          {br.startSec}s → {br.endSec}s
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        patchClip({
                          bRoll: clip.bRoll.filter((x) => x.id !== br.id),
                        })
                      }
                      className="cursor-pointer rounded p-1 text-white/45 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "hook" && (
            <div className="space-y-4">
              <div>
                <h2 className="text-sm font-bold text-white">
                  3-Second AI Hook &amp; Stickers
                </h2>
                <p className="text-xs text-white/50">
                  Maximize scroll-stop rate with opening title banners &amp;
                  Twitch/Kick emotes.
                </p>
              </div>
              <input
                type="text"
                value={clip.hookText}
                onChange={(e) => patchClip({ hookText: e.target.value })}
                className="h-10 w-full rounded-xl border border-white/10 bg-black/40 px-3 text-xs font-bold text-yellow-200 focus:outline-none"
              />
              <button
                type="button"
                onClick={() =>
                  patchClip({
                    overlays: [
                      ...clip.overlays,
                      {
                        id: `ov-${Date.now()}`,
                        label: "AI Hook Banner",
                        kind: "hook_banner",
                        text: clip.hookText || "WAIT FOR IT 🔥",
                        xPercent: 50,
                        yPercent: 14,
                        startSec: 0,
                        endSec: 3.5,
                        accentColor: "#FACC15",
                      },
                    ],
                  })
                }
                className="inline-flex h-9 w-full cursor-pointer items-center justify-center gap-1.5 rounded-xl bg-white text-xs font-semibold text-black hover:bg-zinc-200"
              >
                <Wand2 className="h-3.5 w-3.5" />
                <span>Add Opening Hook Overlay (0s – 3.5s)</span>
              </button>
              <div className="space-y-2">
                {clip.overlays.map((ov) => (
                  <div
                    key={ov.id}
                    className="flex items-center justify-between rounded-xl border border-white/10 bg-black/30 p-2.5 text-xs"
                  >
                    <span className="font-semibold text-yellow-200">
                      {ov.text}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        patchClip({
                          overlays: clip.overlays.filter((x) => x.id !== ov.id),
                        })
                      }
                      className="cursor-pointer text-white/45 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === "audio" && (
            <div className="space-y-4 text-xs">
              <div>
                <h2 className="text-sm font-bold text-white">
                  Audio &amp; AI Cleanup
                </h2>
                <p className="text-xs text-white/50">
                  StreamLadder silence removal + auto-censorship + Opus voice
                  enhance.
                </p>
              </div>
              <div className="space-y-2.5 rounded-xl border border-white/10 bg-black/30 p-3.5">
                {[
                  {
                    key: "voiceEnhance" as const,
                    label: "AI Voice Enhance & Denoise",
                  },
                  {
                    key: "removeSilence" as const,
                    label: "Auto Silence Removal (>0.4s)",
                  },
                  {
                    key: "autoCensorProfanity" as const,
                    label: "Auto-Censor Profanity (Bleep)",
                  },
                  {
                    key: "removeFillerWords" as const,
                    label: "Strip Filler Words (um, uh)",
                  },
                ].map((opt) => (
                  <label
                    key={opt.key}
                    className="flex cursor-pointer items-center justify-between"
                  >
                    <span>{opt.label}</span>
                    <input
                      type="checkbox"
                      checked={clip.audio[opt.key]}
                      onChange={(e) =>
                        patchClip({
                          audio: {
                            ...clip.audio,
                            [opt.key]: e.target.checked,
                          },
                        })
                      }
                      className="accent-violet-500"
                    />
                  </label>
                ))}
              </div>
            </div>
          )}

          {activeTab === "brand" && (
            <div className="space-y-4">
              <div>
                <h2 className="text-sm font-bold text-white">
                  Brand Kits &amp; Presets
                </h2>
                <p className="text-xs text-white/50">
                  1-click apply saved layouts &amp; captions. Watermark is
                  permanently OFF.
                </p>
              </div>
              <div className="space-y-2.5">
                {templates.map((tpl) => {
                  const preset =
                    CAPTION_PRESETS.find((c) => c.id === tpl.captionPresetId) ??
                    CAPTION_PRESETS[0];
                  return (
                    <button
                      key={tpl.id}
                      type="button"
                      onClick={() =>
                        patchClip({
                          captionStyle: preset.config,
                          layout: {
                            ...clip.layout,
                            mode: tpl.layoutMode,
                            aspectRatio: tpl.aspectRatio,
                            splitRatioPercent: tpl.splitRatioPercent,
                          },
                        })
                      }
                      className="w-full cursor-pointer rounded-xl border border-white/10 bg-black/35 p-3 text-left transition-colors hover:border-violet-400/50"
                    >
                      <div className="text-xs font-bold text-white">
                        {tpl.name}
                      </div>
                      <p className="mt-1 text-[11px] text-white/55">
                        {tpl.description}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <div className="flex flex-col items-center justify-between bg-[#09090b] p-6">
          <div className="w-full max-w-[320px]">
            <ClipPreviewPlayer
              clip={clip}
              currentTimeSec={playTimeSec}
              onTimeUpdate={setPlayTimeSec}
              externalPlaying={isPlaying}
              onTogglePlay={() => setIsPlaying((p) => !p)}
            />
          </div>

          <div className="mt-4 w-full max-w-xl">
            <ScoreBadge virality={clip.virality} />
          </div>
        </div>
      </div>

      <div className="border-t border-white/10 bg-[#0d0d10] px-5 py-3">
        <div className="mb-2 flex items-center justify-between text-xs">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setIsPlaying((p) => !p)}
              className="flex h-7 w-7 cursor-pointer items-center justify-center rounded-full bg-white text-black"
            >
              {isPlaying ? (
                <Pause className="h-3.5 w-3.5 fill-current" />
              ) : (
                <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
              )}
            </button>
            <span className="font-mono text-white/80">
              {formatDuration(playTimeSec)} / {formatDuration(clip.durationSec)}
            </span>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-white/50">
            <Scissors className="h-3.5 w-3.5" />
            <span>Sentence-boundary clean cut</span>
          </div>
        </div>

        <input
          type="range"
          min={0}
          max={clip.durationSec}
          step={0.1}
          value={playTimeSec}
          onChange={(e) => setPlayTimeSec(Number(e.target.value))}
          className="w-full accent-white"
        />

        <div className="mt-2 grid grid-cols-1 gap-1.5 text-[10px] font-medium">
          <div className="flex items-center gap-2 rounded bg-violet-500/15 px-2.5 py-1 text-violet-200">
            <Layers className="h-3 w-3" />
            <span>
              Captions Track ({clip.captionStyle.presetId.toUpperCase()})
            </span>
          </div>
          <div className="flex items-center gap-2 rounded bg-emerald-500/10 px-2.5 py-1 text-emerald-200">
            <ShieldCheck className="h-3 w-3" />
            <span>
              Audio Track • Voice Enhance:{" "}
              {clip.audio.voiceEnhance ? "ON" : "OFF"} • Silence Cut:{" "}
              {clip.audio.removeSilence ? "ON" : "OFF"}
            </span>
          </div>
        </div>
      </div>

      {exportModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-white/15 bg-[#151519] p-6 shadow-2xl">
            <h3 className="text-lg font-bold text-white">
              Export Sharp Clip (Free • No Watermark)
            </h3>
            <p className="mt-1 text-xs text-white/60">
              Render {clip.layout.aspectRatio} MP4 with burned-in animated
              captions and 0 watermark.
            </p>

            <div className="mt-4 grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => void handleExport("1080p", "mp4")}
                className="cursor-pointer rounded-xl border border-white/15 bg-white/[0.05] p-3 text-left hover:border-white"
              >
                <div className="text-sm font-bold text-white">1080p Full HD</div>
                <div className="text-[11px] text-emerald-300">
                  {clip.layout.aspectRatio === "16:9"
                    ? "1920×1080"
                    : clip.layout.aspectRatio === "1:1"
                      ? "1080×1080"
                      : clip.layout.aspectRatio === "4:5"
                        ? "1080×1350"
                        : "1080×1920"}{" "}
                  • Free
                </div>
              </button>
              <button
                type="button"
                onClick={() => void handleExport("2k", "mp4")}
                className="cursor-pointer rounded-xl border border-emerald-400/40 bg-emerald-500/15 p-3 text-left hover:border-emerald-300"
              >
                <div className="text-sm font-bold text-white">2K QHD</div>
                <div className="text-[11px] text-emerald-300">
                  {clip.layout.aspectRatio === "16:9"
                    ? "2560×1440"
                    : clip.layout.aspectRatio === "1:1"
                      ? "1440×1440"
                      : clip.layout.aspectRatio === "4:5"
                        ? "1440×1800"
                        : "1440×2560"}{" "}
                  • Free
                </div>
              </button>
            </div>

            <button
              type="button"
              onClick={() => void handleExport(clip.exportQuality, "xml")}
              className="mt-2.5 flex w-full cursor-pointer items-center justify-between rounded-xl border border-white/15 bg-white/[0.04] px-3.5 py-2.5 text-left text-xs font-semibold text-white hover:border-violet-400/60"
            >
              <span>Export Premiere / Final Cut XML (.fcpxml)</span>
              <span className="text-violet-300">Timeline</span>
            </button>

            {exportStatus === "rendering" && (
              <div className="mt-4 flex items-center gap-2 text-xs text-violet-300">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>
                  {exportFormat === "xml"
                    ? "Generating FCPXML v1.9 timeline..."
                    : "Rendering high-bitrate MP4 with burned-in captions..."}
                </span>
              </div>
            )}

            {exportStatus === "ready" && (
              <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/15 p-3 text-xs text-emerald-200">
                Ready! Exported{" "}
                {exportFormat === "xml"
                  ? "Premiere / FCPXML timeline"
                  : `${clip.exportQuality.toUpperCase()} MP4`}{" "}
                with 0 watermark.
                {exportUrl && (
                  <a
                    href={exportUrl}
                    download
                    className="mt-2 block font-semibold underline"
                  >
                    Click to download {exportFormat === "xml" ? "FCPXML" : "MP4"}
                  </a>
                )}
              </div>
            )}

            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setExportModalOpen(false)}
                className="cursor-pointer rounded-lg border border-white/15 px-4 py-1.5 text-xs font-medium text-white hover:bg-white/10"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
