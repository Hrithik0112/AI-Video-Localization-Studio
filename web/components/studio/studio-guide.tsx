import { Captions, CircleHelp, Download, ScanFace, Upload, Waves, X } from "lucide-react";
import { useRef } from "react";
import { Button } from "../button";

const steps = [
  { Icon: Upload, title: "Upload a clip", text: "Choose a target language and upload a single-speaker English MP4 up to 15 seconds and 100 MB." },
  { Icon: Captions, title: "Review the transcript", text: "Check the translation against the English transcript and edit any lines before generating the dub." },
  { Icon: Waves, title: "Generate the dub", text: "Choose a voice and select Generate dub. Use Regenerate segment to rebuild the dub after changing one line." },
  { Icon: ScanFace, title: "Try lip-sync", text: "For a clear, front-facing clip, select Local Wav2Lip when it’s configured. This step is optional." },
  { Icon: Download, title: "Preview and export", text: "Compare the source with the output, then download the MP4 and translated SRT." },
];

export function StudioGuide() {
  const dialog = useRef<HTMLDialogElement>(null);

  return (
    <>
      <button type="button" className="guide-button" aria-haspopup="dialog" aria-label="Studio walkthrough"
        title="Studio walkthrough" onClick={() => dialog.current?.showModal()}>
        <CircleHelp size={19} aria-hidden /> <span>Studio guide</span>
      </button>
      <dialog ref={dialog} className="studio-dialog" aria-labelledby="guide-title">
        <div className="dialog-heading">
          <h2 id="guide-title">How the studio works</h2>
          <Button variant="subtle" className="icon-button" aria-label="Close walkthrough" title="Close walkthrough"
            onClick={() => dialog.current?.close()}><X size={18} /></Button>
        </div>
        <ol className="guide-steps">
          {steps.map(({ Icon, title, text }) => (
            <li key={title}>
              <span className="guide-step-icon"><Icon size={18} aria-hidden /></span>
              <div><h3>{title}</h3><p>{text}</p></div>
            </li>
          ))}
        </ol>
        <div className="dialog-actions">
          <Button variant="primary" onClick={() => dialog.current?.close()}>Got it</Button>
        </div>
      </dialog>
    </>
  );
}
