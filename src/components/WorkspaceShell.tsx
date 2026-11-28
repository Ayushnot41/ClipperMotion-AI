"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bell,
  Calendar,
  Captions,
  ChevronLeft,
  ChevronRight,
  FolderKanban,
  Home,
  Layers,
  LogOut,
  Plus,
  Scissors,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { useStudio } from "@/lib/store";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  matchPrefix?: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Home", href: "/dashboard", icon: Home },
  { label: "Projects", href: "/projects", icon: FolderKanban, matchPrefix: "/projects" },
  { label: "Clip Editor", href: "/editor/clip-101", icon: Scissors, matchPrefix: "/editor" },
  { label: "Captions Studio", href: "/captions", icon: Captions, matchPrefix: "/captions" },
  { label: "Brand Templates", href: "/templates", icon: Sparkles, matchPrefix: "/templates" },
  { label: "Social Calendar", href: "/calendar", icon: Calendar, matchPrefix: "/calendar" },
  { label: "Asset Library", href: "/assets", icon: Layers, matchPrefix: "/assets" },
  { label: "Analytics", href: "/analytics", icon: BarChart3, matchPrefix: "/analytics" },
];

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, logout, backendOnline, projects } = useStudio();
  const [collapsed, setCollapsed] = useState(false);

  const isActive = (item: NavItem) => {
    if (
      item.href === "/dashboard" &&
      (pathname === "/" || pathname === "/dashboard")
    ) {
      return true;
    }
    if (item.matchPrefix) {
      return pathname.startsWith(item.matchPrefix);
    }
    return pathname === item.href;
  };

  return (
    <div className="flex min-h-screen bg-[#09090b] text-[#fafafa]">
      <aside
        className={`sticky top-0 z-30 flex h-screen shrink-0 flex-col border-r border-white/10 bg-[#0d0d10] transition-all duration-200 ${
          collapsed ? "w-[72px]" : "w-[244px]"
        }`}
      >
        <div className="flex h-16 items-center justify-between gap-2 px-4">
          <Link href="/dashboard" className="flex min-w-0 items-center">
            <BrandMark compact={collapsed} />
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((v) => !v)}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg text-white/50 transition-colors hover:bg-white/10 hover:text-white"
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        <div className="px-3 pb-3">
          <Link
            href="/dashboard"
            className={`flex h-10 w-full items-center justify-center gap-2 rounded-[10px] bg-white text-sm font-semibold text-zinc-950 shadow-sm transition-colors hover:bg-zinc-200 ${
              collapsed ? "px-0" : "px-3"
            }`}
          >
            <Plus className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Create clips</span>}
          </Link>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`group flex h-10 items-center gap-3 rounded-[10px] px-3 text-[13.5px] font-medium transition-colors ${
                  active
                    ? "bg-white/12 text-white"
                    : "text-white/60 hover:bg-white/[0.06] hover:text-white"
                } ${collapsed ? "justify-center px-0" : ""}`}
                title={collapsed ? item.label : undefined}
              >
                <Icon
                  className={`h-[18px] w-[18px] shrink-0 ${
                    active
                      ? "text-white"
                      : "text-white/55 group-hover:text-white"
                  }`}
                />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

        <div className="space-y-2.5 border-t border-white/10 p-3">
          {!collapsed && (
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.07] p-3">
              <div className="flex items-center justify-between text-xs font-semibold text-emerald-300">
                <span className="flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Free Forever
                </span>
                <span>∞ mins</span>
              </div>
              <p className="mt-1 text-[11px] leading-4 text-white/60">
                0 Watermark • Up to 2K QHD • {projects.length} projects
              </p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                <div className="h-full w-full rounded-full bg-gradient-to-r from-emerald-400 to-cyan-400" />
              </div>
            </div>
          )}

          {user ? (
            <div
              className={`flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.04] p-2 ${
                collapsed ? "justify-center" : "justify-between"
              }`}
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-violet-500/40 bg-violet-600/30 text-xs font-bold text-violet-200">
                  {user.name.slice(0, 2).toUpperCase()}
                </div>
                {!collapsed && (
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-white">
                      {user.name}
                    </div>
                    <div className="truncate text-[11px] text-white/50">
                      {user.email}
                    </div>
                  </div>
                )}
              </div>
              {!collapsed && (
                <button
                  type="button"
                  onClick={logout}
                  title="Sign out"
                  className="cursor-pointer rounded-lg p-1.5 text-white/45 transition-colors hover:bg-white/10 hover:text-white"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ) : (
            <Link
              href="/login"
              className="flex h-9 w-full items-center justify-center gap-2 rounded-[10px] border border-white/15 bg-white/5 text-xs font-medium text-white hover:bg-white/10"
            >
              <User className="h-3.5 w-3.5" />
              {!collapsed && <span>Sign in with Google</span>}
            </Link>
          )}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-white/10 bg-[#09090b]/85 px-6 backdrop-blur-md">
          <div className="flex items-center gap-2.5 text-xs">
            <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 font-medium text-white/80">
              My Workspace
            </span>
            <span className="hidden items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1 font-medium text-emerald-300 sm:inline-flex">
              No Watermark • 1080p / 2K Free
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                backendOnline
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-white/10 bg-white/5 text-white/60"
              }`}
              title="Checks backend at NEXT_PUBLIC_API_URL/health"
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  backendOnline ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              {backendOnline ? "Engine Connected" : "Studio Preview Mode"}
            </span>
            <button
              type="button"
              aria-label="Notifications"
              className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-white/70 transition-colors hover:bg-white/10 hover:text-white"
            >
              <Bell className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1">{children}</main>
      </div>
    </div>
  );
}
