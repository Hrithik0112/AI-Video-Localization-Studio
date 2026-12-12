import { Film, Plus } from "lucide-react";
import { Button } from "../button";
import { languageNames, timecode } from "./display";
import type { ProjectListProps } from "./types";

export function ProjectList({ projects, selectedId, busy, onSelect }: ProjectListProps) {
  return (
    <aside className="rail" aria-label="Projects">
      <div className="rail-title">
        <h2>Projects</h2>
        <Button variant="subtle" className="icon-button" title="New project" aria-label="New project"
          disabled={busy} onClick={() => onSelect(null)}>
          <Plus size={18} />
        </Button>
      </div>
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
                  <small>{languageNames[project.language]} · {timecode(project.duration_ms)}</small>
                </span>
              </button>
            </li>
          ))}
        </ul>
      ) : <p className="rail-empty">Uploaded videos will appear here.</p>}
    </aside>
  );
}
