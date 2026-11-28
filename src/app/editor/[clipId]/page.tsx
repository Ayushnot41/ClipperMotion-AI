"use client";

import React from "react";
import { useParams } from "next/navigation";
import { ProClipStudio } from "@/components/ProClipStudio";
import { WorkspaceShell } from "@/components/WorkspaceShell";

export default function EditorPage() {
  const params = useParams<{ clipId: string }>();
  return (
    <WorkspaceShell>
      <ProClipStudio clipId={params.clipId} />
    </WorkspaceShell>
  );
}
