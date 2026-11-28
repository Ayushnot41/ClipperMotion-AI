"use client";

import React from "react";
import { HomeDashboard } from "@/components/HomeDashboard";
import { SignInGate } from "@/components/SignInGate";
import { WorkspaceShell } from "@/components/WorkspaceShell";
import { useStudio } from "@/lib/store";

export default function RootPage() {
  const { user, isAuthLoaded } = useStudio();

  if (!isAuthLoaded) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b] text-sm text-white/50">
        Loading ClipperMotion AI...
      </div>
    );
  }

  if (!user) {
    return <SignInGate />;
  }

  return (
    <WorkspaceShell>
      <HomeDashboard />
    </WorkspaceShell>
  );
}
