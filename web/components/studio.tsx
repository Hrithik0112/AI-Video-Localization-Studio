"use client";

import { AudioLines } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ProjectList } from "./studio/project-list";
import { StudioGuide } from "./studio/studio-guide";
import type { StudioPreferences } from "./studio/types";
import { useStudioProjects } from "./studio/use-studio-projects";
import { Workspace } from "./studio/workspace";

export function Studio() {
  const studio = useStudioProjects();
  const [preferences, setPreferences] = useState<StudioPreferences>({ voice: "" });
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="studio">
      <header className="topbar">
        <Link className="identity" href="/">
          <span className="brand-icon"><AudioLines size={21} /></span> Localization Studio
        </Link>
        <div className="topbar-actions">
          <span className="topbar-context"><span className="connection-dot" /> Local workspace</span>
          <StudioGuide />
        </div>
      </header>
      <div className={collapsed ? "workspace workspace-collapsed" : "workspace"}>
        <ProjectList projects={studio.projects} options={studio.options} selectedId={studio.selectedId} busy={studio.busy} onSelect={studio.select}
          collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
        <Workspace key={studio.selectedId ?? "new"} studio={studio} preferences={preferences}
          onPreferencesChange={setPreferences} />
      </div>
    </div>
  );
}
