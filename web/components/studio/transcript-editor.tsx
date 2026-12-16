import { Captions, RotateCw, Timer } from "lucide-react";
import { Button } from "../button";
import { timecode } from "./display";
import type { TimingCheck, TranscriptEditorProps } from "./types";

function timingMessage(check: TimingCheck, slotMs: number) {
  if (check.status === "queued") return "Timing check queued.";
  if (check.status === "running") return "Measuring speech with the selected voice…";
  if (check.status === "failed") return check.error ?? "Could not check timing. Try again.";
  const fitted = check.timing_fitted_ms;
  const available = check.timing_window_ms;
  if (fitted === null || available === null) return "Timing result unavailable. Try again.";
  const duration = `Speech takes ${(fitted / 1000).toFixed(3)}s.`;
  if (fitted <= slotMs) return `Fits in the original slot. ${duration}`;
  if (fitted <= available) {
    return `Fits using ${((fitted - slotMs) / 1000).toFixed(3)}s of adjacent silence. ${duration}`;
  }
  return `Shorten the spoken line by at least ${((fitted - available) / 1000).toFixed(3)}s. ${duration} ${(available / 1000).toFixed(3)}s is available including adjacent silence.`;
}

export function TranscriptEditor({
  segments, languageName, draft, dirty, active, busy, timing, timingChecks, onChange, onSave, onRegenerate, onCheckTiming,
}: TranscriptEditorProps) {
  return (
    <section className="transcript">
      <div className="transcript-heading">
        <div>
          <h2><Captions size={20} /> Transcript</h2>
          {segments.length > 0 && <span>{segments.length} {segments.length === 1 ? "segment" : "segments"}</span>}
        </div>
        {dirty && <Button disabled={busy || active} onClick={onSave}>Save edits</Button>}
      </div>
      {segments.length ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">English source</th>
                <th scope="col">Translation · {languageName}</th>
              </tr>
            </thead>
            <tbody>
              {segments.map((segment, index) => {
                const text = draft[segment.id] ?? segment.translated_text;
                const normalized = text.trim().replace(/\s+/g, " ");
                const warning = timing?.number === index + 1 && normalized === segment.translated_text ? timing : null;
                const measured = timingChecks.find((result) =>
                  result.timing_segment_id === segment.id && result.timing_text === normalized);
                const check = warning && measured?.status === "completed" ? undefined : measured;
                const tooLong = check?.status === "completed" && check.timing_fitted_ms !== null &&
                  check.timing_window_ms !== null && check.timing_fitted_ms > check.timing_window_ms;
                const warningId = `timing-${segment.id}`;
                const checkId = `timing-check-${segment.id}`;
                const descriptions = [warning && warningId, check && checkId].filter(Boolean).join(" ");
                return <tr key={segment.id}>
                  <td className="time-cell">{timecode(segment.start_ms)}–{timecode(segment.end_ms)}</td>
                  <td>{segment.source_text}</td>
                  <td>
                    <textarea aria-label={`Translation for segment ${index + 1}`}
                      aria-invalid={!!warning || tooLong}
                      aria-describedby={descriptions || undefined}
                      value={text}
                      disabled={busy || active} rows={3} maxLength={1500}
                      onChange={(event) => onChange(segment.id, event.target.value)} />
                    {warning && (
                      <p id={warningId} className="segment-timing">
                        {warning.fittedMs != null ? <>
                          Shorten the spoken line by at least <strong>{((warning.fittedMs - warning.windowMs) / 1000).toFixed(3)}s</strong> and regenerate.
                          At maximum speed it takes {(warning.fittedMs / 1000).toFixed(3)}s, with {(warning.windowMs / 1000).toFixed(3)}s available including usable silence.
                        </> : <>
                          Speech takes {(warning.spokenMs / 1000).toFixed(2)}s. This segment has {(warning.windowMs / 1000).toFixed(2)}s.
                          Regenerate to check whether adjacent silence can help it fit.
                        </>}
                      </p>
                    )}
                    <p id={checkId} role="status" className={tooLong || check?.status === "failed" ? "segment-timing" : "segment-check-result"}>
                      {check && timingMessage(check, segment.end_ms - segment.start_ms)}
                    </p>
                    <div className="segment-actions">
                      <Button variant="subtle" className="segment-regenerate" disabled={active || busy || !normalized}
                        aria-label={`Check timing for segment ${index + 1}`} onClick={() => onCheckTiming(segment.id, normalized)}>
                        <Timer size={14} /> Check timing
                      </Button>
                      <Button variant="subtle" className="segment-regenerate" disabled={active || busy}
                        aria-label={`Regenerate segment ${index + 1}`} onClick={() => onRegenerate(segment.id)}>
                        <RotateCw size={13} /> Regenerate segment
                      </Button>
                    </div>
                  </td>
                </tr>;
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="transcript-empty">
          <Captions size={25} />
          <p>{active ? "Preparing the transcript…" : "Your transcript will appear here after upload."}</p>
        </div>
      )}
    </section>
  );
}
