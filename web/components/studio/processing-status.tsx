import { Check, CircleAlert, Clock3, RotateCw, ScanFace } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "../button";
import { isActive, timecode } from "./display";
import type { ProcessingStatusProps } from "./types";

const stages: Record<string, string> = {
  queued: "Queued",
  extracting: "Preparing source media",
  transcribing: "Transcribing English",
  translating: "Translating and checking speech timing",
  awaiting_review: "Ready for review",
  synthesizing: "Generating speech",
  aligning: "Aligning speech",
  checking_timing: "Checking line timing",
  dubbing: "Rendering dubbed video",
  lipsyncing: "Processing lip-sync",
  wav2lip_preparing: "Preparing media for Wav2Lip",
  wav2lip_inference: "Running Wav2Lip inference",
  wav2lip_finalizing: "Rendering lip-synced video",
  downloading: "Downloading synced video",
  completed: "Export ready",
};

function InferenceElapsed({ startedAt }: { startedAt: string }) {
  const start = Date.parse(startedAt.replace(" ", "T") + "Z");
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1_000);
    return () => window.clearInterval(timer);
  }, []);
  return <span className="status-number">{timecode(Math.max(0, now - start))} elapsed</span>;
}

export function ProcessingStatus({ project, loading, retryDisabled, onRetry }: ProcessingStatusProps) {
  const job = project?.job;
  const currentJob = job?.revision === project?.revision ? job : null;
  const active = isActive(job);
  const inference = currentJob?.status === "running" && currentJob.stage === "wav2lip_inference";
  const status = currentJob?.status === "failed" ? "Action needed"
    : currentJob ? stages[currentJob.status === "queued" ? "queued" : currentJob.stage]
    : project ? "Ready to generate"
    : loading ? "Loading project" : "Ready to upload";
  const canRetry = currentJob?.status === "failed" && currentJob.timing_segment_number === null && !(
    currentJob.kind === "sync" &&
    (currentJob.provider_terminal || (currentJob.submission_started && !currentJob.provider_job_id))
  );

  return (
    <section className="settings-card processing">
      <h2>Processing</h2>
      <div className="status-line" role="status">
        {currentJob?.status === "failed" ? <CircleAlert size={16} className="failed-icon" />
          : currentJob?.status === "completed" ? <Check size={16} className="done-icon" />
          : inference ? <ScanFace size={16} /> : <Clock3 size={16} />}
        <span>{status}</span>
        {job && active && !inference && <span className="status-number">{job.status === "queued" ? 0 : job.progress}%</span>}
      </div>
      {inference && <InferenceElapsed key={currentJob.updated_at} startedAt={currentJob.updated_at} />}
      {job && active && <progress value={inference ? undefined : job.status === "queued" ? 0 : job.progress}
        max={100} aria-label={inference ? "Wav2Lip inference in progress" : "Processing progress"} />}
      {currentJob?.error && <p className="job-error" role="alert">{currentJob.error}</p>}
      {canRetry && (
        <Button className="wide-button" disabled={retryDisabled} onClick={onRetry}>
          <RotateCw size={15} /> Retry job
        </Button>
      )}
    </section>
  );
}
