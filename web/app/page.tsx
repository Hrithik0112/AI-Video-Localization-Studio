import { ArrowDown, ArrowRight, AudioLines, Captions, Clock3, Download, FileVideo, Laptop, Upload } from "lucide-react";
import { Patch } from "@lucasmarkes/hairline/react";
import Link from "next/link";
import styles from "./landing.module.css";
import { RecorderPreview } from "./recorder-preview";
import { TimingDemo } from "./timing-demo";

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
            <a href="#timing">Timing demo</a>
            <a href={setupURL}>Setup</a>
          </nav>
          <Link className={styles.headerAction} href="/studio">
            Open studio <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <main id="main-content">
        <div className={styles.heroSurface}>
          <section className={styles.hero} aria-labelledby="landing-title">
            <div className={styles.heroCopy}>
              <h1 id="landing-title"><span>Dub videos in</span> Hindi or Spanish.</h1>
              <p>Turn a short English clip into a dub on your Mac. Edit the translation, compare the two versions, and export the video with subtitles.</p>
              <div className={styles.actions}>
                <Link className={styles.primary} href="/studio">Open studio <ArrowRight size={18} aria-hidden="true" /></Link>
                <a className={styles.workflowLink} href="#workflow">See how it works <ArrowDown size={16} aria-hidden="true" /></a>
              </div>
            </div>
            <RecorderPreview />
            <ul className={styles.formats} aria-label="Studio requirements and formats">
              <li><Laptop size={17} aria-hidden="true" /> Apple Silicon Mac</li>
              <li><Clock3 size={17} aria-hidden="true" /> Clips up to 15 seconds</li>
              <li><FileVideo size={17} aria-hidden="true" /> MP4 and SRT exports</li>
            </ul>
          </section>
        </div>

        <section id="workflow" className={styles.workflow} aria-labelledby="workflow-title">
          <div className={`${styles.container} ${styles.workflowGrid}`}>
            <div>
              <h2 id="workflow-title">How it works</h2>
              <ol className={styles.steps} role="list">
                {steps.map(({ icon: Icon, title, description }, index) => (
                  <li key={title}>
                    <span className={styles.stepNumber} aria-hidden="true">{String(index + 1).padStart(2, "0")}</span>
                    <div>
                      <h3>{title}</h3>
                      <p>{description}</p>
                    </div>
                    <Icon size={21} className={styles.stepIcon} aria-hidden="true" />
                  </li>
                ))}
              </ol>
            </div>
            <div className={styles.patchPanel} aria-hidden="true">
              <Patch className={styles.patchFigure} theme="dark" intensity={0.62} />
            </div>
          </div>
        </section>

        <section id="timing" className={styles.timing} aria-labelledby="timing-title">
          <div className={`${styles.container} ${styles.timingGrid}`}>
            <div className={styles.timingCopy}>
              <h2 id="timing-title">Make the words fit.</h2>
              <p>When a dub runs long, the studio can use the silence before the next line. Drag the slider to see when a Spanish translation fits.</p>
            </div>
            <TimingDemo />
          </div>
        </section>
      </main>
      <footer className={styles.footer}>
        <div className={`${styles.container} ${styles.footerInner}`}>
          <span className={styles.brand}><AudioLines size={20} aria-hidden="true" /> Localization Studio</span>
          <Link className={styles.headerAction} href="/studio">Open studio <ArrowRight size={16} aria-hidden="true" /></Link>
        </div>
      </footer>
    </div>
  );
}
