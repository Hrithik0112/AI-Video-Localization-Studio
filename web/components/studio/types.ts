export type Language = string;
export type LipSyncProvider = "mock" | "local" | "sync";

export type Options = {
  languages: { id: Language; name: string; voices: string[] }[];
  sync_enabled: boolean;
  local_lipsync_enabled: boolean;
  upload_limit_mb: number;
};

export type ProjectSummary = {
  id: string;
  name: string;
  language: Language;
  duration_ms: number;
};

export type Job = {
  id: string;
  kind: "prepare" | "dub" | "timing" | LipSyncProvider;
  status: "queued" | "running" | "completed" | "failed";
  stage: string;
  progress: number;
  updated_at: string;
  revision: number;
  error: string | null;
  provider_job_id: string | null;
  provider_terminal: number;
  submission_started: number;
  timing_segment_number: number | null;
  timing_spoken_ms: number | null;
  timing_window_ms: number | null;
  timing_fitted_ms: number | null;
};

export type TimingCheck = Pick<Job, "status" | "error" | "timing_window_ms" | "timing_fitted_ms"> & {
  timing_segment_id: string;
  timing_text: string;
};

export type Artifact = {
  id: string;
  kind: "dub" | LipSyncProvider;
  stale: boolean;
  language: Language;
};

export type Segment = {
  id: string;
  start_ms: number;
  end_ms: number;
  source_text: string;
  translated_text: string;
};

export type Project = ProjectSummary & {
  revision: number;
  voice: string;
  job: Job | null;
  segments: Segment[];
  artifacts: Artifact[];
  timing_checks: TimingCheck[];
};

export type TranscriptEdit = Pick<Segment, "id" | "translated_text">;

export type StudioPreferences = {
  language?: Language;
  voice: string;
  provider?: LipSyncProvider;
};

export type StudioProjects = {
  options: Options | null;
  projects: ProjectSummary[];
  selectedId: string | null;
  project: Project | null;
  busy: boolean;
  error: string;
  setError: (message: string) => void;
  select: (id: string | null) => void;
  run: (action: () => Promise<void>) => Promise<void>;
  refreshProject: () => Promise<void>;
  refreshProjects: () => Promise<void>;
};

export type ProjectListProps = {
  projects: ProjectSummary[];
  options: Options | null;
  selectedId: string | null;
  busy: boolean;
  onSelect: StudioProjects["select"];
  collapsed: boolean;
  onToggle: () => void;
};

export type WorkspaceProps = {
  studio: StudioProjects;
  preferences: StudioPreferences;
  onPreferencesChange: (preferences: StudioPreferences) => void;
};

export type VideoComparisonProps = {
  project: Project | null;
  artifact?: Artifact;
  language: Language;
  options: Options | null;
  uploading: boolean;
  stale: boolean;
  onUpload: (file?: File) => void;
  onArtifactChange: (id: string) => void;
};

export type UploadDropzoneProps = Pick<VideoComparisonProps, "uploading" | "onUpload"> & {
  disabled: boolean;
};

export type TranscriptEditorProps = {
  segments: Segment[];
  languageName: string;
  draft: Record<string, string>;
  dirty: boolean;
  active: boolean;
  busy: boolean;
  timing: { number: number; spokenMs: number; windowMs: number; fittedMs: number | null } | null;
  timingChecks: TimingCheck[];
  onChange: (id: string, text: string) => void;
  onSave: () => void;
  onRegenerate: (id: string) => void;
  onCheckTiming: (id: string, text: string) => void;
};

export type DubSettingsProps = {
  options: Options | null;
  language: Language;
  voice: string;
  disabled: boolean;
  canGenerate: boolean;
  onLanguageChange: (language: Language) => void;
  onVoiceChange: (voice: string) => void;
  onGenerate: () => void;
};

export type LipSyncSettingsProps = {
  provider: LipSyncProvider;
  syncEnabled: boolean;
  localEnabled: boolean;
  disabled: boolean;
  canSubmit: boolean;
  consentScope: string;
  onProviderChange: (provider: LipSyncProvider) => void;
  onSubmit: (consent: boolean) => void;
};

export type ProcessingStatusProps = {
  project: Project | null;
  loading: boolean;
  retryDisabled: boolean;
  onRetry: () => void;
};
