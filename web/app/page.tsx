import { ArrowRight, AudioLines, Captions, Download, Laptop, Upload } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import styles from "./landing.module.css";
import { RecorderPreview } from "./recorder-preview";

const setupURL = "https://github.com/Hrithik0112/AI-Video-Localization-Studio#readme";
const steps = [
  {
    icon: Upload,
    title: "Upload a short clip",
    description: "Start with a single-speaker English MP4 that runs 15 seconds or less.",
  },
  {
    icon: Captions,
    title: "Review the translation",
    description: "Choose Hindi or Spanish and a voice. Edit any line and regenerate only the speech you changed.",
  },
  {
    icon: Download,
    title: "Preview and export",
    description: "Compare the original and dubbed videos, apply lip-sync if needed, then download the MP4 and SRT.",
  },
];

export default function Page() {
  return (
    <div className={styles.landing}>
      <header className={styles.header}>
        <div className={styles.headerInner}>
          <Link className={styles.brand} href="/">
            <span className={styles.brandIcon}><AudioLines size={21} aria-hidden="true" /></span>
            Localization Studio
          </Link>
          <nav aria-label="Main navigation" className={styles.nav}>
            <a href="#workflow">How it works</a>
            <a href="#architecture">Architecture</a>
            <a href={setupURL}>Setup</a>
          </nav>
          <Link className={styles.headerAction} href="/studio">
            Open studio <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <main>
        <div className={styles.heroSurface}>
          <section className={styles.hero} aria-labelledby="landing-title">
            <div className={styles.heroCopy}>
              <h1 id="landing-title">Your video.<br /><em>In their language.</em></h1>
              <p>Turn short English videos into Hindi or Spanish dubs. Review every line, compare both versions, and export the video with subtitles.</p>
              <div className={styles.actions}>
                <Link className={styles.primary} href="/studio">Open studio <ArrowRight size={18} aria-hidden="true" /></Link>
              </div>
              <ul className={styles.formats} aria-label="Studio requirements and formats">
                <li><Laptop size={15} aria-hidden="true" /> Runs locally on Mac</li>
                <li>Up to 15 seconds</li>
                <li>MP4 and SRT</li>
              </ul>
            </div>
            <RecorderPreview />
          </section>
        </div>

        <section id="workflow" className={styles.workflow} aria-labelledby="workflow-title">
          <div className={styles.container}>
            <h2 id="workflow-title">How it works</h2>
            <ol className={styles.steps}>
              {steps.map(({ icon: Icon, title, description }) => (
                <li key={title}>
                  <span className={styles.stepIcon}><Icon size={21} aria-hidden="true" /></span>
                  <h3>{title}</h3>
                  <p>{description}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="architecture" className={styles.architecture} aria-labelledby="architecture-title">
          <div className={styles.container}>
            <div className={styles.architectureHeading}>
              <div>
                <h2 id="architecture-title">Project architecture</h2>
                <p>Next.js talks to FastAPI. A Python worker processes jobs from SQLite and writes the media to local storage.</p>
              </div>
              <a className={styles.setupLink} href={setupURL}>Read the setup guide <ArrowRight size={16} aria-hidden="true" /></a>
            </div>
            <figure className={styles.diagram}>
              <div className={styles.diagramScroll} tabIndex={0} role="group" aria-label="Scrollable architecture diagram">
                <Image
                  src="/architecture.svg"
                  alt="Next.js connects to FastAPI. FastAPI and the Python worker share SQLite and local media. The worker runs local dubbing and optional Wav2Lip or Sync Labs."
                  width={1120}
                  height={287}
                  unoptimized
                />
              </div>
              <figcaption>
                <span className={styles.diagramHint}>Scroll for the full diagram.</span>
                Local Wav2Lip uses the same dubbed audio as Sync Labs. The hosted option sends media only after you approve the upload.
              </figcaption>
            </figure>
          </div>
        </section>
      </main>
    </div>
  );
}
