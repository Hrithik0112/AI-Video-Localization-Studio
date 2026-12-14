"use client";

import { AudioLines, Check, Clock3 } from "lucide-react";
import { useState } from "react";
import styles from "./landing.module.css";

const slotEnd = 7_300;
const nextLineStart = 7_700;
const timelineLength = 10_000;
const initialDuration = 7_880;
const ticks = [0, 2, 4, 6, 8, 10];

function seconds(milliseconds: number) {
  return (milliseconds / 1_000).toFixed(2);
}

function timelineWidth(milliseconds: number) {
  return `${milliseconds / timelineLength * 100}%`;
}

export function TimingDemo() {
  const [duration, setDuration] = useState(initialDuration);
  const excess = Math.max(0, duration - nextLineStart);
  const borrowed = Math.max(0, Math.min(duration, nextLineStart) - slotEnd);

  return (
    <div className={styles.timingDemo}>
      <h3><AudioLines size={18} aria-hidden /> Spanish dub timing</h3>
      <dl className={styles.timingFacts}>
        <div><dt>Original line</dt><dd>{seconds(slotEnd)} s</dd></div>
        <div><dt>Usable silence</dt><dd>{seconds(nextLineStart - slotEnd)} s</dd></div>
      </dl>
      <div className={styles.timeline} aria-hidden="true">
        <div className={styles.ruler}>{ticks.map((tick) => <span key={tick}>{tick} s</span>)}</div>
        <div className={styles.sourceTrack}>
          <span className={styles.sourceLine} style={{ width: timelineWidth(slotEnd) }}>Original line</span>
          <span className={styles.sourceGap} style={{ width: timelineWidth(nextLineStart - slotEnd) }} />
          <span className={styles.nextLine}>Next line</span>
        </div>
        <div className={styles.dubTrack}>
          <span className={styles.dubLine} style={{ width: timelineWidth(Math.min(duration, nextLineStart)) }} />
          <span className={styles.dubOverflow}
            style={{ left: timelineWidth(nextLineStart), width: timelineWidth(excess) }} />
          <span className={styles.nextLineMarker} style={{ left: timelineWidth(nextLineStart) }} />
        </div>
      </div>
      <div className={styles.timingControl}>
        <div>
          <label htmlFor="dub-duration">Dubbed line at 1.20× speed</label>
          <span>{seconds(duration)} s</span>
        </div>
        <input id="dub-duration" type="range" min={6_800} max={8_500} step={10} value={duration}
          aria-valuetext={`${seconds(duration)} seconds`}
          onChange={(event) => setDuration(event.currentTarget.valueAsNumber)} />
      </div>
      <p className={styles.timingResult} role="status">
        {excess > 0 ? <Clock3 size={17} aria-hidden /> : <Check size={17} aria-hidden />}
        {excess > 0 ? `Shorten by ${excess} ms to fit before the next line.`
          : borrowed > 0 ? `Fits using ${borrowed} ms of adjacent silence.` : "Fits in the original time slot."}
      </p>
    </div>
  );
}
