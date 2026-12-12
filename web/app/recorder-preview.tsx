"use client";

import { Captions } from "lucide-react";
import Image from "next/image";
import { useState } from "react";
import heroImage from "../public/studio-hero.jpg";
import styles from "./landing.module.css";

const channels = [
  { language: "en", name: "English", label: "English", caption: "A good idea can go further." },
  { language: "hi", name: "Hindi", label: "हिन्दी", caption: "एक अच्छा विचार दूर तक पहुँच सकता है।" },
  { language: "es", name: "Spanish", label: "Español", caption: "Una buena idea puede llegar más lejos." },
];

export function RecorderPreview() {
  const [language, setLanguage] = useState("es");
  const channel = channels.find((item) => item.language === language) ?? channels[0];

  return (
    <figure className={styles.preview} aria-label="Caption preview">
      <div className={styles.deckHeader}>
        <span><Captions size={15} aria-hidden="true" /> Caption preview</span>
        <span>{channel.name}</span>
      </div>
      <div className={styles.monitor}>
        <div className={styles.previewImage}>
          <Image src={heroImage} alt="A creator speaking in a recording studio" preload unoptimized />
          <span className={styles.viewfinder} aria-hidden="true" />
          <span lang={channel.language} aria-live="polite" className={styles.imageCaption}>{channel.caption}</span>
        </div>
      </div>
      <figcaption className={styles.deckFooter}>
        <div role="group" aria-label="Preview language" className={styles.channels}>
          {channels.map(({ language: code, name, label }) => (
            <button key={code} type="button" lang={code} aria-label={name}
              aria-pressed={language === code} onClick={() => setLanguage(code)}>
              {label}
            </button>
          ))}
        </div>
        <span className={styles.grille} aria-hidden="true" />
      </figcaption>
    </figure>
  );
}
