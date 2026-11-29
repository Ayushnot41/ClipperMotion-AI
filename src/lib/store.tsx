"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import {
  fetchRemoteWorkspaceState,
  setStoredToken,
  syncCreateAsset,
  syncCreateCalendarPost,
  syncCreateTemplate,
  syncDeleteAsset,
  syncDeleteCalendarPost,
  syncDeleteProject,
  syncDeleteTemplate,
  syncPatchClip,
} from "@/lib/clip-api";
import {
  INITIAL_ASSETS,
  INITIAL_PROJECTS,
  INITIAL_SCHEDULED_POSTS,
  INITIAL_TEMPLATES,
} from "@/lib/presets";
import type {
  AssetItem,
  BrandTemplate,
  Clip,
  Project,
  ScheduledPost,
  UserProfile,
} from "@/types/clipper";

interface StudioContextValue {
  user: UserProfile | null;
  isAuthLoaded: boolean;
  setUser: (user: UserProfile | null) => void;
  logout: () => void;
  projects: Project[];
  setProjects: React.Dispatch<React.SetStateAction<Project[]>>;
  addProject: (project: Project) => void;
  updateProject: (id: string, patch: Partial<Project>) => void;
  deleteProject: (id: string) => void;
  updateClip: (projectId: string, clipId: string, patch: Partial<Clip>) => void;
  templates: BrandTemplate[];
  addTemplate: (template: BrandTemplate) => void;
  removeTemplate: (id: string) => void;
  scheduledPosts: ScheduledPost[];
  addScheduledPost: (post: ScheduledPost) => void;
  removeScheduledPost: (id: string) => void;
  assets: AssetItem[];
  addAsset: (asset: AssetItem) => void;
  removeAsset: (id: string) => void;
  backendOnline: boolean;
}

const StudioContext = createContext<StudioContextValue | null>(null);

const STORAGE_USER_KEY = "clippermotion_user_v1";
const STORAGE_PROJECTS_KEY = "clippermotion_projects_v1";
const STORAGE_TEMPLATES_KEY = "clippermotion_templates_v1";
const STORAGE_CALENDAR_KEY = "clippermotion_calendar_v1";
const STORAGE_ASSETS_KEY = "clippermotion_assets_v1";

