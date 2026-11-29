"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  Captions,
  CheckCircle2,
  Clapperboard,
  Film,
  Flame,
  FolderKanban,
  LayoutGrid,
  Link2,
  List,
  Loader2,
  Mic,
  MonitorPlay,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  Upload,
  Wand2,
  X,
  Zap,
} from "lucide-react";
import {
  API_BASE,
  createClippingProject,
  fetchRemoteProject,
  probeSourceUrl,
  retryProjectApi,
  uploadLocalVideo,
  type ProbeResult,
} from "@/lib/clip-api";
import {
  SUPPORTED_PLATFORMS,
  detectPlatformFromUrl,
  formatDuration,
} from "@/lib/platforms";
import { CAPTION_PRESETS } from "@/lib/presets";
import { useStudio } from "@/lib/store";
import type {
  AIModelMode,
  AspectRatio,
  CaptionPresetId,
  ClipLengthPreset,
  ExportQuality,
  LayoutMode,
  Project,
} from "@/types/clipper";

const PROCESSING_STAGES: Array<{
  status: Project["status"];
  progress: number;
  label: string;
}> = [
  { status: "fetching", progress: 22, label: "Downloading source stream via yt-dlp (1080p/2K)..." },
  { status: "transcribing", progress: 44, label: "Running faster-Whisper word-by-word transcription..." },
  { status: "analyzing", progress: 68, label: "Detecting loud/hype spikes & scoring virality (0–99)..." },
  { status: "reframing", progress: 86, label: "Applying 9:16 facecam tracking & sentence-end cuts..." },
  { status: "completed", progress: 100, label: "Exported sharp 1080p/2K clips with 0 watermark!" },
];

