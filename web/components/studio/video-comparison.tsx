import { ChevronDown, Clapperboard, Clock3, Film, Languages, UploadCloud } from "lucide-react";
import { useRef, useState } from "react";
import { exportURL } from "./api";
import { artifactLabel, languageName } from "./display";
import type { UploadDropzoneProps, VideoComparisonProps } from "./types";

function UploadDropzone({ uploading, onUpload, disabled }: UploadDropzoneProps) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  return (
    <>
      <input ref={fileInput} type="file" accept=".mp4,video/mp4" className="sr-only" tabIndex={-1}
        aria-label="Upload MP4" disabled={disabled || uploading}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          onUpload(file);
        }} />
      <button className={dragging ? "upload-drop dragging" : "upload-drop"} disabled={disabled || uploading}
        onClick={() => fileInput.current?.click()}
        onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          onUpload(event.dataTransfer.files[0]);
        }}>
        <span className="screen-icon"><UploadCloud size={23} /></span>
        <strong>{uploading ? "Uploading…" : "Upload an MP4"}</strong>
        <span>Drop a file here · up to 15 seconds</span>
      </button>
    </>
  );
}

export function VideoComparison({
  project, artifact, language, options, uploading, stale, onUpload, onArtifactChange,
}: VideoComparisonProps) {
  const sourceReady = project?.job && !["queued", "extracting"].includes(project.job.stage);
  return (
    <>
      <section className="players" aria-label="Video comparison">
        <div className="player">
          <div className="player-heading"><h2><Film size={16} /> Original</h2><span>English</span></div>
          <div className="screen">
            {project ? (
              <video controls playsInline preload="metadata" aria-label="Original video"
                src={`/api/projects/${project.id}/source${sourceReady ? "?prepared=1" : ""}`} />
            ) : <UploadDropzone uploading={uploading} onUpload={onUpload} disabled={!language} />}
          </div>
        </div>
        <div className="player">
          <div className="player-heading">
            <h2><Languages size={16} /> Localized</h2>
            {project && project.artifacts.length > 1 && artifact ? (
              <label className="artifact-menu">
                <span className="sr-only">Preview output</span>
                <select value={artifact.id} onChange={(event) => onArtifactChange(event.target.value)}>
                  {project.artifacts.map((item) => (
                    <option key={item.id} value={item.id}>{artifactLabel(item, options)}</option>
                  ))}
                </select>
                <ChevronDown size={13} />
              </label>
            ) : <span>{artifact ? artifactLabel(artifact, options) : languageName(options, language)}</span>}
          </div>
          <div className="screen">
            {project && artifact ? (
              <video controls playsInline preload="metadata" aria-label="Localized video"
                src={exportURL(project.id, artifact, "mp4", false)} />
            ) : (
              <div className="screen-empty">
                <span className="screen-icon"><Clapperboard size={23} /></span>
                <span>Dubbed preview appears here</span>
              </div>
            )}
          </div>
        </div>
      </section>
      {artifact && stale && (
        <p className="stale-note">
          <Clock3 size={15} /> This preview is out of date. Generate a new output to export the current edits.
        </p>
      )}
    </>
  );
}
