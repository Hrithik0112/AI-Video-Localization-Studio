import { useState } from "react";
import { studioApi } from "./api";
import type { Project } from "./types";

export function useTranscriptDraft(project: Project | null) {
  const [draft, setDraft] = useState<Record<string, string>>({});
  const edits = project?.segments.flatMap((segment) => {
    const text = draft[segment.id];
    return text !== undefined && text !== segment.translated_text
      ? [{ id: segment.id, translated_text: text }]
      : [];
  }) ?? [];

  function change(id: string, text: string) {
    setDraft((current) => ({ ...current, [id]: text }));
  }

  function clear() {
    setDraft({});
  }

  async function save(currentProject: Project) {
    if (!edits.length) return currentProject.revision;
    const { revision } = await studioApi.saveTranscript(currentProject, edits);
    clear();
    return revision;
  }

  return { draft, dirty: edits.length > 0, change, clear, save };
}
