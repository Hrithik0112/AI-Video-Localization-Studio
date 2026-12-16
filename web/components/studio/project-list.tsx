import { Clock3, Film, Languages, PanelLeftClose, PanelLeftOpen, Plus } from "lucide-react";
import { Button } from "../button";
import { languageName, timecode } from "./display";
import type { ProjectListProps } from "./types";

export function ProjectList({ projects, options, selectedId, busy, onSelect, collapsed, onToggle }: ProjectListProps) {
  const toggleTitle = collapsed ? "Expand project sidebar" : "Collapse project sidebar";
  return (
    <aside className={collapsed ? "rail rail-collapsed" : "rail"} aria-label="Projects">
      <div className="rail-title">
        {!collapsed && <h2>Projects</h2>}
        <div className="rail-actions">
          <Button variant="subtle" className="icon-button" title={toggleTitle} aria-label={toggleTitle}
            aria-expanded={!collapsed} aria-controls="project-navigation" onClick={onToggle}>
            {collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
          </Button>
          <Button variant="subtle" className="icon-button" title="New project" aria-label="New project"
            disabled={busy} onClick={() => onSelect(null)}>
            <Plus size={18} />
          </Button>
        </div>
      </div>
      <div id="project-navigation" hidden={collapsed}>
        {projects.length ? (
        <ul className="project-list">
          {projects.map((project) => (
            <li key={project.id}>
              <button className={project.id === selectedId ? "project-item selected" : "project-item"}
                disabled={busy} aria-current={project.id === selectedId ? "page" : undefined}
                onClick={() => { if (project.id !== selectedId) onSelect(project.id); }}>
                <span className="project-icon"><Film size={16} /></span>
                <span className="project-item-text">
                  <strong title={project.name}>{project.name}</strong>
                  <small className="project-meta">
                    <span title="Target language"><Languages size={12} aria-hidden />{languageName(options, project.language)}</span>
                    <span title="Duration"><Clock3 size={12} aria-hidden />{timecode(project.duration_ms)}</span>
                  </small>
                </span>
              </button>
            </li>
          ))}
        </ul>
        ) : <p className="rail-empty">Uploaded videos will appear here.</p>}
      </div>
    </aside>
  );
}
