import Link from "next/link";

import { LogoMark } from "@/components/LogoMark";
import { SiteFooter } from "@/components/SiteFooter";

const pipeline = [
  {
    number: "01",
    title: "Listen to every word",
    body: "Whisper large v3 transcribes the full video with word-level timing, so every caption lands exactly when it is spoken.",
    tag: "Groq · whisper-large-v3",
  },
  {
    number: "02",
    title: "Find the moment",
    body: "DeepSeek hunts for a 3-second pattern interrupt, an open loop, and a complete story arc with a satisfying payoff.",
    tag: "DeepSeek · retention editor",
  },
  {
    number: "03",
    title: "Forge the Reel",
    body: "MediaPipe picks one stable speaker crop. FFmpeg adds a cinematic vignette, clean 3–4 word phrase captions, and a bold hook banner.",
    tag: "MediaPipe · FFmpeg · libass",
  },
] as const;

const checks = [
  "Flexible 30–90 second stories that end on a complete payoff",
  "Stable active-speaker crop with smooth top and bottom vignette",
  "Clean 3–4 word captions in Arial Black or Noto Sans Telugu",
  "Free previews · ₹49 unlocks all three clean HD MP4s",
] as const;

const stack = [
  "Python 3.13",
  "FastAPI",
  "yt-dlp",
  "Groq Whisper",
  "DeepSeek",
  "FFmpeg",
  "Next.js 16",
  "TypeScript",
] as const;

