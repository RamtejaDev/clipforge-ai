import type { Metadata } from "next";

import StudioClient from "./StudioClient";

export const metadata: Metadata = {
  title: "Studio",
  description:
    "Paste a YouTube link and forge three captioned vertical Reels. Preview free, then unlock clean HD downloads.",
};

export default function StudioPage() {
  return <StudioClient />;
}
