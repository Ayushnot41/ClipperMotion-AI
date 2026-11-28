"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Pause, Play, Volume2, VolumeX } from "lucide-react";
import { formatDuration } from "@/lib/platforms";
import type { Clip } from "@/types/clipper";

interface ClipPreviewPlayerProps {
  clip: Clip;
  currentTimeSec?: number;
  onTimeUpdate?: (sec: number) => void;
  externalPlaying?: boolean;
  onTogglePlay?: () => void;
  compact?: boolean;
}

export function ClipPreviewPlayer({
  clip,
  currentTimeSec,
  onTimeUpdate,
  externalPlaying,
  onTogglePlay,
  compact = false,
}: ClipPreviewPlayerProps) {
  const [internalPlaying, setInternalPlaying] = useState(false);
  const [internalTime, setInternalTime] = useState(0);
  const [muted, setMuted] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const isPlaying = externalPlaying ?? internalPlaying;
  const activeTime = currentTimeSec ?? internalTime;

  const togglePlay = () => {
    if (onTogglePlay) {
      onTogglePlay();
      return;
    }
    setInternalPlaying((p) => !p);
  };

  useEffect(() => {
    if (clip.videoUrl && videoRef.current) {
      if (isPlaying) {
        videoRef.current.play().catch(() => {});
      } else {
        videoRef.current.pause();
      }
    }
  }, [isPlaying, clip.videoUrl]);

  useEffect(() => {
    if (clip.videoUrl || !isPlaying) return;
    const interval = setInterval(() => {
      const next = activeTime + 0.1;
      const wrapped = next >= clip.durationSec ? 0 : Number(next.toFixed(2));
      if (onTimeUpdate) {
        onTimeUpdate(wrapped);
      } else {
        setInternalTime(wrapped);
      }
    }, 100);
    return () => clearInterval(interval);
  }, [isPlaying, activeTime, clip.durationSec, clip.videoUrl, onTimeUpdate]);

  const activeWordIndex = useMemo(() => {
    const idx = clip.transcript.findIndex(
      (w) => activeTime >= w.startSec && activeTime <= w.endSec
    );
    if (idx >= 0) return idx;
    if (clip.transcript.length === 0) return -1;
    const loopSec =
      clip.transcript[clip.transcript.length - 1]?.endSec || clip.durationSec;
    const modTime = loopSec > 0 ? activeTime % loopSec : 0;
    const loopIdx = clip.transcript.findIndex(
      (w) => modTime >= w.startSec && modTime <= w.endSec
    );
    return loopIdx >= 0 ? loopIdx : 0;
  }, [activeTime, clip.transcript, clip.durationSec]);

  const visibleWords = useMemo(() => {
    if (clip.captionStyle.presetId === "none" || clip.transcript.length === 0) {
      return [];
    }
    const perLine = clip.captionStyle.wordsPerLine || 2;
    const safeIdx = Math.max(0, activeWordIndex);
    const chunkStart = Math.floor(safeIdx / perLine) * perLine;
    return clip.transcript.slice(chunkStart, chunkStart + perLine);
  }, [clip.transcript, clip.captionStyle, activeWordIndex]);

  const activeBRoll = useMemo(
    () =>
      clip.bRoll.find(
        (b) => activeTime >= b.startSec && activeTime <= b.endSec
      ),
    [clip.bRoll, activeTime]
  );

  const activeOverlays = useMemo(
    () =>
      clip.overlays.filter(
        (o) => activeTime >= o.startSec && activeTime <= o.endSec
      ),
    [clip.overlays, activeTime]
  );

  const aspectClass =
    clip.layout.aspectRatio === "1:1"
      ? "aspect-square"
      : clip.layout.aspectRatio === "4:5"
      ? "aspect-[4/5]"
      : clip.layout.aspectRatio === "16:9"
      ? "aspect-video"
      : "aspect-[9/16]";

  const isDualScreen =
    clip.layout.mode === "dual_screen" || clip.layout.mode === "reaction_split";

  return (
    <div
      className={`group relative w-full overflow-hidden rounded-2xl border border-white/15 bg-black shadow-2xl ${aspectClass}`}
    >
      {clip.videoUrl ? (
        <video
          ref={videoRef}
          src={clip.videoUrl}
          poster={clip.thumbnailUrl}
          muted={muted}
          playsInline
          loop
          onTimeUpdate={(e) => {
            const t = e.currentTarget.currentTime;
            if (onTimeUpdate) onTimeUpdate(t);
            else setInternalTime(t);
          }}
          className="h-full w-full object-cover"
        />
      ) : isDualScreen ? (
        /* StreamLadder Dual-Screen Split Preview */
        <div className="flex h-full w-full flex-col">
          <div
            className="relative w-full overflow-hidden border-b border-white/20 bg-zinc-900"
            style={{ height: `${clip.layout.splitRatioPercent}%` }}
          >
            <img
              src={clip.thumbnailUrl}
              alt="Facecam region"
              className="h-full w-full object-cover object-top brightness-105 contrast-105"
            />
            <span className="absolute left-2.5 top-2.5 rounded bg-black/65 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300 backdrop-blur">
              Facecam Track
            </span>
          </div>
          <div className="relative flex-1 overflow-hidden bg-zinc-950">
            <img
              src={clip.thumbnailUrl}
              alt="Gameplay / Main stage"
              className="h-full w-full scale-110 object-cover object-center"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-transparent to-black/20" />
            <span className="absolute left-2.5 top-2.5 rounded bg-black/65 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-violet-300 backdrop-blur">
              Gameplay / Canvas
            </span>
          </div>
        </div>
      ) : (
        /* OpusClip Auto-Reframe Single Stage */
        <div className="relative h-full w-full overflow-hidden bg-zinc-950">
          <img
            src={clip.thumbnailUrl}
            alt={clip.title}
            className="h-full w-full object-cover transition-transform duration-700"
            style={{
              transform: isPlaying ? "scale(1.06)" : "scale(1.02)",
            }}
          />
          <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/15 to-black/30" />
          {clip.layout.faceTracking && !compact && (
            <div className="pointer-events-none absolute left-1/2 top-[28%] h-24 w-20 -translate-x-1/2 rounded-xl border border-emerald-400/55 bg-emerald-400/5">
              <span className="absolute -top-4 left-0 rounded bg-emerald-500/80 px-1 py-0.5 text-[9px] font-bold uppercase text-black">
                Face Track
              </span>
            </div>
          )}
        </div>
      )}

      {/* AI B-Roll Overlay */}
      {activeBRoll && (
        <div
          className={`pointer-events-none absolute inset-x-3 overflow-hidden rounded-xl border border-violet-400/40 shadow-lg ${
            activeBRoll.style === "full"
              ? "inset-y-3"
              : "top-10 h-[34%]"
          }`}
        >
          <img
            src={activeBRoll.thumbnailUrl}
            alt={activeBRoll.title}
            className="h-full w-full object-cover"
          />
          <span className="absolute right-2 top-2 rounded bg-violet-600/90 px-1.5 py-0.5 text-[9px] font-bold uppercase text-white">
            AI B-Roll
          </span>
        </div>
      )}

      {/* AI Hook & Sticker Overlays */}
      {activeOverlays.map((ov) => (
        <div
          key={ov.id}
          className="pointer-events-none absolute left-1/2 -translate-x-1/2 rounded-lg bg-black/75 px-3 py-1 text-center text-xs font-extrabold uppercase tracking-wide shadow-lg backdrop-blur"
          style={{ top: `${ov.yPercent}%`, color: ov.accentColor }}
        >
          {ov.text}
        </div>
      ))}

      {/* Real-time Kinetic Animated Captions */}
      {visibleWords.length > 0 && (
        <div
          className="pointer-events-none absolute inset-x-3 z-10 flex flex-wrap items-center justify-center gap-x-1.5 gap-y-0.5 text-center"
          style={{ top: `${clip.captionStyle.positionYPercent}%` }}
        >
          {visibleWords.map((word) => {
            const isActiveWord =
              clip.transcript[activeWordIndex]?.id === word.id;
            const rawText = clip.captionStyle.uppercase
              ? word.text.toUpperCase()
              : word.text;
            const emojiSuffix =
              clip.captionStyle.autoEmojis && word.emoji
                ? ` ${word.emoji}`
                : "";
            return (
              <span
                key={word.id}
                className={`font-black leading-none tracking-tight transition-transform duration-100 ${
                  isActiveWord ? "animate-caption-pop scale-110" : "scale-100"
                }`}
                style={{
                  fontSize: compact
                    ? `${Math.max(14, clip.captionStyle.fontSizePx - 8)}px`
                    : `${clip.captionStyle.fontSizePx}px`,
                  color:
                    isActiveWord || word.isKeyword
                      ? clip.captionStyle.highlightColor
                      : clip.captionStyle.primaryColor,
                  textShadow: `0 2px 0 ${clip.captionStyle.strokeColor}, -1px -1px 0 ${clip.captionStyle.strokeColor}, 1px -1px 0 ${clip.captionStyle.strokeColor}, -1px 1px 0 ${clip.captionStyle.strokeColor}, 1px 1px 0 ${clip.captionStyle.strokeColor}, 0 6px 18px rgba(0,0,0,0.85)`,
                }}
              >
                {rawText}
                {emojiSuffix}
              </span>
            );
          })}
        </div>
      )}

      {/* TikTok / Reels / Shorts Safe-Zone Overlay */}
      {clip.layout.safeZoneOverlay && (
        <div className="pointer-events-none absolute inset-0 z-20 border-2 border-dashed border-cyan-400/50">
          <div className="absolute bottom-14 right-2 flex flex-col gap-2 opacity-60">
            <div className="h-7 w-7 rounded-full border border-white/60 bg-black/50" />
            <div className="h-7 w-7 rounded-full border border-white/60 bg-black/50" />
            <div className="h-7 w-7 rounded-full border border-white/60 bg-black/50" />
          </div>
          <div className="absolute bottom-3 left-3 right-12 h-8 rounded border border-white/40 bg-black/40 px-2 text-[10px] leading-8 text-white/70">
            Platform UI Safe Zone
          </div>
        </div>
      )}

      {/* Zero Watermark & Quality Badge */}
      <div className="pointer-events-none absolute right-2.5 top-2.5 z-20 flex items-center gap-1">
        <span className="rounded-md border border-emerald-400/30 bg-black/70 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-300 backdrop-blur">
          {clip.exportQuality.toUpperCase()} • No Watermark
        </span>
      </div>

      {/* Bottom Playback Controls */}
      <div className="absolute inset-x-0 bottom-0 z-20 flex items-center justify-between bg-gradient-to-t from-black/90 via-black/55 to-transparent px-3 pb-2.5 pt-6">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={togglePlay}
            aria-label={isPlaying ? "Pause clip" : "Play clip"}
            className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-full bg-white text-black shadow transition-transform hover:scale-105"
          >
            {isPlaying ? (
              <Pause className="h-3.5 w-3.5 fill-current" />
            ) : (
              <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
            )}
          </button>
          <span className="font-mono text-[11px] font-medium text-white/90">
            {formatDuration(activeTime)} / {formatDuration(clip.durationSec)}
          </span>
        </div>

        <button
          type="button"
          onClick={() => setMuted((m) => !m)}
          aria-label={muted ? "Unmute" : "Mute"}
          className="flex h-7 w-7 cursor-pointer items-center justify-center rounded-full bg-white/15 text-white transition-colors hover:bg-white/25"
        >
          {muted ? (
            <VolumeX className="h-3.5 w-3.5" />
          ) : (
            <Volume2 className="h-3.5 w-3.5" />
          )}
        </button>
      </div>
    </div>
  );
}
