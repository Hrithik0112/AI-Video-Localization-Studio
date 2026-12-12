import { ChevronDown, Film } from "lucide-react";
import { useState } from "react";
import { Button } from "../button";
import type { LipSyncProvider, LipSyncSettingsProps } from "./types";

export function LipSyncSettings({
  provider, syncEnabled, disabled, canSubmit, consentScope, onProviderChange, onSubmit,
}: LipSyncSettingsProps) {
  const [approvedScope, setApprovedScope] = useState<string | null>(null);
  const consent = approvedScope === consentScope;

  function submit() {
    setApprovedScope(null);
    onSubmit(consent);
  }

  return (
    <section className="settings-card">
      <h2>Lip-sync <span>Optional</span></h2>
      <label className="field">
        <span>Provider</span>
        <span className="select-wrap">
          <Film size={16} />
          <select aria-label="Provider" value={provider} disabled={disabled}
            onChange={(event) => { onProviderChange(event.target.value as LipSyncProvider); setApprovedScope(null); }}>
            <option value="mock">Local mock</option>
            <option value="sync" disabled={!syncEnabled}>Sync Labs{syncEnabled ? "" : " · API key required"}</option>
          </select>
          <ChevronDown size={15} />
        </span>
      </label>
      {provider === "sync" ? (
        <label className="consent">
          <input type="checkbox" checked={consent}
            onChange={(event) => setApprovedScope(event.target.checked ? consentScope : null)} />
          <span>Send the original video and dubbed audio to Sync Labs using one free generation.</span>
        </label>
      ) : <p className="field-note">The local mock reuses the dub with the original mouth movements.</p>}
      <Button className="wide-button"
        disabled={!canSubmit || disabled || (provider === "sync" && !consent)}
        onClick={submit}>
        {provider === "mock" ? "Run mock" : "Submit to Sync Labs"}
      </Button>
    </section>
  );
}
