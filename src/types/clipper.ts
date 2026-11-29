export type PlatformId =
  | "youtube"
  | "youtube_live"
  | "twitch"
  | "kick"
  | "drive"
  | "vimeo"
  | "zoom"
  | "rumble"
  | "facebook"
  | "linkedin"
  | "twitter"
  | "loom"
  | "riverside"
  | "streamyard"
  | "tiktok"
  | "instagram"
  | "upload"
  | "unknown";

export type AspectRatio = "9:16" | "1:1" | "4:5" | "16:9";
export type ExportQuality = "1080p" | "2k";
export type LayoutMode = "auto_reframe" | "dual_screen" | "reaction_split" | "fill" | "fit";
export type AIModelMode = "clip_anything" | "podcast_talking_head" | "stream_highlights";
export type ClipLengthPreset = "auto" | "under_30" | "30_60" | "60_90" | "90_180";

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  avatarUrl?: string;
  provider: "google" | "apple" | "twitch" | "kick" | "email";
  plan: "Free Forever (No Watermark)";
}

export interface ViralityBreakdown {
  overall: number;
  hook: number;
  flow: number;
  engagement: number;
  trendFit: number;
  reason: string;
}

export interface CaptionWord {
  id: string;
  text: string;
  startSec: number;
  endSec: number;
  isKeyword?: boolean;
  emoji?: string;
}

export type CaptionPresetId =
  | "mozi"
  | "beasty"
  | "karaoke"
  | "pod_p"
  | "simple"
  | "think_media"
  | "popline"
  | "none";

export interface CaptionStyleConfig {
  presetId: CaptionPresetId;
  fontFamily: string;
  fontSizePx: number;
  uppercase: boolean;
  primaryColor: string;
  highlightColor: string;
  strokeColor: string;
  positionYPercent: number;
  wordsPerLine: 1 | 2 | 3 | 4;
  autoEmojis: boolean;
  animation: "bounce" | "pop" | "slide" | "karaoke" | "none";
}

export interface DualScreenCamBox {
  xPercent: number;
  yPercent: number;
  widthPercent: number;
  heightPercent: number;
  borderRadiusPx: number;
  borderColor: string;
  borderWidthPx: number;
}

export interface LayoutConfig {
  mode: LayoutMode;
  aspectRatio: AspectRatio;
  faceTracking: boolean;
  objectTracking: boolean;
  splitRatioPercent: number;
  camBox: DualScreenCamBox;
  safeZoneOverlay: boolean;
  protectedRegion?: {
    yPercent: number;
    heightPercent: number;
  };
}

export interface BRollSegment {
  id: string;
  title: string;
  startSec: number;
  endSec: number;
  thumbnailUrl: string;
  style: "full" | "pip_top" | "split";
  source: "ai_stock" | "ai_generated" | "uploaded";
}

export interface StickerOverlay {
  id: string;
  label: string;
  kind: "hook_banner" | "emote" | "social_tag" | "sfx_badge";
  text: string;
  xPercent: number;
  yPercent: number;
  startSec: number;
  endSec: number;
  accentColor: string;
}

export interface AudioConfig {
  voiceEnhance: boolean;
  removeSilence: boolean;
  silenceThresholdSec: number;
  autoCensorProfanity: boolean;
  removeFillerWords: boolean;
  backgroundMusicTitle: string | null;
  musicVolumePercent: number;
  voiceVolumePercent: number;
}

export interface Clip {
  id: string;
  projectId: string;
  index: number;
  title: string;
  hookText: string;
  description: string;
  hashtags: string[];
  sourceStartSec: number;
  sourceEndSec: number;
  durationSec: number;
  thumbnailUrl: string;
  previewGradient: string;
  videoUrl?: string;
  virality: ViralityBreakdown;
  transcript: CaptionWord[];
  captionStyle: CaptionStyleConfig;
  layout: LayoutConfig;
  bRoll: BRollSegment[];
  overlays: StickerOverlay[];
  audio: AudioConfig;
  exportQuality: ExportQuality;
  watermark: false;
  feedback?: "up" | "down" | null;
  createdAt: string;
}

export type ProjectStatus =
  | "fetching"
  | "transcribing"
  | "analyzing"
  | "reframing"
  | "rendering"
  | "completed"
  | "failed";

export interface CreatorMarker {
  id: string;
  timestampSec: number;
  label: string;
  createdAt?: string;
}

export interface Project {
  id: string;
  title: string;
  channelName: string;
  sourceUrl: string;
  platform: PlatformId;
  thumbnailUrl: string;
  durationSec: number;
  status: ProjectStatus;
  progressPercent: number;
  statusMessage: string;
  shortfallReason?: string;
  markers?: CreatorMarker[];
  aiModel: AIModelMode;
  prompt: string;
  aspectRatio: AspectRatio;
  layoutMode: LayoutMode;
  exportQuality: ExportQuality;
  language: string;
  captionPresetId: CaptionPresetId;
  timeframeStartSec: number;
  timeframeEndSec: number;
  clips: Clip[];
  createdAt: string;
}

export interface CreateProjectPayload {
  sourceUrl: string;
  platform: PlatformId;
  title?: string;
  aiModel: AIModelMode;
  prompt: string;
  clipLength: ClipLengthPreset;
  aspectRatio: AspectRatio;
  layoutMode: LayoutMode;
  exportQuality: ExportQuality;
  language: string;
  captionPresetId: CaptionPresetId;
  timeframeStartSec: number;
  timeframeEndSec: number;
  removeSilence: boolean;
  autoCensorProfanity: boolean;
  autoBRoll: boolean;
  autoHook: boolean;
  targetClipCount?: number;
}

export interface BrandTemplate {
  id: string;
  name: string;
  description: string;
  captionPresetId: CaptionPresetId;
  layoutMode: LayoutMode;
  aspectRatio: AspectRatio;
  primaryColor: string;
  highlightColor: string;
  fontFamily: string;
  introEnabled: boolean;
  outroEnabled: boolean;
  watermarkEnabled: false;
  splitRatioPercent: number;
}

export interface ScheduledPost {
  id: string;
  clipId: string;
  clipTitle: string;
  platform: "youtube_shorts" | "instagram_reels" | "tiktok";
  scheduledDate: string;
  scheduledTime: string;
  status: "scheduled" | "published" | "draft";
  caption: string;
  hashtags: string[];
}

export interface AssetItem {
  id: string;
  name: string;
  kind: "video" | "broll" | "audio" | "emote" | "font";
  durationOrSize: string;
  source: string;
  createdAt: string;
  previewColor: string;
}
