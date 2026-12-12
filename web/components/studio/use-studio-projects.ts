import { useCallback, useEffect, useState } from "react";
import { studioApi } from "./api";
import { isActive } from "./display";
import type { Options, Project, ProjectSummary, StudioProjects } from "./types";

export function useStudioProjects(): StudioProjects {
  const [options, setOptions] = useState<Options | null>(null);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<Project | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const project = snapshot?.id === selectedId ? snapshot : null;
  const active = isActive(project?.job);

  const refreshProjects = useCallback(async () => setProjects(await studioApi.projects()), []);

  useEffect(() => {
    setSelectedId(new URLSearchParams(window.location.search).get("project"));
    Promise.all([studioApi.options().then(setOptions), refreshProjects()])
      .catch((reason: Error) => setError(reason.message));
  }, [refreshProjects]);

  useEffect(() => {
    if (!selectedId) return;
    const request = new AbortController();
    studioApi.project(selectedId, request.signal)
      .then((loaded) => { if (!request.signal.aborted) setSnapshot(loaded); })
      .catch((reason: Error) => { if (!request.signal.aborted) setError(reason.message); });
    return () => request.abort();
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId || !active) return;
    const request = new AbortController();
    let timer: ReturnType<typeof setTimeout>;

    async function poll(id: string) {
      try {
        const loaded = await studioApi.project(id, request.signal);
        if (request.signal.aborted) return;
        setSnapshot(loaded);
        if (isActive(loaded.job)) timer = setTimeout(() => void poll(id), 900);
      } catch (reason) {
        if (request.signal.aborted) return;
        setError((reason as Error).message);
        timer = setTimeout(() => void poll(id), 2200);
      }
    }

    timer = setTimeout(() => void poll(selectedId), 800);
    return () => { request.abort(); clearTimeout(timer); };
  }, [active, selectedId]);

  function select(id: string | null) {
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("project", id);
    else url.searchParams.delete("project");
    window.history.replaceState(null, "", url);
    setSnapshot(null);
    setSelectedId(id);
    setError("");
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function refreshProject() {
    if (!selectedId) return;
    setSnapshot(await studioApi.project(selectedId));
    await refreshProjects();
  }

  return { options, projects, selectedId, project, busy, error, setError, select, run, refreshProject, refreshProjects };
}