function ArrowUpRight({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 16 16"
    >
      <path
        d="M4 12 12 4m0 0H6m6 0v6"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

function Check() {
  return (
    <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border border-[#ccff55]/20 bg-[#ccff55]/10 text-[#ccff55]">
      <svg aria-hidden="true" className="size-3" fill="none" viewBox="0 0 12 12">
        <path
          d="m2.5 6.2 2.2 2.2 4.8-5"
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.5"
        />
      </svg>
    </span>
  );
}

function PhonePreview() {
  return (
    <div aria-hidden="true" className="relative mx-auto w-fit">
      <div className="absolute left-1/2 top-1/2 size-[420px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#ccff55]/10 blur-[100px]" />

      <div className="relative w-[286px] rotate-[1.5deg] rounded-[2.7rem] border border-white/15 bg-[#16181f] p-[7px] shadow-[0_40px_100px_-20px_rgba(0,0,0,0.95)] sm:w-[318px]">
        <div className="rounded-[2.25rem] border border-white/10 bg-black p-[5px]">
          <div className="phone-texture relative aspect-[9/16] overflow-hidden rounded-[1.9rem] bg-[#11131a]">
            <div className="absolute inset-x-0 top-0 z-10 flex items-center justify-between p-4 text-[10px] font-medium text-white/70">
              <span className="rounded-full border border-white/10 bg-black/30 px-2.5 py-1 backdrop-blur-md">
                01 / 03
              </span>
              <span className="rounded-full border border-white/10 bg-black/30 px-2.5 py-1 backdrop-blur-md">
                00:47
              </span>
            </div>

            <div className="absolute inset-x-0 top-16 z-10 flex justify-center">
              <span className="rounded-full bg-[#ccff55] px-3 py-1 text-[9px] font-black uppercase tracking-[0.16em] text-[#101207] shadow-[0_8px_30px_rgba(204,255,85,0.3)]">
                Viral score 94
              </span>
            </div>

            <div className="absolute inset-x-0 bottom-[31%] z-10 px-5 text-center">
              <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-white/45">
                The hard truth
              </p>
              <div className="mt-3">
                <p className="text-[38px] font-black uppercase leading-[0.9] tracking-[-0.045em] text-white drop-shadow-[0_4px_12px_rgba(0,0,0,0.8)]">
                  Most people
                </p>
                <p className="mt-1 text-[38px] font-black uppercase leading-[0.9] tracking-[-0.045em] text-white drop-shadow-[0_4px_12px_rgba(0,0,0,0.8)]">
                  quit at{" "}
                  <span className="relative inline-block text-[#101207]">
                    <span className="absolute inset-x-[-6px] inset-y-[4px] -z-10 -rotate-1 rounded-sm bg-[#ccff55]" />
                    80%
                  </span>
                </p>
              </div>
              <div className="mx-auto mt-4 flex w-fit items-center gap-1.5 rounded-full bg-black/50 px-3 py-1.5 backdrop-blur-md">
                <span className="flex size-1.5 rounded-full bg-[#ccff55]" />
                <span className="text-[8px] font-semibold uppercase tracking-[0.15em] text-white/65">
                  Active word caption
                </span>
              </div>
            </div>

            <div className="absolute inset-x-4 bottom-4 z-10">
              <div className="flex items-center gap-3">
                <div className="flex size-7 items-center justify-center rounded-full bg-white text-black">
                  <svg className="ml-0.5 size-2.5" fill="currentColor" viewBox="0 0 12 12">
                    <path d="M3 1.7 10 6l-7 4.3V1.7Z" />
                  </svg>
                </div>
                <div className="flex-1">
                  <div className="h-1 overflow-hidden rounded-full bg-white/20">
                    <div className="h-full w-[68%] rounded-full bg-[#ccff55]" />
                  </div>
                  <div className="mt-2 flex justify-between text-[8px] font-medium tabular-nums text-white/45">
                    <span>0:47</span>
                    <span>0:12</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="floating-card absolute -left-8 top-[24%] hidden -rotate-3 rounded-2xl border border-white/10 bg-[#11141a]/95 px-4 py-3 shadow-2xl backdrop-blur-xl sm:block">
        <p className="text-[9px] font-semibold uppercase tracking-[0.18em] text-white/35">
          Selected moment
        </p>
        <p className="mt-1.5 text-xs font-semibold text-white">
          0:47 — 1:34
        </p>
      </div>

      <div className="float-delayed absolute -right-10 bottom-[21%] hidden rotate-2 rounded-2xl border border-[#ccff55]/20 bg-[#14190f]/95 px-4 py-3 shadow-2xl backdrop-blur-xl sm:block">
        <div className="flex items-center gap-2.5">
          <span className="flex size-6 items-center justify-center rounded-full bg-[#ccff55] text-[#0a0c05]">
            <svg className="size-3" fill="none" viewBox="0 0 12 12">
              <path
                d="m2.5 6.2 2.2 2.2 4.8-5"
                stroke="currentColor"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="1.8"
              />
            </svg>
          </span>
          <div>
            <p className="text-xs font-semibold text-white">3 clips ready</p>
            <p className="text-[9px] text-white/40">9:16 · captioned</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#06070a] text-[#f5f5ef]">
      <div aria-hidden="true" className="hero-atmosphere pointer-events-none fixed inset-0" />
      <div aria-hidden="true" className="hero-grid pointer-events-none absolute inset-x-0 top-0 h-[920px]" />

      <header className="relative z-20 mx-auto flex h-20 max-w-7xl items-center justify-between px-5 sm:px-8 lg:px-10">
        <a className="group flex items-center gap-2.5" href="#top">
          <LogoMark />
          <span className="text-[15px] font-semibold tracking-[-0.02em]">
            ClipForge <span className="text-[#ccff55]">AI</span>
          </span>
        </a>

        <nav
          aria-label="Main navigation"
          className="hidden items-center gap-8 text-[13px] font-medium text-white/50 md:flex"
        >
          <a className="transition-colors hover:text-white" href="#pipeline">
            Pipeline
          </a>
          <a className="transition-colors hover:text-white" href="#output">
            Output
          </a>
          <a className="transition-colors hover:text-white" href="#stack">
            Stack
          </a>
        </nav>

        <Link
          className="group inline-flex items-center gap-2 rounded-full bg-[#ccff55] px-4 py-2 text-[12px] font-bold text-[#0a0c05] shadow-[0_8px_30px_-12px_rgba(204,255,85,0.7)] transition-transform hover:-translate-y-0.5 sm:px-5"
          href="/studio"
        >
          Open studio
          <ArrowUpRight className="size-3.5 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
        </Link>
      </header>

      <main id="top">
        <section className="relative z-10 mx-auto grid max-w-7xl items-center gap-16 px-5 pb-24 pt-14 sm:px-8 sm:pt-20 lg:grid-cols-[1.02fr_0.98fr] lg:gap-8 lg:px-10 lg:pb-32 lg:pt-24">
          <div>
            <div className="inline-flex items-center gap-2.5 rounded-full border border-white/10 bg-white/[0.035] px-3.5 py-1.5">
              <span className="relative flex size-1.5">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-[#ccff55] opacity-60" />
                <span className="relative inline-flex size-1.5 rounded-full bg-[#ccff55]" />
              </span>
              <span className="text-[10px] font-semibold uppercase tracking-[0.18em] text-white/55">
                Studio live · free watermarked previews
              </span>
            </div>

            <h1 className="mt-7 text-balance text-[3.4rem] font-semibold leading-[0.93] tracking-[-0.065em] sm:text-[4.6rem] lg:text-[5.35rem]">
              One long video.
              <span className="mt-2 block bg-gradient-to-r from-[#f0ffc7] via-[#ccff55] to-[#86ffbc] bg-clip-text pb-1 text-transparent">
                Three viral Reels.
              </span>
            </h1>

            <p className="mt-7 max-w-[560px] text-pretty text-[16px] leading-7 text-white/50 sm:text-[17px]">
              ClipForge AI finds complete stories people can&apos;t scroll past,
              keeps the speaker framed with one stable 9:16 crop, and burns in
              clean phrase captions. Preview free, then unlock all three clean
              HD clips for ₹49.
            </p>

            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <Link
                className="group inline-flex h-12 items-center justify-center gap-2.5 rounded-full bg-[#ccff55] px-6 text-[13px] font-bold text-[#0a0c05] shadow-[0_10px_40px_-10px_rgba(204,255,85,0.65)] transition-transform hover:-translate-y-0.5"
                href="/studio"
              >
                Forge my Reels
                <ArrowUpRight className="size-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </Link>
              <a
                className="inline-flex h-12 items-center justify-center gap-2 rounded-full border border-white/[0.12] bg-white/[0.03] px-6 text-[13px] font-semibold text-white/75 transition-colors hover:border-white/20 hover:bg-white/[0.06] hover:text-white"
                href="#pipeline"
              >
                See the pipeline
                <svg
                  aria-hidden="true"
                  className="size-4 text-white/40"
                  fill="none"
                  viewBox="0 0 16 16"
                >
                  <path
                    d="M8 3v10m0 0 4-4m-4 4L4 9"
                    stroke="currentColor"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth="1.4"
                  />
                </svg>
              </a>
            </div>

            <div className="mt-12 grid max-w-lg grid-cols-3 border-t border-white/[0.08] pt-6">
              <div>
                <p className="text-2xl font-semibold tracking-[-0.04em]">3</p>
                <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.15em] text-white/30">
                  clips per run
                </p>
              </div>
              <div className="border-l border-white/[0.08] pl-6">
                <p className="text-2xl font-semibold tracking-[-0.04em]">30–90s</p>
                <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.15em] text-white/30">
                  story length
                </p>
              </div>
              <div className="border-l border-white/[0.08] pl-6">
                <p className="text-2xl font-semibold tracking-[-0.04em]">9:16</p>
                <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.15em] text-white/30">
                  vertical master
                </p>
              </div>
            </div>
          </div>

          <div className="relative py-6 lg:py-0">
            <div className="mb-5 flex items-center justify-center gap-2 text-[9px] font-semibold uppercase tracking-[0.22em] text-white/25 lg:justify-end lg:pr-20">
              <span className="h-px w-8 bg-white/15" />
              Reel preview
            </div>
            <PhonePreview />
          </div>
        </section>

        <section
          className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-20 sm:px-8 lg:px-10 lg:py-28"
          id="pipeline"
        >
          <div className="grid gap-8 border-t border-white/[0.08] pt-12 lg:grid-cols-[0.85fr_1.15fr] lg:pt-16">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#ccff55]">
                The pipeline
              </p>
              <h2 className="mt-4 max-w-md text-balance text-4xl font-semibold leading-[1.02] tracking-[-0.045em] sm:text-5xl">
                From timeline to hook, in one pass.
              </h2>
            </div>
            <p className="max-w-xl text-pretty text-[15px] leading-7 text-white/45 lg:justify-self-end lg:pt-9">
              Three focused stages. No manual scrubbing, no subtitle guesswork,
              no hand-cut exports. The engine leaves you a transcript, a
              selection manifest, and three platform-ready files.
            </p>
          </div>

          <div className="mt-12 grid gap-4 md:grid-cols-3">
            {pipeline.map((step) => (
              <article
                className="group relative flex min-h-[300px] flex-col overflow-hidden rounded-3xl border border-white/[0.08] bg-white/[0.025] p-7 transition-colors duration-300 hover:border-[#ccff55]/25 hover:bg-white/[0.04]"
                key={step.number}
              >
                <div
                  aria-hidden="true"
                  className="absolute -right-10 -top-12 size-40 rounded-full bg-[#ccff55]/[0.045] blur-2xl transition-opacity duration-300 group-hover:opacity-100"
                />
                <div className="flex items-start justify-between">
                  <span className="font-mono text-[11px] font-medium tracking-[0.18em] text-white/25">
                    {step.number}
                  </span>
                  <span className="flex size-8 items-center justify-center rounded-full border border-white/[0.08] text-white/25 transition-colors group-hover:border-[#ccff55]/20 group-hover:text-[#ccff55]">
                    <ArrowUpRight className="size-3.5" />
                  </span>
                </div>

                <div className="mt-auto pt-16">
                  <h3 className="text-xl font-semibold tracking-[-0.03em] text-white/90">
                    {step.title}
                  </h3>
                  <p className="mt-3 text-[13px] leading-6 text-white/40">
                    {step.body}
                  </p>
                  <p className="mt-6 border-t border-white/[0.07] pt-4 font-mono text-[9px] uppercase tracking-[0.12em] text-white/25">
                    {step.tag}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section
          className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-20 sm:px-8 lg:px-10 lg:py-28"
          id="output"
        >
          <div className="overflow-hidden rounded-[2rem] border border-white/[0.08] bg-white/[0.025]">
            <div className="grid lg:grid-cols-2">
              <div className="p-7 sm:p-10 lg:p-14">
                <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#ccff55]">
                  The output
                </p>
                <h2 className="mt-4 text-balance text-4xl font-semibold leading-[1.02] tracking-[-0.045em] sm:text-5xl">
                  Built for the scroll. Ready for the feed.
                </h2>
                <p className="mt-5 max-w-md text-[14px] leading-7 text-white/40">
                  Every clip is framed, captioned, and encoded as a vertical
                  master. The source transcript and selection reasoning stay
                  with the run so you can inspect or iterate.
                </p>

                <ul className="mt-8 space-y-3.5">
                  {checks.map((check) => (
                    <li className="flex items-start gap-3" key={check}>
                      <Check />
                      <span className="pt-px text-[13px] leading-6 text-white/60">
                        {check}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="relative border-t border-white/[0.08] bg-[#090b0f] p-4 sm:p-8 lg:border-l lg:border-t-0 lg:p-10">
                <div
                  aria-hidden="true"
                  className="absolute right-0 top-0 size-72 rounded-full bg-[#8f7cff]/[0.08] blur-[90px]"
                />
                <div className="relative overflow-hidden rounded-2xl border border-white/[0.09] bg-[#0c0e13] shadow-[0_30px_80px_-30px_rgba(0,0,0,0.9)]">
                  <div className="flex items-center justify-between border-b border-white/[0.07] px-4 py-3">
                    <div className="flex items-center gap-1.5">
                      <span className="size-2 rounded-full bg-white/10" />
                      <span className="size-2 rounded-full bg-white/10" />
                      <span className="size-2 rounded-full bg-white/10" />
                    </div>
                    <span className="font-mono text-[9px] text-white/25">
                      engine.py
                    </span>
                    <span className="rounded-full border border-[#ccff55]/20 bg-[#ccff55]/[0.08] px-2 py-0.5 font-mono text-[8px] font-semibold uppercase tracking-wider text-[#ccff55]">
                      Ready
                    </span>
                  </div>

                  <div className="overflow-x-auto p-5 font-mono text-[10.5px] leading-7 sm:p-6 sm:text-[11.5px]">
                    <p className="whitespace-nowrap text-white/35">
                      <span className="text-[#ccff55]">$</span> python engine.py
                      &quot;youtu.be/...&quot;
                    </p>
                    <p className="mt-4 whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> Downloading
                      at up to 720p...
                    </p>
                    <p className="whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> Transcribed
                      12,438 words in 43:12
                    </p>
                    <p className="whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> DeepSeek
                      selected 3 clips
                    </p>
                    <p className="whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> Clip 01
                      ready · 1080×1920 · 58.4s
                    </p>
                    <p className="whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> Clip 02
                      ready · 1080×1920 · 54.1s
                    </p>
                    <p className="whitespace-nowrap text-white/30">
                      <span className="text-[#8f7cff]">INFO</span> Clip 03
                      ready · 1080×1920 · 59.7s
                    </p>
                    <p className="mt-4 whitespace-nowrap text-[#ccff55]/80">
                      ✓ 3 vertical clips saved
                    </p>
                  </div>
                </div>

                <div className="relative mt-4 grid grid-cols-3 gap-2">
                  {["manifest.json", "transcript.json", "clip_01.ass"].map(
                    (file) => (
                      <div
                        className="rounded-xl border border-white/[0.07] bg-white/[0.02] px-2.5 py-2 text-center"
                        key={file}
                      >
                        <p className="truncate font-mono text-[8px] text-white/30">
                          {file}
                        </p>
                      </div>
                    ),
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>

        <section
          className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-20 sm:px-8 lg:px-10 lg:py-28"
          id="stack"
        >
          <div className="flex flex-col items-start justify-between gap-10 border-y border-white/[0.08] py-12 lg:flex-row lg:items-center">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#ccff55]">
                Under the hood
              </p>
              <h2 className="mt-3 max-w-lg text-balance text-3xl font-semibold leading-[1.05] tracking-[-0.04em] sm:text-4xl">
                A small stack with serious leverage.
              </h2>
            </div>
            <div className="flex max-w-2xl flex-wrap gap-2">
              {stack.map((item) => (
                <span
                  className="rounded-full border border-white/[0.09] bg-white/[0.025] px-3.5 py-2 text-[11px] font-medium text-white/45"
                  key={item}
                >
                  {item}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="relative z-10 mx-auto max-w-7xl px-5 pb-24 pt-16 sm:px-8 lg:px-10">
          <div className="relative overflow-hidden rounded-[2rem] bg-[#ccff55] px-7 py-12 text-[#0a0c05] sm:px-12 sm:py-16">
            <div
              aria-hidden="true"
              className="absolute -right-20 -top-28 size-80 rounded-full border-[45px] border-[#0a0c05]/[0.06]"
            />
            <div
              aria-hidden="true"
              className="absolute -bottom-32 right-24 size-64 rounded-full bg-white/20 blur-3xl"
            />
            <div className="relative flex flex-col justify-between gap-10 lg:flex-row lg:items-end">
              <div>
                <p className="font-mono text-[10px] font-bold uppercase tracking-[0.18em] text-[#0a0c05]/45">
                  Preview free. Pay once. Download clean.
                </p>
                <h2 className="mt-4 max-w-3xl text-balance text-4xl font-bold leading-[0.98] tracking-[-0.05em] sm:text-5xl lg:text-6xl">
                  Three clips, forged before your coffee gets cold.
                </h2>
              </div>
              <Link
                className="group inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-full bg-[#0a0c05] px-6 text-[12px] font-bold text-white transition-transform hover:-translate-y-0.5"
                href="/studio"
              >
                Open the studio
                <ArrowUpRight className="size-4 text-[#ccff55] transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <SiteFooter />
    </div>
  );
}