export function HomeDashboard() {
  const router = useRouter();
  const { projects, addProject, updateProject } = useStudio();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [urlInput, setUrlInput] = useState("");
  const [probe, setProbe] = useState<ProbeResult | null>(null);
  const [probing, setProbing] = useState(false);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  // OpusClip + 2short + StreamLadder unified config
  const [aiModel, setAiModel] = useState<AIModelMode>("clip_anything");
  const [prompt, setPrompt] = useState("");
  const [clipLength, setClipLength] = useState<ClipLengthPreset>("30_60");
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>("9:16");
  const [layoutMode, setLayoutMode] = useState<LayoutMode>("auto_reframe");
  const [exportQuality, setExportQuality] = useState<ExportQuality>("2k");
  const [language, setLanguage] = useState("English");
  const [captionPresetId, setCaptionPresetId] = useState<CaptionPresetId>("mozi");
  const [startMin, setStartMin] = useState(0);
  const [endMin, setEndMin] = useState(180);
  const [removeSilence, setRemoveSilence] = useState(true);
  const [autoCensorProfanity, setAutoCensorProfanity] = useState(false);
  const [autoBRoll, setAutoBRoll] = useState(true);
  const [autoHook, setAutoHook] = useState(true);
  const [targetClipCount, setTargetClipCount] = useState<number>(12);

  const [submitting, setSubmitting] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  // Projects list controls
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [filterTab, setFilterTab] = useState<"all" | "streams" | "completed">("all");
  const [searchQuery, setSearchQuery] = useState("");

  const detected = useMemo(() => detectPlatformFromUrl(urlInput), [urlInput]);

  // Debounced URL probing for valid source links
  useEffect(() => {
    if (!urlInput.trim() || !detected.valid) {
      return;
    }
    let active = true;
    const timer = setTimeout(async () => {
      setProbing(true);
      const result = await probeSourceUrl(urlInput);
      if (!active) return;
      setProbe(result);
      if (result.isLiveOrVod) {
        setLayoutMode("dual_screen");
      }
      setEndMin(Math.max(5, Math.ceil(result.durationSec / 60)));
      setShowSettings(true);
      setProbing(false);
    }, 350);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [urlInput, detected.valid]);

  const activeProject = useMemo(
    () => projects.find((p) => p.id === activeJobId) ?? null,
    [projects, activeJobId]
  );

  const filteredProjects = useMemo(() => {
    return projects.filter((p) => {
      if (filterTab === "streams") {
        const streamPlatforms = ["youtube_live", "twitch", "kick", "rumble", "streamyard"];
        if (!streamPlatforms.includes(p.platform)) return false;
      }
      if (filterTab === "completed" && p.status !== "completed") return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        return (
          p.title.toLowerCase().includes(q) ||
          p.channelName.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [projects, filterTab, searchQuery]);

  const handleFileChange = (files: FileList | null) => {
    const file = files?.[0];
    if (!file) return;
    setUploadedFile(file);
    setUrlInput(`upload://${file.name}`);
    setShowSettings(true);
    setProbe({
      platform: "upload",
      title: file.name.replace(/\.[^/.]+$/, ""),
      channelName: "Local Upload",
      channel: "Local Upload",
      durationSec: 640,
      isLiveOrVod: false,
      thumbnailUrl:
        "https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?w=900&auto=format&fit=crop&q=80",
      maxResolution: "2k",
      backendConnected: false,
    } as ProbeResult & { channelName?: string });
  };

  const runSimulatedPipeline = (projectId: string) => {
    PROCESSING_STAGES.forEach((stage, index) => {
      setTimeout(() => {
        updateProject(projectId, {
          status: stage.status,
          progressPercent: stage.progress,
          statusMessage: stage.label,
        });
        if (stage.status === "completed") {
          setTimeout(() => {
            router.push(`/projects/${projectId}`);
          }, 700);
        }
      }, (index + 1) * 950);
    });
  };

  const handleGetFreeClips = async (autoEditMode = false) => {
    if (!urlInput.trim() && !uploadedFile) {
      setUrlInput("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
      return;
    }

    setSubmitting(true);
    try {
      let uploadId: string | undefined;
      if (uploadedFile) {
        const uploaded = await uploadLocalVideo(uploadedFile);
        uploadId = uploaded?.uploadId;
      }

      const { project, isRemote } = await createClippingProject({
        sourceUrl: uploadedFile ? uploadedFile.name : detected.normalizedUrl || urlInput,
        platform: uploadedFile ? "upload" : detected.platform,
        title: probe?.title,
        aiModel,
        prompt: autoEditMode
          ? prompt || "Auto-edit viral hooks, remove silence, add kinetic captions"
          : prompt,
        clipLength,
        aspectRatio,
        layoutMode,
        exportQuality,
        language,
        captionPresetId,
        timeframeStartSec: startMin * 60,
        timeframeEndSec: endMin * 60,
        removeSilence,
        autoCensorProfanity,
        autoBRoll,
        autoHook,
        targetClipCount,
        uploadId,
      });

      addProject(project);
      setActiveJobId(project.id);

      if (isRemote) {
        const pollUntilDone = async () => {
          for (let attempt = 0; attempt < 240; attempt++) {
            await new Promise((r) => setTimeout(r, 2000));
            const fresh = await fetchRemoteProject(project.id);
            if (!fresh) continue;
            updateProject(project.id, fresh);
            if (fresh.status === "completed") {
              router.push(`/projects/${project.id}`);
              return;
            }
            if (fresh.status === "failed") return;
          }
        };

        // Subscribe to real backend SSE progress stream with automatic polling fallback
        try {
          const es = new EventSource(`${API_BASE}/api/projects/${project.id}/events`);
          let terminal = false;
          es.onmessage = (evt) => {
            try {
              const data = JSON.parse(evt.data) as {
                stage?: Project["status"];
                progress?: number;
                message?: string;
                project?: Project;
              };
              if (data.project) {
                updateProject(project.id, data.project);
              } else {
                updateProject(project.id, {
                  status: data.stage || "analyzing",
                  progressPercent: data.progress ?? 50,
                  statusMessage: data.message || "Processing...",
                });
              }
              if (data.stage === "completed") {
                terminal = true;
                es.close();
                router.push(`/projects/${project.id}`);
              } else if (data.stage === "failed") {
                terminal = true;
                es.close();
              }
            } catch {
              // ignore malformed SSE chunk
            }
          };
          es.onerror = () => {
            es.close();
            if (!terminal) void pollUntilDone();
          };
        } catch {
          void pollUntilDone();
        }
      } else {
        runSimulatedPipeline(project.id);
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="opus-hero-glow min-h-full px-5 pb-16 pt-8 md:px-10">
      <div className="mx-auto max-w-6xl space-y-10">
        {/* Hero Drop-Box Section (Exact OpusClip + 2short.ai fusion) */}
        <section className="mx-auto max-w-3xl text-center">
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.05] px-3 py-1 text-xs font-medium text-white/80">
            <Sparkles className="h-3.5 w-3.5 text-violet-400" />
            <span>#1 Free AI Video Clipping Studio • 0 Watermark • Up to 2K</span>
          </div>

          <h1 className="text-3xl font-bold tracking-[-0.03em] text-white sm:text-5xl">
            Drop a video link, get{" "}
            <span className="bg-gradient-to-r from-white via-violet-200 to-emerald-300 bg-clip-text text-transparent">
              viral shorts
            </span>
          </h1>
          <p className="mx-auto mt-3 max-w-xl text-sm text-white/60 sm:text-base">
            Paste any YouTube video, live stream, Twitch, Kick, Rumble, Zoom, or
            Drive link. AI extracts high-retention moments, tracks faces, and
            burns animated captions.
          </p>

          {/* Primary OpusClip Pill Drop Box */}
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFileChange(e.dataTransfer.files);
            }}
            className="mt-7 rounded-2xl border border-white/15 bg-[#141417]/95 p-2 shadow-[0_20px_70px_-20px_rgba(124,58,237,0.35)] backdrop-blur-xl"
          >
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
              <div className="relative flex min-w-0 flex-1 items-center overflow-hidden">
                <Link2 className="ml-3.5 h-4 w-4 shrink-0 text-white/45" />
                <input
                  type="text"
                  size={1}
                  value={urlInput}
                  onChange={(e) => {
                    const value = e.target.value;
                    setUploadedFile(null);
                    setUrlInput(value);
                    if (!value.trim() || !detectPlatformFromUrl(value).valid) {
                      setProbe(null);
                    }
                  }}
                  placeholder="Drop a video link or upload a file (YouTube, Live Stream, Twitch, Kick...)"
                  className="h-12 w-0 min-w-0 flex-1 bg-transparent px-3 text-sm text-white placeholder:text-white/40 focus:outline-none"
                />
                {urlInput && (
                  <span
                    className="mr-2 hidden max-w-[118px] shrink-0 truncate rounded-full border border-white/10 px-2 py-0.5 text-[11px] font-semibold sm:inline-flex"
                    style={{
                      color: detected.badgeColor,
                      backgroundColor: "rgba(255,255,255,0.05)",
                    }}
                  >
                    {probing ? "Probing..." : detected.label}
                  </span>
                )}
              </div>

              <div className="flex shrink-0 items-center gap-2 px-1 pb-1 sm:px-0 sm:pb-0">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="video/mp4,video/quicktime,video/x-matroska,video/webm,audio/mpeg,audio/wav,audio/mp4,.mp3,.wav,.m4a,.mkv,.mov,.mp4,.webm"
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files)}
                />
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Upload MP4 / MOV / MKV / WebM / MP3 / WAV"
                  className="flex h-11 cursor-pointer items-center gap-1.5 rounded-xl border border-white/10 bg-white/[0.06] px-3.5 text-xs font-medium text-white/85 transition-colors hover:bg-white/12"
                >
                  <Upload className="h-4 w-4" />
                  <span className="hidden md:inline">Upload</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleGetFreeClips(false)}
                  disabled={submitting}
                  className="flex h-11 cursor-pointer items-center gap-2 rounded-xl bg-white px-5 text-sm font-semibold text-zinc-950 shadow transition-colors hover:bg-zinc-200 disabled:opacity-60"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <>
                      <span>Get free clips</span>
                      <ArrowRight className="h-4 w-4" />
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => handleGetFreeClips(true)}
                  disabled={submitting}
                  className="hidden h-11 cursor-pointer items-center gap-1.5 rounded-xl border border-white/15 bg-black/40 px-4 text-xs font-semibold text-white transition-colors hover:bg-white/10 sm:inline-flex"
                >
                  <Wand2 className="h-3.5 w-3.5 text-violet-400" />
                  <span>Auto-edit</span>
                </button>
              </div>
            </div>

            {/* Live URL Probe Metadata Card */}
            {probe && (
              <div className="mt-2 flex flex-col items-start justify-between gap-3 rounded-xl border border-white/10 bg-black/45 p-3 text-left sm:flex-row sm:items-center">
                <div className="flex items-center gap-3">
                  <img
                    src={probe.thumbnailUrl}
                    alt={probe.title}
                    className="h-14 w-24 rounded-lg object-cover border border-white/10"
                  />
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-white line-clamp-1">
                        {probe.title}
                      </span>
                      {probe.isLiveOrVod && (
                        <span className="rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-bold uppercase text-rose-300">
                          Stream / VOD
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-[11px] text-white/55">
                      Duration: {formatDuration(probe.durationSec)} • Max Quality:{" "}
                      {probe.maxResolution.toUpperCase()} • Zero Watermark
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setShowSettings((s) => !s)}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-3 py-1.5 text-xs font-medium text-white hover:bg-white/10"
                >
                  <SlidersHorizontal className="h-3.5 w-3.5" />
                  <span>{showSettings ? "Hide options" : "AI Options"}</span>
                </button>
              </div>
            )}
          </div>

          {/* Supported Platforms Line + Customize Toggle */}
          <div className="mt-3 flex flex-wrap items-center justify-center gap-x-2 gap-y-1.5 text-[11px] text-white/45">
            <span>Supports:</span>
            {SUPPORTED_PLATFORMS.slice(0, 9).map((plat) => (
              <span
                key={plat.id}
                className="rounded-md border border-white/10 bg-white/[0.03] px-2 py-0.5 text-white/70"
              >
                {plat.shortName}
              </span>
            ))}
            <button
              type="button"
              onClick={() => setShowSettings((s) => !s)}
              className="ml-1 inline-flex cursor-pointer items-center gap-1 font-semibold text-violet-300 hover:text-violet-200"
            >
              <SlidersHorizontal className="h-3 w-3" />
              <span>{showSettings ? "Hide AI Settings" : "Customize AI Settings"}</span>
            </button>
          </div>

          {/* Expandable OpusClip + StreamLadder + 2short AI Settings Drawer */}
          {showSettings && (
            <motion.div
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-5 rounded-2xl border border-white/12 bg-[#111115] p-5 text-left shadow-2xl"
            >
              <div className="grid gap-5 md:grid-cols-2">
                {/* AI Model & ClipAnything Prompt */}
                <div className="space-y-3">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-white/60">
                    AI Clipping Model
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {[
                      { id: "clip_anything" as const, label: "ClipAnything" },
                      { id: "podcast_talking_head" as const, label: "Podcasts" },
                      { id: "stream_highlights" as const, label: "StreamGPT" },
                    ].map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        onClick={() => setAiModel(m.id)}
                        className={`flex-1 cursor-pointer whitespace-nowrap rounded-xl border px-3 py-2 text-xs font-semibold transition-colors ${
                          aiModel === m.id
                            ? "border-violet-400/60 bg-violet-500/20 text-white"
                            : "border-white/10 bg-white/[0.03] text-white/60 hover:text-white"
                        }`}
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>

                  <label className="block pt-1 text-xs font-semibold uppercase tracking-wider text-white/60">
                    ClipAnything Moment Prompt
                  </label>
                  <input
                    type="text"
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="e.g. Find funny rage reactions, clutches, and high-energy hooks"
                    className="h-10 w-full rounded-xl border border-white/10 bg-black/40 px-3 text-xs text-white placeholder:text-white/35 focus:border-violet-400/50 focus:outline-none"
                  />

                  <div className="grid grid-cols-2 gap-3 pt-1">
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-white/60">
                        Clip Length
                      </label>
                      <select
                        value={clipLength}
                        onChange={(e) =>
                          setClipLength(e.target.value as ClipLengthPreset)
                        }
                        className="h-9 w-full rounded-lg border border-white/10 bg-zinc-900 px-2.5 text-xs text-white"
                      >
                        <option value="auto">Auto (&lt;90s)</option>
                        <option value="under_30">&lt;30s (Fast Viral)</option>
                        <option value="30_60">30s – 60s (Shorts/Reels)</option>
                        <option value="60_90">60s – 90s (Storytelling)</option>
                        <option value="90_180">90s – 3m (Deep Dive)</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-white/60">
                        Language (25+)
                      </label>
                      <select
                        value={language}
                        onChange={(e) => setLanguage(e.target.value)}
                        className="h-9 w-full rounded-lg border border-white/10 bg-zinc-900 px-2.5 text-xs text-white"
                      >
                        <option>English</option>
                        <option>Hindi</option>
                        <option>Spanish</option>
                        <option>Portuguese</option>
                        <option>French</option>
                        <option>German</option>
                        <option>Japanese</option>
                      </select>
                    </div>
                  </div>
                </div>

                {/* Aspect Ratio, StreamLadder Dual-Screen, 2K Quality & Toggles */}
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-white/60">
                        Aspect Ratio
                      </label>
                      <div className="grid grid-cols-4 gap-1.5">
                        {(["9:16", "1:1", "4:5", "16:9"] as AspectRatio[]).map(
                          (ar) => (
                            <button
                              key={ar}
                              type="button"
                              onClick={() => setAspectRatio(ar)}
                              className={`cursor-pointer rounded-lg border py-1.5 text-xs font-semibold ${
                                aspectRatio === ar
                                  ? "border-white bg-white text-black"
                                  : "border-white/10 bg-white/[0.04] text-white/70"
                              }`}
                            >
                              {ar}
                            </button>
                          )
                        )}
                      </div>
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-white/60">
                        Sharp Quality
                      </label>
                      <div className="grid grid-cols-2 gap-1.5">
                        {(
                          [
                            { id: "1080p", label: "1080p HD" },
                            { id: "2k", label: "2K QHD" },
                          ] as const
                        ).map((q) => (
                          <button
                            key={q.id}
                            type="button"
                            onClick={() => setExportQuality(q.id)}
                            className={`cursor-pointer rounded-lg border py-1.5 text-xs font-semibold ${
                              exportQuality === q.id
                                ? "border-emerald-400/60 bg-emerald-500/20 text-emerald-200"
                                : "border-white/10 bg-white/[0.04] text-white/70"
                            }`}
                          >
                            {q.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-white/60">
                      Layout & Reframe Engine
                    </label>
                    <div className="grid grid-cols-3 gap-2">
                      {[
                        { id: "auto_reframe" as const, label: "Auto-Reframe" },
                        { id: "dual_screen" as const, label: "Dual-Cam Split" },
                        { id: "reaction_split" as const, label: "Reaction Split" },
                      ].map((lay) => (
                        <button
                          key={lay.id}
                          type="button"
                          onClick={() => setLayoutMode(lay.id)}
                          className={`cursor-pointer rounded-lg border px-2 py-2 text-[11px] font-semibold ${
                            layoutMode === lay.id
                              ? "border-violet-400/60 bg-violet-500/20 text-white"
                              : "border-white/10 bg-white/[0.04] text-white/65"
                          }`}
                        >
                          {lay.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Caption Style Strip */}
                  <div>
                    <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-white/60">
                      Caption Preset
                    </label>
                    <div className="flex flex-wrap gap-1.5">
                      {CAPTION_PRESETS.slice(0, 6).map((preset) => (
                        <button
                          key={preset.id}
                          type="button"
                          onClick={() => setCaptionPresetId(preset.id)}
                          className={`cursor-pointer rounded-lg border px-2.5 py-1 text-[11px] font-bold transition-colors ${
                            captionPresetId === preset.id
                              ? "border-yellow-400/70 bg-yellow-400/15 text-yellow-200"
                              : "border-white/10 bg-white/[0.04] text-white/70 hover:text-white"
                          }`}
                        >
                          {preset.name}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Stream Timeframe + Mixed Backend Toggles */}
                  <div className="grid grid-cols-2 gap-2 pt-1 text-[11px]">
                    <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5">
                      <input
                        type="checkbox"
                        checked={removeSilence}
                        onChange={(e) => setRemoveSilence(e.target.checked)}
                        className="accent-violet-500"
                      />
                      <span>Silence Removal</span>
                    </label>
                    <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5">
                      <input
                        type="checkbox"
                        checked={autoCensorProfanity}
                        onChange={(e) => setAutoCensorProfanity(e.target.checked)}
                        className="accent-violet-500"
                      />
                      <span>Auto-Censor Bleep</span>
                    </label>
                    <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5">
                      <input
                        type="checkbox"
                        checked={autoBRoll}
                        onChange={(e) => setAutoBRoll(e.target.checked)}
                        className="accent-violet-500"
                      />
                      <span>AI B-Roll Overlays</span>
                    </label>
                    <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5">
                      <input
                        type="checkbox"
                        checked={autoHook}
                        onChange={(e) => setAutoHook(e.target.checked)}
                        className="accent-violet-500"
                      />
                      <span>3s Viral AI Hook</span>
                    </label>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-[11px] text-white/65">
                    <div className="flex items-center gap-2">
                      <span>Stream Window (mins):</span>
                      <input
                        type="number"
                        min={0}
                        max={endMin}
                        value={startMin}
                        onChange={(e) => setStartMin(Number(e.target.value) || 0)}
                        className="w-16 rounded border border-white/10 bg-black/50 px-2 py-1 text-center text-white"
                      />
                      <span>to</span>
                      <input
                        type="number"
                        min={startMin + 1}
                        value={endMin}
                        onChange={(e) => setEndMin(Number(e.target.value) || 60)}
                        className="w-16 rounded border border-white/10 bg-black/50 px-2 py-1 text-center text-white"
                      />
                    </div>

                    <div className="flex items-center gap-1.5">
                      <span>Reels:</span>
                      {[10, 12, 15].map((cnt) => (
                        <button
                          key={cnt}
                          type="button"
                          onClick={() => setTargetClipCount(cnt)}
                          className={`cursor-pointer rounded-md border px-2 py-0.5 font-semibold transition-colors ${
                            targetClipCount === cnt
                              ? "border-violet-400 bg-violet-500/25 text-white"
                              : "border-white/10 bg-black/40 text-white/60 hover:text-white"
                          }`}
                        >
                          {cnt}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>
          )}
        </section>

        {/* Live Processing & Recovery Banner */}
        {activeProject && activeProject.status !== "completed" && (
          <section
            className={`mx-auto max-w-3xl rounded-2xl border p-5 shadow-xl ${
              activeProject.status === "failed"
                ? "border-rose-500/40 bg-[#1d1216]"
                : "border-violet-500/35 bg-[#151321]"
            }`}
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                {activeProject.status === "failed" ? (
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
                ) : (
                  <Loader2 className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-violet-400" />
                )}
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    {activeProject.title}
                  </h2>
                  <p
                    className={`mt-0.5 text-xs leading-5 ${
                      activeProject.status === "failed"
                        ? "text-rose-200/90"
                        : "text-violet-200/80"
                    }`}
                  >
                    {activeProject.statusMessage}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm font-bold text-white">
                  {activeProject.progressPercent}%
                </span>
                {activeProject.status === "failed" && (
                  <button
                    type="button"
                    onClick={() => setActiveJobId(null)}
                    title="Dismiss"
                    className="cursor-pointer rounded-md p-1 text-white/50 hover:bg-white/10 hover:text-white"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>

            {activeProject.status === "failed" ? (
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl bg-white px-3.5 py-1.5 text-xs font-semibold text-black hover:bg-zinc-200"
                >
                  <Upload className="h-3.5 w-3.5" />
                  <span>Upload Video File Instead</span>
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    updateProject(activeProject.id, {
                      status: "fetching",
                      progressPercent: 5,
                      statusMessage: "Retrying from saved checkpoints...",
                    });
                    const retried = await retryProjectApi(activeProject.id);
                    if (retried) updateProject(activeProject.id, retried);
                  }}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-white/15 bg-white/[0.06] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-white/15"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Retry</span>
                </button>
              </div>
            ) : (
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-violet-500 via-fuchsia-500 to-emerald-400 transition-all duration-500"
                  style={{ width: `${activeProject.progressPercent}%` }}
                />
              </div>
            )}
          </section>
        )}

        {/* Quick Actions Strip (OpusClip + 2short + StreamLadder fusion) */}
        <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {[
            {
              title: "ClipAnything",
              desc: "Prompt any moment from streams or videos",
              icon: Sparkles,
              color: "text-violet-400",
              action: () => setShowSettings(true),
            },
            {
              title: "AI Captions",
              desc: "Mozi, Beasty & Karaoke word sync",
              icon: Captions,
              color: "text-yellow-400",
              href: "/captions",
            },
            {
              title: "Dual-Cam Split",
              desc: "Twitch/Kick/YT facecam + gameplay",
              icon: MonitorPlay,
              color: "text-emerald-400",
              action: () => {
                setLayoutMode("dual_screen");
                setShowSettings(true);
              },
            },
            {
              title: "AI B-Roll & Hook",
              desc: "Retention zooms & stock visual cuts",
              icon: Film,
              color: "text-sky-400",
              href: "/editor/clip-101",
            },
            {
              title: "Silence & Bleep",
              desc: "Auto-trim dead air & censor profanity",
              icon: Mic,
              color: "text-rose-400",
              action: () => {
                setRemoveSilence(true);
                setAutoCensorProfanity(true);
                setShowSettings(true);
              },
            },
          ].map((tool) => {
            const Icon = tool.icon;
            const inner = (
              <div className="flex h-full flex-col justify-between rounded-2xl border border-white/10 bg-[#121216] p-4 text-left transition-colors hover:border-white/20 hover:bg-[#17171d]">
                <div className="flex items-center justify-between">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/[0.06]">
                    <Icon className={`h-4 w-4 ${tool.color}`} />
                  </div>
                  <Zap className="h-3.5 w-3.5 text-white/20" />
                </div>
                <div className="mt-3">
                  <div className="text-sm font-semibold text-white">
                    {tool.title}
                  </div>
                  <p className="mt-0.5 text-[11px] leading-4 text-white/50">
                    {tool.desc}
                  </p>
                </div>
              </div>
            );
            return tool.href ? (
              <Link key={tool.title} href={tool.href} className="block">
                {inner}
              </Link>
            ) : (
              <button
                key={tool.title}
                type="button"
                onClick={tool.action}
                className="cursor-pointer text-left"
              >
                {inner}
              </button>
            );
          })}
        </section>

        {/* All Projects Row (Matching OpusClip Dashboard bottom section) */}
        <section className="space-y-4">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-center gap-3">
              <h2 className="flex items-center gap-2 text-lg font-semibold text-white">
                <FolderKanban className="h-5 w-5 text-white/70" />
                <span>All projects</span>
              </h2>
              <div className="flex items-center rounded-lg border border-white/10 bg-white/[0.03] p-0.5 text-xs">
                {(
                  [
                    { id: "all", label: "All" },
                    { id: "streams", label: "Streams" },
                    { id: "completed", label: "Ready" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setFilterTab(tab.id)}
                    className={`cursor-pointer rounded-md px-2.5 py-1 font-medium transition-colors ${
                      filterTab === tab.id
                        ? "bg-white/15 text-white"
                        : "text-white/55 hover:text-white"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search projects..."
                className="h-8 w-44 rounded-lg border border-white/10 bg-white/[0.04] px-3 text-xs text-white placeholder:text-white/40 focus:border-white/25 focus:outline-none"
              />
              <div className="flex items-center rounded-lg border border-white/10 bg-white/[0.04] p-0.5">
                <button
                  type="button"
                  onClick={() => setViewMode("grid")}
                  aria-label="Grid view"
                  className={`cursor-pointer rounded-md p-1.5 ${
                    viewMode === "grid"
                      ? "bg-white/15 text-white"
                      : "text-white/50 hover:text-white"
                  }`}
                >
                  <LayoutGrid className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode("list")}
                  aria-label="List view"
                  className={`cursor-pointer rounded-md p-1.5 ${
                    viewMode === "list"
                      ? "bg-white/15 text-white"
                      : "text-white/50 hover:text-white"
                  }`}
                >
                  <List className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div
            className={
              viewMode === "grid"
                ? "grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
                : "space-y-3"
            }
          >
            {filteredProjects.map((project) => {
              const topScore = Math.max(
                0,
                ...project.clips.map((c) => c.virality.overall)
              );
              return (
                <Link
                  key={project.id}
                  href={`/projects/${project.id}`}
                  className={`group overflow-hidden rounded-2xl border border-white/10 bg-[#121216] transition-colors hover:border-white/25 hover:bg-[#17171d] ${
                    viewMode === "list"
                      ? "flex items-center justify-between gap-4 p-3"
                      : "flex flex-col"
                  }`}
                >
                  <div
                    className={`relative overflow-hidden bg-zinc-900 ${
                      viewMode === "list"
                        ? "h-20 w-36 shrink-0 rounded-xl"
                        : "aspect-video w-full"
                    }`}
                  >
                    <img
                      src={project.thumbnailUrl}
                      alt={project.title}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/25" />
                    <span className="absolute bottom-2 right-2 rounded bg-black/75 px-1.5 py-0.5 font-mono text-[10px] text-white">
                      {formatDuration(project.durationSec)}
                    </span>
                    <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-black/75 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 backdrop-blur">
                      {project.status === "completed" ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      )}
                      {project.clips.length} clips
                    </span>
                  </div>

                  <div className="flex flex-1 flex-col justify-between p-4">
                    <div>
                      <h3 className="line-clamp-2 text-sm font-semibold text-white group-hover:text-violet-200">
                        {project.title}
                      </h3>
                      <p className="mt-1 text-xs text-white/50">
                        {project.channelName} • {project.exportQuality.toUpperCase()} • 0 Watermark
                      </p>
                    </div>
                    <div className="mt-3 flex items-center justify-between text-xs">
                      <span className="inline-flex items-center gap-1 font-semibold text-emerald-300">
                        <Flame className="h-3.5 w-3.5" />
                        Top Score {topScore}/99
                      </span>
                      <span className="inline-flex items-center gap-1 text-white/60 group-hover:text-white">
                        <Clapperboard className="h-3.5 w-3.5" />
                        Open clips
                      </span>
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
