import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "ClipForge AI — Turn long videos into viral Reels",
    template: "%s · ClipForge AI",
  },
  description:
    "ClipForge AI turns long YouTube videos into three captioned, 9:16 Reels using Groq Whisper, DeepSeek, and FFmpeg.",
  applicationName: "ClipForge AI",
  keywords: [
    "YouTube to Reels",
    "AI video editor",
    "vertical video",
    "viral clips",
    "auto captions",
  ],
  openGraph: {
    title: "ClipForge AI — Turn long videos into viral Reels",
    description:
      "One long video in. Three captioned, platform-ready Reels out.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
