"use client";
import React from 'react';
import { useParams } from 'next/navigation';
import { ProjectDetailsView } from '@/components/ProjectDetailsView';
import { WorkspaceShell } from '@/components/WorkspaceShell';
export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  return <WorkspaceShell><ProjectDetailsView projectId={params.id} /></WorkspaceShell>;
}