export function StudioProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<UserProfile | null>(null);
  const [isAuthLoaded, setIsAuthLoaded] = useState(false);
  const [projects, setProjects] = useState<Project[]>(INITIAL_PROJECTS);
  const [templates, setTemplates] = useState<BrandTemplate[]>(INITIAL_TEMPLATES);
  const [scheduledPosts, setScheduledPosts] = useState<ScheduledPost[]>(
    INITIAL_SCHEDULED_POSTS
  );
  const [assets, setAssets] = useState<AssetItem[]>(INITIAL_ASSETS);
  const [backendOnline, setBackendOnline] = useState(false);

  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      try {
        const rawUser = localStorage.getItem(STORAGE_USER_KEY);
        if (rawUser) {
          setUserState(JSON.parse(rawUser) as UserProfile);
        }
        const rawProjects = localStorage.getItem(STORAGE_PROJECTS_KEY);
        if (rawProjects) {
          const parsed = JSON.parse(rawProjects) as Project[];
          if (Array.isArray(parsed) && parsed.length > 0) {
            setProjects(parsed);
          }
        }
        const rawTemplates = localStorage.getItem(STORAGE_TEMPLATES_KEY);
        if (rawTemplates) {
          const parsed = JSON.parse(rawTemplates) as BrandTemplate[];
          if (Array.isArray(parsed) && parsed.length > 0) setTemplates(parsed);
        }
        const rawCalendar = localStorage.getItem(STORAGE_CALENDAR_KEY);
        if (rawCalendar) {
          const parsed = JSON.parse(rawCalendar) as ScheduledPost[];
          if (Array.isArray(parsed)) setScheduledPosts(parsed);
        }
        const rawAssets = localStorage.getItem(STORAGE_ASSETS_KEY);
        if (rawAssets) {
          const parsed = JSON.parse(rawAssets) as AssetItem[];
          if (Array.isArray(parsed) && parsed.length > 0) setAssets(parsed);
        }
      } catch {
        // Ignore storage read errors
      } finally {
        setIsAuthLoaded(true);
      }
    });

    const baseUrl =
      process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    fetch(`${baseUrl}/health`, { method: "GET" })
      .then(async (res) => {
        if (cancelled) return;
        setBackendOnline(res.ok);
        if (res.ok) {
          const remote = await fetchRemoteWorkspaceState();
          if (cancelled) return;
          if (remote.projects && remote.projects.length > 0) {
            setProjects(remote.projects);
          }
          if (remote.templates && remote.templates.length > 0) {
            const seenT = new Set(remote.templates.map((t) => t.id));
            setTemplates([
              ...remote.templates,
              ...INITIAL_TEMPLATES.filter((t) => !seenT.has(t.id)),
            ]);
          }
          if (remote.scheduledPosts) {
            setScheduledPosts(remote.scheduledPosts);
          }
          if (remote.assets && remote.assets.length > 0) {
            const seenA = new Set(remote.assets.map((a) => a.id));
            setAssets([
              ...remote.assets,
              ...INITIAL_ASSETS.filter((a) => !seenA.has(a.id)),
            ]);
          }
        }
      })
      .catch(() => {
        if (!cancelled) setBackendOnline(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isAuthLoaded) return;
    try {
      localStorage.setItem(STORAGE_PROJECTS_KEY, JSON.stringify(projects));
      localStorage.setItem(STORAGE_TEMPLATES_KEY, JSON.stringify(templates));
      localStorage.setItem(STORAGE_CALENDAR_KEY, JSON.stringify(scheduledPosts));
      localStorage.setItem(STORAGE_ASSETS_KEY, JSON.stringify(assets));
    } catch {
      // Ignore storage quota errors
    }
  }, [projects, templates, scheduledPosts, assets, isAuthLoaded]);

  const setUser = (nextUser: UserProfile | null) => {
    setUserState(nextUser);
    try {
      if (nextUser) {
        localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(nextUser));
      } else {
        localStorage.removeItem(STORAGE_USER_KEY);
        setStoredToken(null);
      }
    } catch {
      // Ignore storage errors
    }
  };

  const logout = () => setUser(null);

  const addProject = (project: Project) => {
    setProjects((prev) => [project, ...prev]);
  };

  const updateProject = (id: string, patch: Partial<Project>) => {
    setProjects((prev) =>
      prev.map((p) => (p.id === id ? { ...p, ...patch } : p))
    );
  };

  const deleteProject = (id: string) => {
    setProjects((prev) => prev.filter((p) => p.id !== id));
    if (backendOnline) void syncDeleteProject(id);
  };

  const updateClip = (
    projectId: string,
    clipId: string,
    patch: Partial<Clip>
  ) => {
    setProjects((prev) =>
      prev.map((p) => {
        if (p.id !== projectId) return p;
        return {
          ...p,
          clips: p.clips.map((c) =>
            c.id === clipId ? { ...c, ...patch } : c
          ),
        };
      })
    );
    if (backendOnline) void syncPatchClip(clipId, patch);
  };

  const addTemplate = (template: BrandTemplate) => {
    setTemplates((prev) => [template, ...prev]);
    if (backendOnline) void syncCreateTemplate(template);
  };

  const removeTemplate = (id: string) => {
    setTemplates((prev) => prev.filter((t) => t.id !== id));
    if (backendOnline) void syncDeleteTemplate(id);
  };

  const addScheduledPost = (post: ScheduledPost) => {
    setScheduledPosts((prev) => [post, ...prev]);
    if (backendOnline) void syncCreateCalendarPost(post);
  };

  const removeScheduledPost = (id: string) => {
    setScheduledPosts((prev) => prev.filter((p) => p.id !== id));
    if (backendOnline) void syncDeleteCalendarPost(id);
  };

  const addAsset = (asset: AssetItem) => {
    setAssets((prev) => [asset, ...prev]);
    if (backendOnline) void syncCreateAsset(asset);
  };

  const removeAsset = (id: string) => {
    setAssets((prev) => prev.filter((a) => a.id !== id));
    if (backendOnline) void syncDeleteAsset(id);
  };

  return (
    <StudioContext.Provider
      value={{
        user,
        isAuthLoaded,
        setUser,
        logout,
        projects,
        setProjects,
        addProject,
        updateProject,
        deleteProject,
        updateClip,
        templates,
        addTemplate,
        removeTemplate,
        scheduledPosts,
        addScheduledPost,
        removeScheduledPost,
        assets,
        addAsset,
        removeAsset,
        backendOnline,
      }}
    >
      {children}
    </StudioContext.Provider>
  );
}

export function useStudio() {
  const ctx = useContext(StudioContext);
  if (!ctx) {
    throw new Error("useStudio must be used inside StudioProvider");
  }
  return ctx;
}
