import { ArrowRight, AudioLines, ChevronDown, Languages, WandSparkles } from "lucide-react";
import { Button } from "../button";
import { languageName } from "./display";
import type { DubSettingsProps } from "./types";

export function DubSettings({
  options, language, voice, disabled, canGenerate, onLanguageChange, onVoiceChange, onGenerate,
}: DubSettingsProps) {
  const target = options?.languages.find((option) => option.id === language);
  const unavailable = !!options && !!language && !target;
  return (
    <section className="settings-card">
      <h2>Dub settings</h2>
      <label className="field">
        <span>Target language</span>
        <span className="select-wrap">
          <Languages size={16} />
          <select aria-label="Target language" disabled={disabled || !options} value={language}
            onChange={(event) => onLanguageChange(event.target.value)}>
            {unavailable && <option value={language} disabled>{languageName(options, language)}</option>}
            {options?.languages.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
          </select>
          <ChevronDown size={15} />
        </span>
      </label>
      <label className="field">
        <span>Voice</span>
        <span className="select-wrap">
          <AudioLines size={16} />
          <select aria-label="Voice" disabled={disabled || !target} value={voice}
            onChange={(event) => onVoiceChange(event.target.value)}>
            {target?.voices.map((name) => (
              <option key={name} value={name}>
                {name.split("_")[1].replace(/^./, (letter) => letter.toUpperCase())} ({name})
              </option>
            ))}
          </select>
          <ChevronDown size={15} />
        </span>
      </label>
      {unavailable && <p className="field-note">Choose Hindi or Spanish to generate a new dub.</p>}
      <Button variant="primary" className="wide-button" disabled={disabled || !canGenerate} onClick={onGenerate}>
        <WandSparkles size={17} /> Generate dub <ArrowRight size={16} className="button-tail" />
      </Button>
    </section>
  );
}
