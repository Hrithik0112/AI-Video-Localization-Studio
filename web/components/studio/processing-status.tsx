import { Check, CircleAlert, Clock3, RotateCw } from "lucide-react";
import { Button } from "../button";
import { isActive } from "./display";
import type { ProcessingStatusProps } from "./types";

const stages: Record<string, string> = {
  queued: "Queued",
  extracting: "Preparing source media",
  transcribing: "Transcribing English",
  translating: "Translating transcript",
  awaiting_review: "Ready for review",
  synthesizing: "Generating speech",
  aligning: "Aligning speech",
  dubbing: "Rendering dubbed video",
  lipsyncing: "Processing lip-sync",
  downloading: "Downloading synced video",
  completed: "Export ready",
};

export function ProcessingStatus({ project, loading, retryDisabled, onRetry }: ProcessingStatusProps) {
  const job = project?.job;
  const currentJob = job?.revision === project?.revision ? job : null;
  const active = isActive(job);
  const status = currentJob?.status === "failed" ? "Action needed"
    : currentJob ? stages[currentJob.stage]
    : project ? "Ready to generate"
    : loading ? "Loading project" : "Ready to upload";
  const canRetry = currentJob?.status === "failed" && currentJob.timing_segment_number === null && !(
    currentJob.kind === "sync" &&
    (currentJob.provider_terminal || (currentJob.submission_started && !currentJob.provider_job_id))
  );

  return (
    <section className="settings-card processing" aria-live="polite">
      <h2>Processing</h2>
      <div className="status-line">
        {currentJob?.status === "failed" ? <CircleAlert size={16} className="failed-icon" />
          : currentJob?.status === "completed" ? <Check size={16} className="done-icon" /> : <Clock3 size={16} />}
        <span>{status}</span>
        {job && active && <span className="status-number">{job.progress}%</span>}
      </div>
      {job && active && <progress value={job.progress} max={100} aria-label="Processing progress" />}
      {currentJob?.error && <p className="job-error">{currentJob.error}</p>}
      {canRetry && (
        <Button className="wide-button" disabled={retryDisabled} onClick={onRetry}>
          <RotateCw size={15} /> Retry job
        </Button>
      )}
    </section>
  );
}
