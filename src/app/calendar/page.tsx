"use client";

import React, { useMemo, useState } from "react";
import { Calendar, Plus, Trash2 } from "lucide-react";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { useStudio } from "@/lib/store";
import type { ScheduledPost } from "@/types/clipper";

export default function SocialCalendarPage() {
  const { projects, scheduledPosts, addScheduledPost, removeScheduledPost } =
    useStudio();

  const allClips = useMemo(
    () => projects.flatMap((p) => p.clips),
    [projects]
  );

  const [clipId, setClipId] = useState(allClips[0]?.id ?? "clip-101");
  const [platform, setPlatform] =
    useState<ScheduledPost["platform"]>("youtube_shorts");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [time, setTime] = useState("18:00");
  const [caption, setCaption] = useState("");

  const handleSchedule = (e: React.FormEvent) => {
    e.preventDefault();
    const clip = allClips.find((c) => c.id === clipId) ?? allClips[0];
    if (!clip) return;
    addScheduledPost({
      id: `post-${Date.now()}`,
      clipId: clip.id,
      clipTitle: clip.title,
      platform,
      scheduledDate: date,
      scheduledTime: time,
      status: "scheduled",
      caption: caption.trim() || `${clip.hookText} — ${clip.description}`,
      hashtags: clip.hashtags,
    });
    setCaption("");
  };

  const platformBadge = (p: ScheduledPost["platform"]) => {
    if (p === "youtube_shorts") return "bg-red-500/20 text-red-300";
    if (p === "instagram_reels") return "bg-pink-500/20 text-pink-300";
    return "bg-cyan-500/20 text-cyan-300";
  };

  const platformName = (p: ScheduledPost["platform"]) => {
    if (p === "youtube_shorts") return "YouTube Shorts";
    if (p === "instagram_reels") return "Instagram Reels";
    return "TikTok";
  };

  return (
    <WorkspaceShell>
      <div className="mx-auto max-w-6xl space-y-8 px-6 py-8">
        <div>
          <h1 className="flex items-center gap-2.5 text-2xl font-bold text-white">
            <Calendar className="h-6 w-6 text-violet-400" />
            <span>Social Calendar</span>
          </h1>
          <p className="mt-1 text-sm text-white/55">
            Queue and auto-publish your zero-watermark 1080p/2K shorts to
            YouTube Shorts, Instagram Reels, and TikTok.
          </p>
        </div>

        <form
          onSubmit={handleSchedule}
          className="grid gap-4 rounded-2xl border border-white/10 bg-[#121216] p-5 md:grid-cols-2 lg:grid-cols-6 lg:items-end"
        >
          <div className="md:col-span-2 lg:col-span-2">
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Select Clip
            </label>
            <select
              value={clipId}
              onChange={(e) => setClipId(e.target.value)}
              className="h-10 w-full rounded-xl border border-white/10 bg-zinc-900 px-3 text-xs text-white"
            >
              {allClips.map((c) => (
                <option key={c.id} value={c.id}>
                  [{c.virality.overall}/99] {c.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Platform
            </label>
            <select
              value={platform}
              onChange={(e) =>
                setPlatform(e.target.value as ScheduledPost["platform"])
              }
              className="h-10 w-full rounded-xl border border-white/10 bg-zinc-900 px-3 text-xs text-white"
            >
              <option value="youtube_shorts">YouTube Shorts</option>
              <option value="instagram_reels">Instagram Reels</option>
              <option value="tiktok">TikTok</option>
            </select>
          </div>

          <div className="lg:col-span-2">
            <label className="mb-1.5 block text-xs font-medium text-white/65">
              Schedule Date &amp; Time
            </label>
            <div className="flex gap-2">
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="h-10 min-w-0 flex-1 rounded-xl border border-white/10 bg-zinc-900 px-2.5 text-xs text-white"
              />
              <input
                type="time"
                value={time}
                onChange={(e) => setTime(e.target.value)}
                className="h-10 w-28 shrink-0 rounded-xl border border-white/10 bg-zinc-900 px-2.5 text-xs text-white"
              />
            </div>
          </div>

          <button
            type="submit"
            className="inline-flex h-10 w-full cursor-pointer items-center justify-center gap-1.5 rounded-xl bg-white px-4 text-xs font-semibold text-black hover:bg-zinc-200"
          >
            <Plus className="h-4 w-4 shrink-0" />
            <span>Schedule Post</span>
          </button>

          <div className="md:col-span-2 lg:col-span-6">
            <input
              type="text"
              value={caption}
              onChange={(e) => setCaption(e.target.value)}
              placeholder="Optional post caption & hook..."
              className="h-9 w-full rounded-xl border border-white/10 bg-black/40 px-3 text-xs text-white placeholder:text-white/35 focus:outline-none"
            />
          </div>
        </form>

        <div className="space-y-3">
          {scheduledPosts.map((post) => (
            <div
              key={post.id}
              className="flex flex-col justify-between gap-4 rounded-2xl border border-white/10 bg-[#121216] p-4 sm:flex-row sm:items-center"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${platformBadge(
                      post.platform
                    )}`}
                  >
                    {platformName(post.platform)}
                  </span>
                  <span className="font-mono text-xs text-white/60">
                    {post.scheduledDate} • {post.scheduledTime}
                  </span>
                </div>
                <h2 className="text-sm font-bold text-white">
                  {post.clipTitle}
                </h2>
                <p className="text-xs text-white/55">{post.caption}</p>
              </div>

              <button
                type="button"
                onClick={() => removeScheduledPost(post.id)}
                className="inline-flex h-8 cursor-pointer items-center gap-1.5 self-start rounded-lg border border-white/10 px-3 text-xs text-white/60 hover:border-rose-400/40 hover:text-rose-300 sm:self-center"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Remove</span>
              </button>
            </div>
          ))}
        </div>
      </div>
    </WorkspaceShell>
  );
}
