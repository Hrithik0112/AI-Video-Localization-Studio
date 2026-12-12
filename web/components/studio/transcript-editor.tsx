import { Captions, RotateCw } from "lucide-react";
import { Button } from "../button";
import { languageNames, timecode } from "./display";
import type { TranscriptEditorProps } from "./types";

export function TranscriptEditor({
  segments, language, draft, dirty, active, busy, timing, onChange, onSave, onRegenerate,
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
                <th scope="col">Translation · {languageNames[language]}</th>
              </tr>
            </thead>
            <tbody>
              {segments.map((segment, index) => {
                const warning = timing?.number === index + 1 ? timing : null;
                const warningId = `timing-${segment.id}`;
                return <tr key={segment.id}>
                  <td className="time-cell">{timecode(segment.start_ms)}–{timecode(segment.end_ms)}</td>
                  <td>{segment.source_text}</td>
                  <td>
                    <textarea aria-label={`Translation for segment ${index + 1}`}
                      aria-invalid={!!warning}
                      aria-describedby={warning ? warningId : undefined}
                      value={draft[segment.id] ?? segment.translated_text}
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
                    <Button variant="subtle" className="segment-regenerate" disabled={active || busy}
                      aria-label={`Regenerate segment ${index + 1}`} onClick={() => onRegenerate(segment.id)}>
                      <RotateCw size={13} /> Regenerate segment
                    </Button>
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
