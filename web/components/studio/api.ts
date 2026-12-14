import type {
  Artifact, Language, LipSyncProvider, Options, Project, ProjectSummary, TranscriptEdit,
} from "./types";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...options });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    const detail = Array.isArray(result.detail)
      ? result.detail.map((item: { msg: string }) => item.msg).join(" ")
      : result.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (HTTP ${response.status}).`);
  }
  return response.json() as Promise<T>;
}

function write<T>(path: string, body: object, method = "POST") {
  return request<T>(path, {
    method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}

export const studioApi = {
  options: () => request<Options>("/options"),
  projects: () => request<ProjectSummary[]>("/projects"),
  project: (id: string, signal?: AbortSignal) => request<Project>(`/projects/${encodeURIComponent(id)}`, { signal }),
  upload(file: File, language: Language, voice: string) {
    const data = new FormData();
    data.set("file", file);
    data.set("language", language);
    if (voice) data.set("voice", voice);
    return request<{ id: string }>("/projects", { method: "POST", body: data });
  },
  rename: (projectId: string, name: string) =>
    write<{ name: string }>(`/projects/${projectId}`, { name }, "PATCH"),
  remove: (projectId: string) =>
    request<{ id: string }>(`/projects/${projectId}`, { method: "DELETE" }),
  translate: (project: Project, language: Language) =>
    write(`/projects/${project.id}/translate`, { language, revision: project.revision }),
  changeVoice: (project: Project, voice: string) =>
    write(`/projects/${project.id}/voice`, { voice, revision: project.revision }, "PATCH"),
  saveTranscript: (project: Project, segments: TranscriptEdit[]) =>
    write<{ revision: number }>(`/projects/${project.id}/segments`, { segments, revision: project.revision }, "PATCH"),
  generate: (projectId: string, revision: number, segmentId?: string) =>
    write(`/projects/${projectId}/generate`, { revision, segment_id: segmentId }),
  checkTiming: (project: Project, segmentId: string, text: string) =>
    write(`/projects/${project.id}/segments/${segmentId}/check-timing`, {
      revision: project.revision, translated_text: text,
    }),
  sync: (project: Project, provider: LipSyncProvider, consent: boolean) =>
    write(`/projects/${project.id}/lipsync`, { revision: project.revision, provider, consent }),
  retry: (jobId: string) => write(`/jobs/${jobId}/retry`, {}),
};

export function exportURL(projectId: string, artifact: Artifact, format: "mp4" | "srt", download = true) {
  return `/api/projects/${projectId}/export?format=${format}&job_id=${artifact.id}&download=${download}`;
}
