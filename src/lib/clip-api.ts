import { detectPlatformFromUrl } from "@/lib/platforms";
import { CAPTION_PRESETS, buildWords } from "@/lib/presets";
import type {
  AssetItem,
  BRollSegment,
  BrandTemplate,
  Clip,
  CreateProjectPayload,
  ExportQuality,
  PlatformId,
  Project,
  ScheduledPost,
  UserProfile,
} from "@/types/clipper";

export const API_BASE =
  typeof process !== "undefined"
    ? process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
    : "http://localhost:8000";

export const TOKEN_STORAGE_KEY = "clippermotion_token_v1";

function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null) {
  if (typeof window === "undefined") return;
  try {
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

export interface ProbeResult {
  platform: PlatformId;
  title: string;
  channel: string;
  durationSec: number;
  isLiveOrVod: boolean;
  thumbnailUrl: string;
  maxResolution: "1080p" | "2k";
  backendConnected: boolean;
}

export interface ExportJobStatus {
  jobId: string;
  status: "queued" | "rendering" | "ready" | "failed";
  progress: number;
  downloadUrl?: string;
  quality: ExportQuality;
  watermark: false;
}

async function tryBackend<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 3000
): Promise<T | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const token = getStoredToken();
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function loginWithGoogleToken(payload: {
  idToken?: string;
  email?: string;
  name?: string;
}): Promise<{ user: UserProfile; token: string }> {
  const remote = await tryBackend<{ user: UserProfile; token: string }>(
    "/api/auth/google",
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
  if (remote?.user) {
    setStoredToken(remote.token);
    return remote;
  }

  return {
    user: {
      id: "usr-google-demo",
      name: payload.name || "Ayush Creator",
      email: payload.email || "creator@clippermotion.ai",
      provider: "google",
      plan: "Free Forever (No Watermark)",
    },
    token: "local-free-session",
  };
}

export async function loginWithProvider(
  provider: "google" | "apple" | "twitch" | "kick" | "email",
  email?: string
): Promise<{ user: UserProfile; token: string }> {
  const remote = await tryBackend<{ user: UserProfile; token: string }>(
    "/api/auth/email",
    {
      method: "POST",
      body: JSON.stringify({ provider, email }),
    }
  );
  if (remote?.user) {
    if (remote.token) setStoredToken(remote.token);
    return remote;
  }

  const names: Record<typeof provider, string> = {
    google: "Google Creator",
    apple: "Apple Creator",
    twitch: "Twitch Streamer",
    kick: "Kick Streamer",
    email: email ? email.split("@")[0] : "Free Creator",
  };

  return {
    user: {
      id: `usr-${provider}-free`,
      name: names[provider],
      email: email || `${provider}@clippermotion.ai`,
      provider,
      plan: "Free Forever (No Watermark)",
    },
    token: "local-free-session",
  };
}

export async function probeSourceUrl(url: string): Promise<ProbeResult> {
  const detected = detectPlatformFromUrl(url);
  const remote = await tryBackend<ProbeResult>(
    "/api/projects/probe-url",
    {
      method: "POST",
      body: JSON.stringify({ url: detected.normalizedUrl || url }),
    },
    20000
  );

  if (remote) {
    return { ...remote, backendConnected: true };
  }

  const ytThumb =
    detected.videoId && detected.platform.startsWith("youtube")
      ? `https://i.ytimg.com/vi/${detected.videoId}/hqdefault.jpg`
      : "https://images.unsplash.com/photo-1611162617474-5b21e879e113?w=900&auto=format&fit=crop&q=80";

  return {
    platform: detected.platform,
    title: detected.isStream
      ? `${detected.label} — Full Broadcast Capture`
      : `${detected.label} — Source Video Ready`,
    channel: detected.platform === "twitch" ? "Twitch Channel" : "Creator Stream",
    durationSec: detected.isStream ? 10840 : 1920,
    isLiveOrVod: detected.isStream,
    thumbnailUrl: ytThumb,
    maxResolution: "2k",
    backendConnected: false,
  };
}

export async function uploadLocalVideo(
  file: File
): Promise<{ uploadId: string; filename: string; durationSec: number } | null> {
  try {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/api/uploads`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) return null;
    return (await res.json()) as {
      uploadId: string;
      filename: string;
      durationSec: number;
    };
  } catch {
    return null;
  }
}

const CLIP_TEMPLATES: Array<{
  title: string;
  streamTitle: string;
  hook: string;
  reason: string;
  gradient: string;
  words: Array<{ text: string; keyword?: boolean; emoji?: string }>;
  tags: string[];
}> = [
  {
    title: "The Turning Point Nobody Saw Coming",
    streamTitle: "0.2 Seconds Left — Insane Live Clutch Peak",
    hook: "WAIT FOR THIS EXACT MOMENT 🔥",
    reason: "High vocal energy spike + strong opening hook + tight pacing.",
    gradient: "from-violet-950 via-zinc-900 to-cyan-950",
    words: [
      { text: "EVERYONE" }, { text: "MISSED" }, { text: "THIS" },
      { text: "EXACT", keyword: true, emoji: "🔥" }, { text: "MOMENT" },
      { text: "WATCH" }, { text: "WHAT" }, { text: "HAPPENS", keyword: true, emoji: "⚡" },
      { text: "RIGHT" }, { text: "HERE!" },
    ],
    tags: ["#shorts", "#viral", "#trending", "#clippermotion"],
  },
  {
    title: "The Unfiltered Reaction That Broke Chat",
    streamTitle: "Chat Exploded Over This Unscripted Live Reaction",
    hook: "NOBODY EXPECTED THAT 🤯",
    reason: "Strong sentiment contrast + rapid reaction buildup + punchy payoff.",
    gradient: "from-emerald-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "WAIT" }, { text: "DID" }, { text: "THAT" },
      { text: "ACTUALLY", keyword: true, emoji: "🤯" }, { text: "JUST" },
      { text: "HAPPEN" }, { text: "ON" }, { text: "LIVE", keyword: true },
      { text: "STREAM?!" },
    ],
    tags: ["#youtubeshorts", "#instareels", "#highlights"],
  },
  {
    title: "Why 95% of People Get This Wrong",
    streamTitle: "The Brutally Honest Strategy Callout mid-Stream",
    hook: "STOP DOING THIS WRONG ⚠️",
    reason: "Pattern-interrupt contrarian hook drives high 3-second hold rate.",
    gradient: "from-fuchsia-950 via-zinc-900 to-slate-950",
    words: [
      { text: "STOP" }, { text: "SCROLLING" }, { text: "IF" },
      { text: "YOU" }, { text: "STILL" }, { text: "DO", keyword: true },
      { text: "THIS" }, { text: "MISTAKE", keyword: true, emoji: "⚠️" },
    ],
    tags: ["#reels", "#tiktok", "#growth", "#shorts"],
  },
  {
    title: "One Move Changed the Entire Outcome",
    streamTitle: "Clutch Micro-Play That Flipped the Whole Match",
    hook: "WATCH THE LAST 3 SECONDS ⚡",
    reason: "Escalating tension curve + clean sentence-boundary resolution.",
    gradient: "from-sky-950 via-zinc-900 to-indigo-950",
    words: [
      { text: "ONE" }, { text: "SPLIT", keyword: true }, { text: "SECOND" },
      { text: "CHANGED" }, { text: "THE" }, { text: "ENTIRE", keyword: true, emoji: "⚡" },
      { text: "OUTCOME!" },
    ],
    tags: ["#clutch", "#viralreels", "#shorts"],
  },
  {
    title: "The Hidden Trick Pros Won't Tell You",
    streamTitle: "Pro Breakdown Exposed Live on Broadcast",
    hook: "SAVE THIS BEFORE YOU FORGET 💡",
    reason: "High save-intent instructional snippet with clear key takeaways.",
    gradient: "from-amber-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "HERE" }, { text: "IS" }, { text: "THE" },
      { text: "EXACT", keyword: true, emoji: "💡" }, { text: "SECRET" },
      { text: "NOBODY" }, { text: "TALKS", keyword: true }, { text: "ABOUT!" },
    ],
    tags: ["#protips", "#viral", "#youtubeshorts"],
  },
  {
    title: "He Predicted It Down to the Second",
    streamTitle: "Instant Replay Prediction Caught on Camera",
    hook: "HOW DID HE CALL THIS?! 🎯",
    reason: "Payoff loop creates immediate rewatch & comment engagement.",
    gradient: "from-rose-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "LOOK" }, { text: "AT" }, { text: "HOW" },
      { text: "HE" }, { text: "CALLED", keyword: true, emoji: "🎯" },
      { text: "THIS" }, { text: "FRAME" }, { text: "BY" },
      { text: "FRAME!", keyword: true },
    ],
    tags: ["#insane", "#fyp", "#reelsviral"],
  },
  {
    title: "From Disaster to Comeback in 15 Seconds",
    streamTitle: "Down to Zero Health — Unbelievable Recovery",
    hook: "DON'T BLINK RIGHT NOW 👀",
    reason: "Strong underdog turnaround arc maximizes completion rate.",
    gradient: "from-cyan-950 via-zinc-900 to-violet-950",
    words: [
      { text: "ZERO" }, { text: "CHANCE", keyword: true, emoji: "👀" },
      { text: "AND" }, { text: "THEN" }, { text: "THIS" },
      { text: "COMEBACK", keyword: true }, { text: "HAPPENED!" },
    ],
    tags: ["#comeback", "#shorts", "#trending"],
  },
  {
    title: "The One Rule That Doubles Output",
    streamTitle: "2-Minute Deep Dive Distilled Into 38 Seconds",
    hook: "THIS RULE CHANGES EVERYTHING 🚀",
    reason: "Dense actionable insight packaged cleanly with zero dead air.",
    gradient: "from-indigo-950 via-zinc-900 to-emerald-950",
    words: [
      { text: "APPLY" }, { text: "THIS" }, { text: "SINGLE", keyword: true, emoji: "🚀" },
      { text: "RULE" }, { text: "EVERY" }, { text: "SINGLE", keyword: true },
      { text: "DAY!" },
    ],
    tags: ["#productivity", "#creators", "#reels"],
  },
  {
    title: "When the Mic Caught Everything Uncut",
    streamTitle: "Hot-Mic Moment That Sent Everyone Laughing",
    hook: "TURN SOUND ON FOR THIS 🔊",
    reason: "High comedic timing + expressive facecam close-up framing.",
    gradient: "from-purple-950 via-zinc-900 to-pink-950",
    words: [
      { text: "NO" }, { text: "WAY", keyword: true, emoji: "🔊" },
      { text: "THAT" }, { text: "JUST" }, { text: "WENT" },
      { text: "OUT" }, { text: "LIVE!", keyword: true },
    ],
    tags: ["#funny", "#livestream", "#tiktok"],
  },
  {
    title: "The Fastest Breakdown You'll Watch Today",
    streamTitle: "60-Second Rapid Recap of the Stream Highlight",
    hook: "WATCH BEFORE IT GETS CLIPPED ⏱️",
    reason: "Fast cadence with keyword captions boosts average watch percentage.",
    gradient: "from-teal-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "READ" }, { text: "THE" }, { text: "SCREEN", keyword: true, emoji: "⏱️" },
      { text: "WATCH" }, { text: "HOW" }, { text: "FAST", keyword: true },
      { text: "IT" }, { text: "MOVES!" },
    ],
    tags: ["#breakdown", "#shorts", "#viral"],
  },
  {
    title: "Every Frame Matters in This Sequence",
    streamTitle: "Frame-Perfect Execution Under Live Pressure",
    hook: "WAIT FOR THE SLOW-MO 🔍",
    reason: "Visual reveal hook drives replays in mobile vertical feeds.",
    gradient: "from-orange-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "EVERY" }, { text: "SINGLE" }, { text: "FRAME", keyword: true, emoji: "🔍" },
      { text: "COUNTED" }, { text: "IN" }, { text: "THIS", keyword: true },
      { text: "CLIP!" },
    ],
    tags: ["#highlight", "#fyp", "#reels"],
  },
  {
    title: "The Moment Everyone Replayed 10 Times",
    streamTitle: "Most Replayed Peak Timestamp From the Broadcast",
    hook: "MOST REPLAYED PART 🔥",
    reason: "Audience retention heat-spike aligns directly with stream climax.",
    gradient: "from-blue-950 via-zinc-900 to-violet-950",
    words: [
      { text: "THIS" }, { text: "WAS" }, { text: "THE" },
      { text: "MOST" }, { text: "REPLAYED", keyword: true, emoji: "🔥" },
      { text: "MOMENT!" },
    ],
    tags: ["#mostreplayed", "#shorts", "#viral"],
  },
  {
    title: "Boldest Call Made Live on Air",
    streamTitle: "High-Stakes Live Call That Shocked Co-Hosts",
    hook: "HE ACTUALLY SAID IT 🎤",
    reason: "Polarizing opinion hook sparks strong comment thread velocity.",
    gradient: "from-red-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "NOBODY" }, { text: "WAS" }, { text: "READY", keyword: true, emoji: "🎤" },
      { text: "FOR" }, { text: "THAT" }, { text: "BOLD", keyword: true },
      { text: "TAKE!" },
    ],
    tags: ["#hottake", "#podcast", "#shorts"],
  },
  {
    title: "Why This Detail Went Completely Viral",
    streamTitle: "Tiny Background Detail Everyone Spotted Late",
    hook: "DID YOU SPOT THIS?! 🤯",
    reason: "Curiosity-gap opener prompts viewers to rewatch the full loop.",
    gradient: "from-lime-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "LOOK" }, { text: "CLOSER" }, { text: "AT" },
      { text: "THAT" }, { text: "TINY", keyword: true, emoji: "🤯" },
      { text: "DETAIL!" },
    ],
    tags: ["#viral", "#reels", "#foryou"],
  },
  {
    title: "Grand Finale Peak With Pure Energy",
    streamTitle: "Final Minute Hype Explosion Before Outro",
    hook: "BEST ENDING OF THE STREAM 🏆",
    reason: "Closing high-decibel peak delivers high share-to-watch ratio.",
    gradient: "from-yellow-950 via-zinc-900 to-zinc-950",
    words: [
      { text: "WHAT" }, { text: "A" }, { text: "MASSIVE", keyword: true, emoji: "🏆" },
      { text: "ENDING" }, { text: "TO" }, { text: "THE" },
      { text: "WHOLE" }, { text: "SHOW!", keyword: true },
    ],
    tags: ["#finale", "#shorts", "#clippermotion"],
  },
];

function durationRangeForPreset(preset: CreateProjectPayload["clipLength"]): [number, number] {
  if (preset === "under_30") return [22, 29];
  if (preset === "60_90") return [62, 84];
  if (preset === "90_180") return [94, 138];
  return [34, 54];
}

export async function createClippingProject(
  payload: CreateProjectPayload & { uploadId?: string }
): Promise<{ project: Project; isRemote: boolean }> {
  const targetClipCount = Math.min(15, Math.max(10, payload.targetClipCount ?? 12));
  const remote = await tryBackend<{ project: Project }>(
    "/api/projects",
    {
      method: "POST",
      body: JSON.stringify({ ...payload, targetClipCount }),
    },
    10000
  );

  if (remote?.project) {
    return { project: remote.project, isRemote: true };
  }

  const probe = await probeSourceUrl(payload.sourceUrl);
  const preset =
    CAPTION_PRESETS.find((p) => p.id === payload.captionPresetId) ??
    CAPTION_PRESETS[0];
  const projectId = `proj-${Date.now()}`;
  const isStream = probe.isLiveOrVod;
  const baseStart = payload.timeframeStartSec;
  const totalWindow = Math.max(600, (payload.timeframeEndSec || probe.durationSec) - baseStart);
  const [minDur, maxDur] = durationRangeForPreset(payload.clipLength);

  const clips: Clip[] = CLIP_TEMPLATES.slice(0, targetClipCount).map((tpl, i) => {
    const overall = Math.max(85, 99 - Math.floor(i * 0.9));
    const dur = minDur + ((i * 5) % Math.max(1, maxDur - minDur + 1));
    const slotOffset = Math.floor(((i + 0.5) / targetClipCount) * Math.max(1, totalWindow - dur));
    const startSec = baseStart + slotOffset;
    const baseTitle = isStream ? tpl.streamTitle : tpl.title;
    const promptPrefix = payload.prompt.trim()
      ? `${payload.prompt.trim().slice(0, 26)}: `
      : "";

    return {
      id: `clip-${Date.now()}-${i + 1}`,
      projectId,
      index: i + 1,
      title: i === 0 && promptPrefix ? `${promptPrefix}${baseTitle}` : baseTitle,
      hookText: tpl.hook.replace(/\s[^\w\s]+$/, ""),
      description: tpl.reason,
      hashtags: tpl.tags,
      sourceStartSec: startSec,
      sourceEndSec: startSec + dur,
      durationSec: dur,
      thumbnailUrl: probe.thumbnailUrl,
      previewGradient: tpl.gradient,
      virality: {
        overall,
        hook: Math.min(99, overall + 1),
        flow: Math.max(84, overall - 2),
        engagement: Math.max(85, overall - 1),
        trendFit: Math.max(85, overall - (i % 3)),
        reason: tpl.reason,
      },
      transcript: buildWords(tpl.words),
      captionStyle: preset.config,
      layout: {
        mode: payload.layoutMode,
        aspectRatio: payload.aspectRatio,
        faceTracking: true,
        objectTracking: true,
        splitRatioPercent: i % 2 === 0 ? 38 : 40,
        camBox: {
          xPercent: 0,
          yPercent: 0,
          widthPercent: 100,
          heightPercent: i % 2 === 0 ? 38 : 40,
          borderRadiusPx: 0,
          borderColor: "#ffffff",
          borderWidthPx: 0,
        },
        safeZoneOverlay: false,
      },
      bRoll:
        payload.autoBRoll && i % 2 === 0
          ? [
              {
                id: `br-${Date.now()}-${i + 1}`,
                title: "AI Contextual B-Roll",
                startSec: 2.2,
                endSec: 4.8,
                thumbnailUrl: probe.thumbnailUrl,
                style: "pip_top",
                source: "ai_stock",
              },
            ]
          : [],
      overlays: payload.autoHook
        ? [
            {
              id: `ov-${Date.now()}-${i + 1}`,
              label: "AI Hook",
              kind: "hook_banner",
              text: tpl.hook,
              xPercent: 50,
              yPercent: 12,
              startSec: 0,
              endSec: 3.0,
              accentColor: "#FACC15",
            },
          ]
        : [],
      audio: {
        voiceEnhance: true,
        removeSilence: payload.removeSilence,
        silenceThresholdSec: 0.4,
        autoCensorProfanity: payload.autoCensorProfanity,
        removeFillerWords: true,
        backgroundMusicTitle: null,
        musicVolumePercent: 15,
        voiceVolumePercent: 100,
      },
      exportQuality: payload.exportQuality,
      watermark: false,
      feedback: null,
      createdAt: new Date().toISOString(),
    };
  });

  const project: Project = {
    id: projectId,
    title: payload.title || probe.title,
    channelName: probe.channel,
    sourceUrl: payload.sourceUrl,
    platform: payload.platform || probe.platform,
    thumbnailUrl: probe.thumbnailUrl,
    durationSec: payload.timeframeEndSec || probe.durationSec,
    status: "fetching",
    progressPercent: 12,
    statusMessage: `Fetching high-bitrate 1080p/2K stream to generate ${clips.length} viral reels...`,
    aiModel: payload.aiModel,
    prompt: payload.prompt,
    aspectRatio: payload.aspectRatio,
    layoutMode: payload.layoutMode,
    exportQuality: payload.exportQuality,
    language: payload.language,
    captionPresetId: payload.captionPresetId,
    timeframeStartSec: payload.timeframeStartSec,
    timeframeEndSec: payload.timeframeEndSec || probe.durationSec,
    createdAt: new Date().toISOString(),
    clips,
  };

  return { project, isRemote: false };
}

function resolveDownloadUrl(downloadUrl?: string): string | undefined {
  if (!downloadUrl) return undefined;
  return downloadUrl.startsWith("http")
    ? downloadUrl
    : `${API_BASE}${downloadUrl}`;
}

export async function exportClipFree(
  clip: Clip,
  quality: ExportQuality,
  format: "mp4" | "xml" = "mp4"
): Promise<ExportJobStatus> {
  const remote = await tryBackend<ExportJobStatus>(
    `/api/clips/${clip.id}/export`,
    {
      method: "POST",
      body: JSON.stringify({
        quality,
        aspectRatio: clip.layout.aspectRatio,
        format,
        watermark: false,
        captionStyle: clip.captionStyle,
        layout: clip.layout,
        transcript: clip.transcript,
      }),
    },
    120000
  );
  if (remote) {
    let current = remote;
    for (
      let attempt = 0;
      attempt < 45 &&
      (current.status === "queued" || current.status === "rendering");
      attempt++
    ) {
      await new Promise((r) => setTimeout(r, 1200));
      const polled = await tryBackend<ExportJobStatus>(
        `/api/exports/${current.jobId}`,
        { method: "GET" },
        5000
      );
      if (!polled) break;
      current = polled;
    }
    return {
      ...current,
      watermark: false,
      downloadUrl: resolveDownloadUrl(current.downloadUrl),
    };
  }

  return {
    jobId: `exp-${Date.now()}`,
    status: "ready",
    progress: 100,
    downloadUrl: clip.videoUrl,
    quality,
    watermark: false,
  };
}

export async function fetchRemoteWorkspaceState(): Promise<{
  projects?: Project[];
  templates?: BrandTemplate[];
  scheduledPosts?: ScheduledPost[];
  assets?: AssetItem[];
}> {
  const [projRes, tplRes, calRes, assetRes] = await Promise.all([
    tryBackend<{ projects: Project[] }>("/api/projects"),
    tryBackend<{ templates: BrandTemplate[] }>("/api/templates"),
    tryBackend<{ posts: ScheduledPost[] }>("/api/calendar"),
    tryBackend<{ assets: AssetItem[] }>("/api/assets"),
  ]);
  return {
    projects: projRes?.projects,
    templates: tplRes?.templates,
    scheduledPosts: calRes?.posts,
    assets: assetRes?.assets,
  };
}

export async function syncDeleteProject(id: string) {
  await tryBackend(`/api/projects/${id}`, { method: "DELETE" });
}

export async function syncPatchClip(clipId: string, patch: Partial<Clip>) {
  await tryBackend(`/api/clips/${clipId}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function suggestClipBRoll(
  clipId: string,
  prompt: string,
  timestampSec: number
): Promise<BRollSegment[] | null> {
  const res = await tryBackend<{ segments: BRollSegment[] }>(
    `/api/clips/${clipId}/broll/suggest`,
    {
      method: "POST",
      body: JSON.stringify({ prompt, timestampSec }),
    }
  );
  return res?.segments ?? null;
}

export async function syncCreateTemplate(template: BrandTemplate) {
  await tryBackend("/api/templates", {
    method: "POST",
    body: JSON.stringify(template),
  });
}

export async function syncCreateCalendarPost(post: ScheduledPost) {
  await tryBackend("/api/calendar", {
    method: "POST",
    body: JSON.stringify(post),
  });
}

export async function syncDeleteCalendarPost(postId: string) {
  await tryBackend(`/api/calendar/${postId}`, { method: "DELETE" });
}

export async function syncCreateAsset(asset: AssetItem) {
  await tryBackend("/api/assets", {
    method: "POST",
    body: JSON.stringify(asset),
  });
}

export async function syncDeleteTemplate(templateId: string) {
  await tryBackend(`/api/templates/${templateId}`, { method: "DELETE" });
}

export async function syncDeleteAsset(assetId: string) {
  await tryBackend(`/api/assets/${assetId}`, { method: "DELETE" });
}

export async function fetchRemoteProject(projectId: string): Promise<Project | null> {
  const res = await tryBackend<{ project: Project }>(`/api/projects/${projectId}`);
  return res?.project ?? null;
}

export async function retryProjectApi(projectId: string): Promise<Project | null> {
  const res = await tryBackend<{ project: Project }>(`/api/projects/${projectId}/retry`, {
    method: "POST",
  });
  return res?.project ?? null;
}

export async function searchProjectMomentsApi(
  projectId: string,
  query: string
): Promise<Array<{ clipId: string; title: string; sourceStartSec: number; matchedTerms: string[] }>> {
  const res = await tryBackend<{
    moments: Array<{ clipId: string; title: string; sourceStartSec: number; matchedTerms: string[] }>;
  }>(`/api/projects/${projectId}/moments?q=${encodeURIComponent(query)}`);
  return res?.moments ?? [];
}

export async function rerankProjectClipsApi(
  projectId: string,
  prompt: string
): Promise<Clip[] | null> {
  const res = await tryBackend<{ clips: Clip[] }>(`/api/projects/${projectId}/rerank`, {
    method: "POST",
    body: JSON.stringify({ prompt }),
  });
  return res?.clips ?? null;
}

export async function createClipVariantApi(
  clipId: string,
  aspectRatio: "9:16" | "1:1" | "4:5" | "16:9"
): Promise<Clip | null> {
  const res = await tryBackend<{ clip: Clip }>(`/api/clips/${clipId}/variants`, {
    method: "POST",
    body: JSON.stringify({ aspectRatio }),
  });
  return res?.clip ?? null;
}
