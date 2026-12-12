import { Pencil, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "../button";
import { studioApi } from "./api";
import { isActive } from "./display";
import type { Project, StudioProjects } from "./types";

export function ProjectActions({ project, studio }: { project: Project; studio: StudioProjects }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [action, setAction] = useState<"rename" | "delete">("rename");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const title = action === "rename" ? "Rename project" : "Delete project";
  const active = isActive(project.job);

  function open(nextAction: typeof action) {
    setAction(nextAction);
    setName(project.name);
    setError("");
    // Wait until the dialog has rendered the controls for the selected action.
    requestAnimationFrame(() => dialog.current?.showModal());
  }

  async function submit() {
    setError("");
    await studio.run(async () => {
      try {
        if (action === "rename") await studioApi.rename(project.id, name);
        else await studioApi.remove(project.id);
      } catch (reason) {
        setError((reason as Error).message);
        return;
      }
      dialog.current?.close();
      if (action === "rename") await studio.refreshProject();
      else {
        studio.select(null);
        await studio.refreshProjects();
      }
    });
  }

  return (
    <div className="project-actions">
      <Button variant="subtle" className="icon-button" aria-label="Rename project" title="Rename project"
        aria-haspopup="dialog" disabled={studio.busy} onClick={() => open("rename")}><Pencil size={16} /></Button>
      <Button variant="subtle" className="icon-button delete-project" aria-label="Delete project"
        title={active ? "Wait for processing to finish before deleting" : "Delete project"}
        aria-haspopup="dialog" disabled={studio.busy || active} onClick={() => open("delete")}><Trash2 size={16} /></Button>
      <dialog ref={dialog} className="studio-dialog project-dialog" aria-labelledby="project-dialog-title"
        onCancel={(event) => { if (studio.busy) event.preventDefault(); }}>
        <form onSubmit={(event) => { event.preventDefault(); void submit(); }}>
          <div className="dialog-heading"><h2 id="project-dialog-title">{title}</h2></div>
          {action === "rename" ? (
            <label>Project name
              <input value={name} onChange={(event) => setName(event.target.value)} required maxLength={255}
                disabled={studio.busy} autoFocus />
            </label>
          ) : <p>Delete <strong>{project.name}</strong> and its source video, transcript, and exports? This is permanent.</p>}
          {error && <p className="dialog-error" role="alert">{error}</p>}
          <div className="dialog-actions">
            <Button type="button" disabled={studio.busy} onClick={() => dialog.current?.close()}>Cancel</Button>
            <Button type="submit" variant="primary" className={action === "delete" ? "danger-button" : undefined}
              disabled={studio.busy || (action === "rename" && !name.trim())}>{action === "rename" ? "Save name" : "Delete project"}</Button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
