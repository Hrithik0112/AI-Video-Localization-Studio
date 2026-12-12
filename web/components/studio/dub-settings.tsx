import { ArrowRight, AudioLines, ChevronDown, Languages, WandSparkles } from "lucide-react";
import { Button } from "../button";
import type { DubSettingsProps, Language } from "./types";

export function DubSettings({
  options, language, voice, disabled, canGenerate, onLanguageChange, onVoiceChange, onGenerate,
}: DubSettingsProps) {
  const voices = options?.languages.find((option) => option.id === language)?.voices;
  return (
    <section className="settings-card">
      <h2>Dub settings</h2>
      <label className="field">
        <span>Target language</span>
        <span className="select-wrap">
          <Languages size={16} />
          <select aria-label="Target language" disabled={disabled || !options} value={language}
            onChange={(event) => onLanguageChange(event.target.value as Language)}>
            <option value="hi">Hindi</option><option value="es">Spanish</option>
          </select>
          <ChevronDown size={15} />
        </span>
      </label>
      <label className="field">
        <span>Voice</span>
        <span className="select-wrap">
          <AudioLines size={16} />
          <select aria-label="Voice" disabled={disabled || !options} value={voice}
            onChange={(event) => onVoiceChange(event.target.value)}>
            {voices?.map((name) => (
              <option key={name} value={name}>
                {name.split("_")[1].replace(/^./, (letter) => letter.toUpperCase())} ({name})
              </option>
            ))}
          </select>
          <ChevronDown size={15} />
        </span>
      </label>
      <Button variant="primary" className="wide-button" disabled={disabled || !canGenerate} onClick={onGenerate}>
        <WandSparkles size={17} /> Generate dub <ArrowRight size={16} className="button-tail" />
      </Button>
    </section>
  );
}
