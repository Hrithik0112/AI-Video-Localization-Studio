import type { Artifact, Job } from "./types";

const artifactNames = { dub: "Dubbed only", mock: "Mock · dubbed only", local: "Lip-synced · Wav2Lip", sync: "Lip-synced · Sync Labs" };

export const languageNames = { hi: "Hindi", es: "Spanish" };

export function isActive(job: Job | null | undefined) {
  return job?.status === "queued" || job?.status === "running";
}

export function artifactLabel(artifact: Artifact) {
  return artifactNames[artifact.kind] + (artifact.stale ? ` · ${languageNames[artifact.language]} (previous)` : "");
}

export function timecode(ms: number) {
  const seconds = Math.floor(ms / 1000);
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
