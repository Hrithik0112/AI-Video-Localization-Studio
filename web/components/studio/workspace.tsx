import { ArrowDownToLine, Captions, CircleAlert, Clock3, Languages } from "lucide-react";
import { useState } from "react";
import { Button } from "../button";
import { exportURL, studioApi } from "./api";
import { isActive, languageName, timecode } from "./display";
import { DubSettings } from "./dub-settings";
import { LipSyncSettings } from "./lip-sync-settings";
import { ProcessingStatus } from "./processing-status";
import { ProjectActions } from "./project-actions";
import { TranscriptEditor } from "./transcript-editor";
import type { Language, WorkspaceProps } from "./types";
import { useTranscriptDraft } from "./use-transcript-draft";
import { VideoComparison } from "./video-comparison";

export function Workspace({ studio, preferences, onPreferencesChange }: WorkspaceProps) {
  const { project, options, busy, error, setError, selectedId, select, run, refreshProject, refreshProjects } = studio;
  const [outputId, setOutputId] = useState("");
  const transcript = useTranscriptDraft(project);
  const active = isActive(project?.job);
  const language = project?.language ?? preferences.language ?? options?.languages[0]?.id ?? "";
  const targetName = languageName(options, language);
  const target = options?.languages.find((option) => option.id === language);
  const defaultVoice = target?.voices[0];
  const voice = project?.voice || preferences.voice || defaultVoice || "";
  const provider = preferences.provider ?? (options?.local_lipsync_enabled ? "local" : "mock");
  const artifact = project?.artifacts.find((item) => item.id === outputId) ?? project?.artifacts[0];
  const stale = !!artifact?.stale || transcript.dirty;
  const hasCurrentDub = !!project?.artifacts.some((item) => item.kind === "dub" && !item.stale);
  const job = project?.job;
  const timing = job?.status === "failed" && job.revision === project?.revision &&
    job.timing_segment_number !== null && job.timing_spoken_ms !== null && job.timing_window_ms !== null
    ? { number: job.timing_segment_number, spokenMs: job.timing_spoken_ms, windowMs: job.timing_window_ms,
        fittedMs: job.timing_fitted_ms }
    : null;

  function upload(file?: File) {
    if (!file || busy || !language) return;
    if (!file.name.toLowerCase().endsWith(".mp4")) {
      setError("Choose an MP4 video.");
      return;
    }
    const limit = options?.upload_limit_mb ?? 100;
    if (file.size > limit * 1024 * 1024) {
      setError(`Choose a video smaller than ${limit} MB.`);
      return;
    }
    void run(async () => {
      const created = await studioApi.upload(file, language, voice);
      select(created.id);
      await refreshProjects();
    });
  }

  function changeLanguage(next: Language) {
    if (!project) {
      onPreferencesChange({ ...preferences, language: next, voice: "" });
      return;
    }
    if (next === project.language) return;
    if (project.segments.length && !window.confirm("Replace this project's transcript with a new translation?")) return;
    void run(async () => {
      await studioApi.translate(project, next);
      transcript.clear();
      setOutputId("");
      await refreshProject();
    });
  }

  function changeVoice(next: string) {
    if (!project) {
      onPreferencesChange({ ...preferences, voice: next });
      return;
    }
    void run(async () => {
      await studioApi.changeVoice(project, next);
      setOutputId("");
      await refreshProject();
    });
  }

  function saveTranscript() {
    if (!project) return;
    void run(async () => {
      await transcript.save(project);
      await refreshProject();
    });
  }

  function generate(segmentId?: string) {
    if (!project) return;
    void run(async () => {
      const revision = await transcript.save(project, segmentId);
      if (revision !== project.revision) await refreshProject();
      await studioApi.generate(project.id, revision, segmentId);
      setOutputId("");
      await refreshProject();
    });
  }

  function checkTiming(segmentId: string, text: string) {
    if (!project) return;
    void run(async () => {
      await studioApi.checkTiming(project, segmentId, text);
      await refreshProject();
    });
  }

  function sync(consent: boolean) {
    if (!project) return;
    void run(async () => {
      await studioApi.sync(project, provider, consent);
      setOutputId("");
      await refreshProject();
    });
  }

  function retry() {
    const job = project?.job;
    if (!job) return;
    void run(async () => {
      await studioApi.retry(job.id);
      await refreshProject();
    });
  }

  return (
    <>
      <main className="main-panel">
        <div className="page-heading">
          <div className="heading-text">
            <div className="project-heading">
              <h1>{project ? project.name : "Localize a video"}</h1>
              {project && <ProjectActions project={project} studio={studio} />}
            </div>
            {project ? (
              <p className="project-meta">
                <span><Languages size={15} aria-hidden /> English → {targetName}</span>
                <span><Clock3 size={15} aria-hidden /> {timecode(project.duration_ms)}</span>
              </p>
            ) : <p>Translate, review, and dub a short English clip.</p>}
          </div>
          {project && artifact && !stale && (
            <div className="exports">
              <Button asChild><a href={exportURL(project.id, artifact, "srt")}><Captions size={17} /> SRT</a></Button>
              <Button asChild variant="primary"><a href={exportURL(project.id, artifact, "mp4")}><ArrowDownToLine size={16} /> MP4</a></Button>
            </div>
          )}
        </div>

        {error && <div className="notice error-notice" role="alert"><CircleAlert size={18} /><span>{error}</span></div>}
        <VideoComparison project={project} artifact={artifact} language={language} options={options} uploading={busy} stale={stale}
          onUpload={upload} onArtifactChange={setOutputId} />
        <TranscriptEditor segments={project?.segments ?? []} languageName={targetName} draft={transcript.draft}
          dirty={transcript.dirty} active={active} busy={busy || !target} timing={timing} timingChecks={project?.timing_checks ?? []}
          onChange={transcript.change} onSave={saveTranscript} onRegenerate={generate} onCheckTiming={checkTiming} />
      </main>

      <aside className="settings" aria-label="Localization settings">
        <DubSettings options={options} language={language} voice={voice} disabled={busy || active}
          canGenerate={!!target && !!project?.segments.length} onLanguageChange={changeLanguage} onVoiceChange={changeVoice}
          onGenerate={() => generate()} />
        <LipSyncSettings provider={provider} syncEnabled={!!options?.sync_enabled} localEnabled={!!options?.local_lipsync_enabled}
          disabled={busy || active} canSubmit={hasCurrentDub && !transcript.dirty}
          consentScope={`${project?.revision ?? 0}:${project?.job?.id ?? ""}`}
          onProviderChange={(provider) => onPreferencesChange({ ...preferences, provider })} onSubmit={sync} />
        <ProcessingStatus project={project} loading={!!selectedId && !project}
          retryDisabled={busy || transcript.dirty} onRetry={retry} />
      </aside>
    </>
  );
}
