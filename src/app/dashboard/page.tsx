"use client";

import React from "react";
import { HomeDashboard } from "@/components/HomeDashboard";
import { WorkspaceShell } from "@/components/WorkspaceShell";

export default function DashboardPage() {
  return (
    <WorkspaceShell>
      <HomeDashboard />
    </WorkspaceShell>
  );
}
