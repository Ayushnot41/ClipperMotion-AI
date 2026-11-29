"use client";

import React, { useState } from "react";
import { CheckCircle2, Plus, Sparkles, Trash2 } from "lucide-react";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { CAPTION_PRESETS } from "@/lib/presets";
import { useStudio } from "@/lib/store";
import type { AspectRatio, CaptionPresetId, LayoutMode } from "@/types/clipper";

export default function BrandTemplatesPage() {
  const { templates, addTemplate, removeTemplate } = useStudio();
  const [name, setName] = useState("");
  const [captionPresetId, setCaptionPresetId] =
    useState<CaptionPresetId>("mozi");
  const [layoutMode, setLayoutMode] = useState<LayoutMode>("dual_screen");
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>("9:16");
  const [splitRatioPercent, setSplitRatioPercent] = useState(38);
  const [savedToast, setSavedToast] = useState(false);

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    const preset =
      CAPTION_PRESETS.find((c) => c.id === captionPresetId) ??
      CAPTION_PRESETS[0];
    addTemplate({
      id: `tpl-${Date.now()}`,
      name: name.trim(),
      description: `${layoutMode === "dual_screen" ? "Dual-Screen Facecam + Gameplay" : "Auto-Reframe"} • ${preset.name} Captions • 0 Watermark`,
      captionPresetId,
      layoutMode,
      aspectRatio,
      primaryColor: preset.config.primaryColor,
      highlightColor: preset.config.highlightColor,
      fontFamily: "Inter",
      introEnabled: false,
      outroEnabled: false,
      watermarkEnabled: false,
      splitRatioPercent,
    });
    setName("");
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 2000);
  };

  return (
    <WorkspaceShell>
      <div className="mx-auto max-w-6xl space-y-8 px-6 py-8">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white">
            <Sparkles className="h-6 w-6 text-violet-400" />
            <span>Brand Templates &amp; Dual-Screen Presets</span>
          </h1>
          <p className="mt-1 text-sm text-white/55">
            Save reusable OpusClip caption styles and StreamLadder facecam
            splits. Watermarks stay permanently disabled.
          </p>
        </div>

        <form
          onSubmit={handleCreate}
          className="grid gap-4 rounded-2xl border border-white/10 bg-[#121216] p-5 md:grid-cols-6 md:items-end"
        >
          <div className="min-w-0 md:col-span-2">
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Template Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Kick Stream Viral Dual-Cam"
              className="h-10 w-full rounded-xl border border-white/10 bg-black/40 px-3 text-xs text-white focus:outline-none"
            />
          </div>

          <div className="min-w-0">
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Layout
            </label>
            <select
              value={layoutMode}
              onChange={(e) => setLayoutMode(e.target.value as LayoutMode)}
              className="h-10 w-full rounded-xl border border-white/10 bg-zinc-900 px-3 text-xs text-white"
            >
              <option value="dual_screen">Dual-Screen Split</option>
              <option value="auto_reframe">Auto-Reframe</option>
              <option value="reaction_split">Reaction Split</option>
            </select>
          </div>

          <div className="min-w-0 md:col-span-2">
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Caption Style ({aspectRatio})
            </label>
            <div className="flex min-w-0 gap-1.5">
              <select
                value={captionPresetId}
                onChange={(e) =>
                  setCaptionPresetId(e.target.value as CaptionPresetId)
                }
                className="h-10 min-w-0 flex-1 rounded-xl border border-white/10 bg-zinc-900 px-2.5 text-xs text-white"
              >
                {CAPTION_PRESETS.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <select
                value={aspectRatio}
                onChange={(e) => setAspectRatio(e.target.value as AspectRatio)}
                className="h-10 w-20 shrink-0 rounded-xl border border-white/10 bg-zinc-900 px-2 text-xs text-white"
              >
                <option value="9:16">9:16</option>
                <option value="1:1">1:1</option>
                <option value="4:5">4:5</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            className="inline-flex h-10 shrink-0 cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-white px-4 text-xs font-semibold text-black hover:bg-zinc-200"
          >
            <Plus className="h-4 w-4" />
            <span>Save Template</span>
          </button>

          <div className="md:col-span-6 flex items-center gap-3 text-xs text-white/60">
            <span>Facecam Split Height: {splitRatioPercent}%</span>
            <input
              type="range"
              min={25}
              max={55}
              value={splitRatioPercent}
              onChange={(e) => setSplitRatioPercent(Number(e.target.value))}
              className="w-48 accent-emerald-400"
            />
            {savedToast && (
              <span className="inline-flex items-center gap-1 text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Saved!
              </span>
            )}
          </div>
        </form>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {templates.map((tpl) => (
            <div
              key={tpl.id}
              className="flex flex-col justify-between rounded-2xl border border-white/10 bg-[#121216] p-5"
            >
              <div>
                <div className="flex items-center justify-between text-xs">
                  <span className="rounded-md bg-white/10 px-2 py-0.5 font-semibold text-white">
                    {tpl.aspectRatio}
                  </span>
                  <span className="font-medium text-emerald-300">
                    0 Watermark
                  </span>
                </div>
                <h2 className="mt-3 text-base font-bold text-white">
                  {tpl.name}
                </h2>
                <p className="mt-1 text-xs leading-5 text-white/55">
                  {tpl.description}
                </p>
              </div>
              <div className="mt-4 flex items-center justify-between gap-2 text-[11px] text-white/60">
                <div className="flex items-center gap-2">
                  <span
                    className="h-3 w-3 rounded-full border border-white/20"
                    style={{ backgroundColor: tpl.highlightColor }}
                  />
                  <span>
                    Preset: {tpl.captionPresetId.toUpperCase()} • Cam{" "}
                    {tpl.splitRatioPercent}%
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => removeTemplate(tpl.id)}
                  title="Delete template"
                  className="cursor-pointer rounded-md p-1 text-white/40 hover:bg-white/10 hover:text-rose-300"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </WorkspaceShell>
  );
}
