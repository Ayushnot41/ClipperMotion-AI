"use client";

import React from "react";

interface BrandMarkProps {
  compact?: boolean;
  showFreeBadge?: boolean;
}

export function BrandMark({
  compact = false,
  showFreeBadge = false,
}: BrandMarkProps) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      {/* Geometric nested C + M ribbon monogram matching OpusClip's monochrome concentric style */}
      <svg
        width="26"
        height="26"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-hidden="true"
      >
        {/* Outer C (Clipper) thick geometric ribbon */}
        <path
          d="M25.8 6.8C23.3 4.0 19.8 2.4 16 2.4C8.5 2.4 2.4 8.5 2.4 16C2.4 23.5 8.5 29.6 16 29.6C19.8 29.6 23.3 28.0 25.8 25.2"
          stroke="white"
          strokeWidth="4.6"
          strokeLinecap="butt"
        />
        {/* Inner M (Motion) interlocked geometric ribbon */}
        <path
          d="M10.8 21.8V11.2L16.8 18.0L22.8 11.2V21.8"
          stroke="white"
          strokeWidth="3.6"
          strokeLinecap="square"
          strokeLinejoin="round"
        />
      </svg>
      {!compact && (
        <div className="flex items-center gap-1.5 whitespace-nowrap">
          <span className="text-[16.5px] font-bold tracking-[-0.03em] text-white">
            ClipperMotion AI
          </span>
          {showFreeBadge && (
            <span className="shrink-0 whitespace-nowrap rounded-md border border-emerald-500/30 bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
              Free • 2K
            </span>
          )}
        </div>
      )}
    </div>
  );
}
