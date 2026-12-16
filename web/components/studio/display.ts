import type { Artifact, Job, Language, Options } from "./types";

const artifactNames = { dub: "Dubbed only", mock: "Mock · dubbed only", local: "Lip-synced · Wav2Lip", sync: "Lip-synced · Sync Labs" };
const languageDisplay = new Intl.DisplayNames(["en"], { type: "language" });

export function languageName(options: Options | null, language: Language) {
  return options?.languages.find((entry) => entry.id === language)?.name ??
    (language ? languageDisplay.of(language) ?? language : "");
}

export function isActive(job: Job | null | undefined) {
  return job?.status === "queued" || job?.status === "running";
}

export function artifactLabel(artifact: Artifact, options: Options | null) {
  return artifactNames[artifact.kind] + (artifact.stale ? ` · ${languageName(options, artifact.language)} (previous)` : "");
}

export function timecode(ms: number) {
  const seconds = Math.floor(ms / 1000);
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}
