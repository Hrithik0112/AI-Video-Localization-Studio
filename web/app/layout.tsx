import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Localization Studio",
  description: "Translate and dub short videos on your Mac.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" suppressHydrationWarning><body>{children}</body></html>;
}
