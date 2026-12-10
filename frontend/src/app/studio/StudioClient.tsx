"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

import { LogoMark } from "@/components/LogoMark";
import { SiteFooter } from "@/components/SiteFooter";
import {
  ALLOWED_VIDEO_EXTENSIONS,
  ApiError,
  MAX_UPLOAD_BYTES,
  apiDocsUrl,
  createJob,
  createRazorpayOrder,
  createUploadJob,
  getJob,
  getPaymentConfig,
  mediaUrl,
  verifyRazorpayPayment,
  type JobStatus,
  type PaymentConfig,
} from "@/lib/api";
import type {
  RazorpayCheckoutInstance,
  RazorpayCheckoutOptions,
  RazorpayPaymentFailure,
  RazorpayPaymentSuccess,
} from "@/types/razorpay";

const STORAGE_KEY = "clipforge-active-job-v1";
const RAZORPAY_SCRIPT = "https://checkout.razorpay.com/v1/checkout.js";

const STAGE_LABELS: Record<string, string> = {
  queued: "Waiting in the render queue",
  starting: "Waking up the engine",
  fetching_metadata: "Reading the YouTube video",
  downloading: "Downloading the source",
  preparing_audio: "Preparing the audio track",
  extracting_audio: "Extracting speech",
  preparing_transcription: "Sending audio to Whisper",
  transcribing: "Transcribing every word",
  selecting_clips: "Scoring the strongest hooks",
  tracking_faces: "Following the active speaker",
  rendering: "Rendering vertical Reels",
  finalizing: "Finalizing the pack",
  previews: "Adding preview watermarks",
  completed: "Your pack is ready",
  failed: "Something went wrong",
};

const PROGRESS_STEPS = [
  "Download",
  "Transcribe",
  "Hooks",
  "Render",
  "Preview",
] as const;

const STAGE_TO_STEP: Record<string, number> = {
  queued: 0,
  starting: 0,
  fetching_metadata: 0,
  downloading: 0,
  preparing_audio: 0,
  extracting_audio: 0,
  preparing_transcription: 1,
  transcribing: 1,
  selecting_clips: 2,
  tracking_faces: 3,
  rendering: 3,
  finalizing: 3,
  previews: 4,
  completed: 4,
};

type JobSession = {
  jobId: string;
  token: string;
};

function ArrowRight({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 16 16"
    >
      <path
        d="M2.5 8h11m0 0-4-4m4 4-4 4"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.5"
      />
    </svg>
  );
}

function DownloadIcon({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 16 16"
    >
      <path
        d="M8 2.5v7.2m0 0L5 6.8m3 2.9 3-2.9M3 12.8h10"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

function LockIcon({ className = "size-3.5" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 16 16"
    >
      <rect
        height="6.6"
        rx="1.7"
        stroke="currentColor"
        strokeWidth="1.3"
        width="9.4"
        x="3.3"
        y="7.1"
      />
      <path
        d="M5.5 7.1V5.2a2.5 2.5 0 0 1 5 0v1.9"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.3"
      />
    </svg>
  );
}

function CheckCircle({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 16 16"
    >
      <circle cx="8" cy="8" r="6.25" stroke="currentColor" strokeWidth="1.3" />
      <path
        d="m5 8.1 1.9 1.9L11 5.9"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.4"
      />
    </svg>
  );
}

function YouTubeIcon({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="currentColor"
      viewBox="0 0 24 24"
    >
      <path d="M21.6 7.2a2.8 2.8 0 0 0-2-2C17.8 4.7 12 4.7 12 4.7s-5.8 0-7.6.5a2.8 2.8 0 0 0-2 2A29 29 0 0 0 2 12a29 29 0 0 0 .4 4.8 2.8 2.8 0 0 0 2 2c1.8.5 7.6.5 7.6.5s5.8 0 7.6-.5a2.8 2.8 0 0 0 2-2A29 29 0 0 0 22 12a29 29 0 0 0-.4-4.8ZM10 15.2V8.8l5.5 3.2-5.5 3.2Z" />
    </svg>
  );
}

function UploadIcon({ className = "size-4" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      fill="none"
      viewBox="0 0 24 24"
    >
      <path
        d="M12 16V4m0 0 4.2 4.2M12 4 7.8 8.2M5 15v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-3"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.6"
      />
    </svg>
  );
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function Spinner({ className = "size-5" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block animate-spin rounded-full border-2 border-current border-r-transparent ${className}`}
    />
  );
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError || error instanceof Error) {
    return error.message;
  }
  return "Something unexpected went wrong. Please try again.";
}

function validYouTubeUrl(value: string): boolean {
  try {
    const parsed = new URL(value.trim());
    const host = parsed.hostname.toLowerCase().replace(/^www\./, "");
    if (!["youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "youtube-nocookie.com"].includes(host)) {
      return false;
    }
    if (host === "youtu.be") {
      return parsed.pathname.length > 2;
    }
    return (
      parsed.pathname === "/watch" ||
      parsed.pathname.startsWith("/shorts/") ||
      parsed.pathname.startsWith("/live/") ||
      parsed.pathname.startsWith("/embed/")
    );
  } catch {
    return false;
  }
}

function saveSession(session: JobSession | null): void {
  try {
    if (session) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // Private browsing or blocked storage should not break the studio.
  }
}

function readSession(): JobSession | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<JobSession>;
    if (
      typeof parsed.jobId !== "string" ||
      typeof parsed.token !== "string" ||
      parsed.jobId.length < 8 ||
      parsed.token.length < 8
    ) {
      return null;
    }
    return { jobId: parsed.jobId, token: parsed.token };
  } catch {
    return null;
  }
}

function formatDuration(seconds: number): string {
  const rounded = Math.max(0, Math.round(seconds));
  return `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, "0")}`;
}

function loadRazorpayCheckout(): Promise<void> {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Razorpay can only load in the browser."));
  }
  if (window.Razorpay) {
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(
      `script[src="${RAZORPAY_SCRIPT}"]`,
    );
    if (existing) {
      existing.remove();
    }
    const script = document.createElement("script");
    script.src = RAZORPAY_SCRIPT;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () =>
      reject(
        new Error(
          "Could not load Razorpay Checkout. Check your internet connection and try again.",
        ),
      );
    document.body.appendChild(script);
  });
}

function ProgressPanel({
  job,
  pollError,
}: {
  job: JobStatus;
  pollError: string | null;
}) {
  const stageStep = STAGE_TO_STEP[job.stage] ?? 0;
  const activeStep = job.progress >= 85 ? 4 : stageStep;
  const title = job.title || "Your video";
  const stageLabel = STAGE_LABELS[job.stage] || "Forging your Reels";

  return (
    <section
      aria-live="polite"
      className="overflow-hidden rounded-[2rem] border border-white/[0.09] bg-[#0b0d12]/90 shadow-[0_30px_90px_-40px_rgba(0,0,0,0.95)] backdrop-blur-sm"
    >
      <div className="relative border-b border-white/[0.07] px-6 py-7 sm:px-9 sm:py-8">
        <div
          aria-hidden="true"
          className="absolute -right-16 -top-24 size-64 rounded-full bg-[#ccff55]/[0.06] blur-[70px]"
        />
        <div className="relative flex flex-col justify-between gap-6 sm:flex-row sm:items-start">
          <div className="min-w-0">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#ccff55]/20 bg-[#ccff55]/[0.07] px-3 py-1">
              <span className="relative flex size-1.5">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-[#ccff55] opacity-70" />
                <span className="relative inline-flex size-1.5 rounded-full bg-[#ccff55]" />
              </span>
              <span className="text-[9px] font-bold uppercase tracking-[0.2em] text-[#ccff55]">
                {job.status === "queued" ? "Queued" : "Forging"}
              </span>
            </div>
            <h2 className="mt-4 truncate text-2xl font-semibold tracking-[-0.035em] sm:text-3xl">
              {title}
            </h2>
            <p className="mt-2 text-sm text-white/40">{stageLabel}</p>
          </div>
          <div className="shrink-0 sm:text-right">
            <p className="text-5xl font-semibold tabular-nums tracking-[-0.06em] text-white sm:text-6xl">
              {job.progress}
              <span className="text-2xl text-[#ccff55]">%</span>
            </p>
          </div>
        </div>

        <div className="relative mt-8">
          <div className="h-2 overflow-hidden rounded-full bg-white/[0.07]">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#a6e83f] via-[#ccff55] to-[#e4ff9a] shadow-[0_0_20px_rgba(204,255,85,0.4)] transition-[width] duration-700 ease-out"
              style={{ width: `${Math.max(3, job.progress)}%` }}
            />
          </div>
          <p className="mt-4 min-h-6 text-[13px] leading-6 text-white/55">
            {job.message}
          </p>
        </div>
      </div>

      <div className="px-6 py-6 sm:px-9 sm:py-7">
        <div className="grid grid-cols-5 gap-2">
          {PROGRESS_STEPS.map((step, index) => {
            const complete = index < activeStep;
            const active = index === activeStep;
            return (
              <div className="min-w-0" key={step}>
                <div className="flex items-center gap-1.5">
                  <span
                    className={`flex size-5 shrink-0 items-center justify-center rounded-full border text-[8px] font-bold transition-colors ${
                      complete
                        ? "border-[#ccff55] bg-[#ccff55] text-[#0a0c05]"
                        : active
                          ? "border-[#ccff55]/60 bg-[#ccff55]/10 text-[#ccff55]"
                          : "border-white/10 bg-white/[0.025] text-white/25"
                    }`}
                  >
                    {complete ? <CheckCircle className="size-3" /> : index + 1}
                  </span>
                  {index < PROGRESS_STEPS.length - 1 && (
                    <span
                      className={`hidden h-px flex-1 sm:block ${
                        complete ? "bg-[#ccff55]/40" : "bg-white/[0.06]"
                      }`}
                    />
                  )}
                </div>
                <p
                  className={`mt-2 truncate text-[9px] font-semibold uppercase tracking-[0.1em] ${
                    active
                      ? "text-[#ccff55]"
                      : complete
                        ? "text-white/50"
                        : "text-white/20"
                  }`}
                >
                  {step}
                </p>
              </div>
            );
          })}
        </div>

        {pollError && (
          <div className="mt-6 flex items-start gap-2 rounded-xl border border-amber-300/15 bg-amber-300/[0.05] px-3.5 py-3 text-[11px] leading-5 text-amber-100/70">
            <span className="mt-0.5 size-1.5 shrink-0 rounded-full bg-amber-300" />
            {pollError} We&apos;ll keep checking automatically.
          </div>
        )}

        <p className="mt-6 border-t border-white/[0.06] pt-5 text-[10px] leading-5 text-white/25">
          Keep this tab open for the live view. The job continues on the server,
          and this browser can restore it after a refresh.
        </p>
      </div>
    </section>
  );
}

function ClipCard({
  clip,
  paid,
}: {
  clip: JobStatus["clips"][number];
  paid: boolean;
}) {
  return (
    <article className="group overflow-hidden rounded-3xl border border-white/[0.08] bg-white/[0.025]">
      <div className="relative aspect-[9/16] overflow-hidden bg-black">
        <video
          aria-label={`Preview of ${clip.title}`}
          className="h-full w-full object-cover"
          controls
          playsInline
          poster={clip.poster_url ? mediaUrl(clip.poster_url) : undefined}
          preload="metadata"
          src={mediaUrl(clip.preview_url)}
        />
        <div className="pointer-events-none absolute inset-x-0 top-0 flex items-center justify-between p-3">
          <span className="rounded-full border border-white/10 bg-black/55 px-2.5 py-1 text-[8px] font-bold uppercase tracking-[0.15em] text-white/65 backdrop-blur-md">
            {paid ? "Watermarked preview" : "Free preview"}
          </span>
          <span className="rounded-full border border-white/10 bg-black/55 px-2.5 py-1 text-[8px] font-semibold tabular-nums text-white/55 backdrop-blur-md">
            {formatDuration(clip.duration)}
          </span>
        </div>
      </div>
      <div className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-mono text-[8px] font-semibold uppercase tracking-[0.16em] text-[#ccff55]/70">
              Clip {String(clip.index).padStart(2, "0")}
            </p>
            <p className="mt-1.5 line-clamp-2 text-[13px] font-bold uppercase leading-5 tracking-[-0.01em] text-[#e9ff9b]">
              {clip.hook_headline || clip.title}
            </p>
            <h3 className="mt-1 line-clamp-2 text-[11px] font-medium leading-4 tracking-[-0.01em] text-white/35">
              {clip.title}
            </h3>
          </div>
          <span className="shrink-0 rounded-full border border-white/[0.07] bg-white/[0.03] px-2 py-1 text-[8px] font-semibold tabular-nums text-white/40">
            {Math.round(clip.virality_score)} score
          </span>
        </div>

        {paid && clip.download_url ? (
          <a
            className="mt-4 flex h-10 items-center justify-center gap-2 rounded-xl bg-[#ccff55] text-[11px] font-bold text-[#0a0c05] transition-transform hover:-translate-y-0.5"
            href={mediaUrl(clip.download_url)}
          >
            Download clean MP4
            <DownloadIcon className="size-3.5" />
          </a>
        ) : (
          <div className="mt-4 flex h-10 items-center justify-center gap-2 rounded-xl border border-white/[0.07] bg-white/[0.02] text-[10px] font-medium text-white/30">
            <LockIcon />
            Clean download locked
          </div>
        )}
      </div>
    </article>
  );
}

function PaymentPanel({
  job,
  paymentConfig,
  paying,
  paymentError,
  paymentNotice,
  onUnlock,
  onRefresh,
}: {
  job: JobStatus;
  paymentConfig: PaymentConfig | null;
  paying: boolean;
  paymentError: string | null;
  paymentNotice: string | null;
  onUnlock: () => void;
  onRefresh: () => void;
}) {
  const disabled = paying || paymentConfig?.enabled === false;

  return (
    <section className="mt-8 overflow-hidden rounded-[2rem] border border-white/[0.09] bg-white/[0.025]">
      <div className="grid lg:grid-cols-[1.15fr_0.85fr]">
        <div className="p-6 sm:p-8 lg:p-10">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1">
            <LockIcon className="text-[#ccff55]" />
            <span className="text-[9px] font-bold uppercase tracking-[0.18em] text-white/45">
              Unlock the pack
            </span>
          </div>
          <h2 className="mt-5 max-w-lg text-balance text-3xl font-semibold leading-[1.05] tracking-[-0.04em] sm:text-4xl">
            Remove the watermark. Keep the good stuff.
          </h2>
          <p className="mt-4 max-w-md text-[13px] leading-6 text-white/40">
            One payment unlocks all three clean, watermark-free
            1080 × 1920 MP4 files. No subscription.
          </p>

          <ul className="mt-6 grid gap-3 sm:grid-cols-2">
            {[
              "No ClipForge watermark",
              "Full HD 1080 × 1920",
              "All 3 Reels included",
              "One-time ₹49 payment",
            ].map((item) => (
              <li
                className="flex items-center gap-2.5 text-[12px] text-white/60"
                key={item}
              >
                <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-[#ccff55]/10 text-[#ccff55]">
                  <CheckCircle className="size-3" />
                </span>
                {item}
              </li>
            ))}
          </ul>
        </div>

        <div className="border-t border-white/[0.08] bg-[#0a0c10]/70 p-6 sm:p-8 lg:border-l lg:border-t-0 lg:p-10">
          <div className="flex items-end justify-between gap-4">
            <div>
              <p className="text-[9px] font-semibold uppercase tracking-[0.18em] text-white/25">
                One-time pack
              </p>
              <p className="mt-2 text-4xl font-semibold tracking-[-0.05em]">
                {job.payment.amount_display}
              </p>
            </div>
            <span className="rounded-full border border-[#ccff55]/20 bg-[#ccff55]/[0.07] px-2.5 py-1 text-[8px] font-bold uppercase tracking-[0.14em] text-[#ccff55]">
              No subscription
            </span>
          </div>

          <button
            className="mt-7 flex h-12 w-full items-center justify-center gap-2 whitespace-nowrap rounded-full bg-[#ccff55] px-5 text-[12px] font-bold text-[#0a0c05] shadow-[0_12px_40px_-14px_rgba(204,255,85,0.8)] transition-transform hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0"
            disabled={disabled}
            onClick={onUnlock}
            type="button"
          >
            {paying ? (
              <>
                <Spinner className="size-4" />
                Opening secure checkout...
              </>
            ) : (
              <>
                Pay {job.payment.amount_display} · Unlock 3 HD clips
                <ArrowRight />
              </>
            )}
          </button>

          <p className="mt-3 flex items-center justify-center gap-1.5 text-[9px] text-white/25">
            <LockIcon className="size-3" />
            Secured by Razorpay · UPI, cards &amp; netbanking
          </p>

          <p className="mt-2 text-center text-[9px] leading-4 text-white/20">
            By paying, you agree to our{" "}
            <Link
              className="underline underline-offset-2 transition-colors hover:text-white/50"
              href="/terms"
            >
              Terms
            </Link>{" "}
            and{" "}
            <Link
              className="underline underline-offset-2 transition-colors hover:text-white/50"
              href="/refund"
            >
              Refund Policy
            </Link>
            .
          </p>

          {paymentConfig?.enabled === false && (
            <p className="mt-4 rounded-xl border border-amber-300/15 bg-amber-300/[0.05] px-3 py-2.5 text-[10px] leading-4 text-amber-100/65">
              Razorpay keys are not configured on this server yet, so checkout is
              disabled. Free previews still work.
            </p>
          )}

          {paymentNotice && (
            <p className="mt-4 flex items-center gap-2 text-[11px] text-[#ccff55]">
              <Spinner className="size-3" />
              {paymentNotice}
            </p>
          )}

          {paymentError && (
            <div className="mt-4 rounded-xl border border-red-300/15 bg-red-300/[0.05] px-3 py-2.5 text-[10px] leading-5 text-red-100/70">
              <p>{paymentError}</p>
              <button
                className="mt-1.5 font-semibold text-white/70 underline underline-offset-2 hover:text-white"
                onClick={onRefresh}
                type="button"
              >
                Payment already went through? Refresh status
              </button>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

export default function StudioClient() {
  const [videoUrl, setVideoUrl] = useState("");
  const [sourceMode, setSourceMode] = useState<"youtube" | "upload">("youtube");
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [session, setSession] = useState<JobSession | null>(null);
  const [job, setJob] = useState<JobStatus | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [pollError, setPollError] = useState<string | null>(null);
  const [paymentConfig, setPaymentConfig] = useState<PaymentConfig | null>(null);
  const [paying, setPaying] = useState(false);
  const [paymentError, setPaymentError] = useState<string | null>(null);
  const [paymentNotice, setPaymentNotice] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const completedUnpaid =
    job?.status === "completed" && job?.payment.paid !== true;

  useEffect(() => {
    let active = true;
    const restoreTimer = window.setTimeout(() => {
      if (!active) return;
      const stored = readSession();
      setSession(stored);
      setInitializing(stored !== null);
    }, 0);

    getPaymentConfig()
      .then((config) => {
        if (active) setPaymentConfig(config);
      })
      .catch(() => {
        if (active) setPaymentConfig(null);
      });
    return () => {
      active = false;
      clearTimeout(restoreTimer);
    };
  }, []);

  useEffect(() => {
    if (!session) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      try {
        const current = await getJob(session.jobId, session.token);
        if (cancelled) return;
        setJob(current);
        setPollError(null);
        setInitializing(false);
        if (current.status === "completed" || current.status === "failed") {
          return;
        }
      } catch (error) {
        if (cancelled) return;
        if (
          error instanceof ApiError &&
          (error.status === 403 || error.status === 404)
        ) {
          saveSession(null);
          setSession(null);
          setJob(null);
          setInitializing(false);
          setFormError(
            "That job session has expired. Paste a YouTube link or upload a video to start a new pack.",
          );
          return;
        }
        setPollError(errorMessage(error));
        setInitializing(false);
      }
      timer = setTimeout(poll, 1_200);
    };

    void poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [session]);

  useEffect(() => {
    if (!session || !completedUnpaid) return;
    let active = true;
    let inFlight = false;

    const syncPayment = async () => {
      if (inFlight || document.visibilityState !== "visible") return;
      inFlight = true;
      try {
        const current = await getJob(session.jobId, session.token);
        if (active) {
          setJob((previous) => {
            if (previous?.payment.paid && !current.payment.paid) {
              return previous;
            }
            return current;
          });
        }
      } catch {
        // Razorpay webhooks can unlock the pack even if checkout's callback was lost.
      } finally {
        inFlight = false;
      }
    };

    const timer = window.setInterval(syncPayment, 8_000);
    window.addEventListener("focus", syncPayment);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("focus", syncPayment);
    };
  }, [completedUnpaid, session]);

  const selectVideoFile = (file: File | null) => {
    setFormError(null);
    setUploadProgress(null);
    if (!file) {
      setVideoFile(null);
      return;
    }
    const dot = file.name.lastIndexOf(".");
    const suffix = dot >= 0 ? file.name.slice(dot).toLowerCase() : "";
    if (!(ALLOWED_VIDEO_EXTENSIONS as readonly string[]).includes(suffix)) {
      setVideoFile(null);
      setFormError("Choose an MP4, MOV, or MKV file.");
      return;
    }
    if (file.size === 0) {
      setVideoFile(null);
      setFormError("That file is empty.");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setVideoFile(null);
      setFormError("That file is larger than 500 MB.");
      return;
    }
    setVideoFile(file);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setFormError(null);
    setPollError(null);
    setPaymentError(null);
    setPaymentNotice(null);

    if (sourceMode === "upload") {
      if (!videoFile) {
        setFormError("Choose an MP4, MOV, or MKV file first.");
        return;
      }
      if (videoFile.size > MAX_UPLOAD_BYTES) {
        setFormError("That file is larger than 500 MB.");
        return;
      }
      setSubmitting(true);
      setUploadProgress(0);
      try {
        const created = await createUploadJob(videoFile, setUploadProgress);
        setUploadProgress(100);
        const nextSession = {
          jobId: created.job_id,
          token: created.access_token,
        };
        saveSession(nextSession);
        setJob(created.job);
        setSession(nextSession);
        setInitializing(false);
      } catch (error) {
        setUploadProgress(null);
        setFormError(errorMessage(error));
      } finally {
        setSubmitting(false);
      }
      return;
    }

    const trimmed = videoUrl.trim();
    if (!validYouTubeUrl(trimmed)) {
      setFormError("Paste a valid YouTube watch, Shorts, live, or youtu.be link.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createJob(trimmed);
      const nextSession = {
        jobId: created.job_id,
        token: created.access_token,
      };
      saveSession(nextSession);
      setJob(created.job);
      setSession(nextSession);
      setInitializing(false);
    } catch (error) {
      setFormError(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  const startAnother = () => {
    saveSession(null);
    setSession(null);
    setJob(null);
    setVideoUrl("");
    setSourceMode("youtube");
    setVideoFile(null);
    setUploadProgress(null);
    setFormError(null);
    setPollError(null);
    setPaymentError(null);
    setPaymentNotice(null);
    setInitializing(false);
  };

  const refreshStatus = async () => {
    if (!session || refreshing) return;
    setRefreshing(true);
    try {
      const current = await getJob(session.jobId, session.token);
      setJob((previous) => {
        if (previous?.payment.paid && !current.payment.paid) {
          return previous;
        }
        return current;
      });
      setPaymentError(null);
      setPollError(null);
    } catch (error) {
      setPaymentError(errorMessage(error));
    } finally {
      setRefreshing(false);
    }
  };

  const handleUnlock = async () => {
    if (!session || !job || paying) return;
    const activeJob = job;
    const activeSession = session;
    setPaying(true);
    setPaymentError(null);
    setPaymentNotice("Creating your secure Razorpay order...");

    try {
      const order = await createRazorpayOrder(activeJob.job_id, activeSession.token);
      setPaymentNotice("Opening Razorpay Checkout...");
      await loadRazorpayCheckout();
      if (!window.Razorpay) {
        throw new Error("Razorpay Checkout failed to load.");
      }

      const checkoutOptions: RazorpayCheckoutOptions = {
        key: order.key_id,
        amount: order.amount,
        currency: order.currency,
        name: order.name,
        description: order.description,
        order_id: order.order_id,
        theme: { color: order.theme_color },
        handler: (response: RazorpayPaymentSuccess) => {
          setPaymentNotice("Payment received. Verifying...");
          void (async () => {
            try {
              const updated = await verifyRazorpayPayment({
                jobId: activeJob.job_id,
                token: activeSession.token,
                razorpayOrderId: response.razorpay_order_id,
                razorpayPaymentId: response.razorpay_payment_id,
                razorpaySignature: response.razorpay_signature,
              });
              setJob(updated);
              setPaymentError(null);
              setPaymentNotice(null);
            } catch (error) {
              setPaymentError(
                `${errorMessage(error)} If money was deducted, refresh the payment status.`,
              );
              setPaymentNotice(null);
            } finally {
              setPaying(false);
            }
          })();
        },
        modal: {
          ondismiss: () => {
            setPaying(false);
            setPaymentNotice(null);
          },
        },
      };

      const checkout: RazorpayCheckoutInstance = new window.Razorpay(
        checkoutOptions,
      );
      checkout.on("payment.failed", (response: RazorpayPaymentFailure) => {
        setPaymentError(
          response.error?.description ||
            "Razorpay could not complete the payment. Please try again.",
        );
        setPaymentNotice(null);
        setPaying(false);
      });
      checkout.open();
    } catch (error) {
      setPaymentError(errorMessage(error));
      setPaymentNotice(null);
      setPaying(false);
    }
  };

  const isWorking =
    job?.status === "queued" || job?.status === "processing";
  const isCompleted = job?.status === "completed";
  const isFailed = job?.status === "failed";

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#06070a] text-[#f5f5ef]">
      <div
        aria-hidden="true"
        className="hero-atmosphere pointer-events-none fixed inset-0"
      />
      <div
        aria-hidden="true"
        className="hero-grid pointer-events-none absolute inset-x-0 top-0 h-[640px]"
      />

      <header className="relative z-20 mx-auto flex h-20 max-w-6xl items-center justify-between px-5 sm:px-8">
        <Link className="group flex items-center gap-2.5" href="/">
          <LogoMark />
          <span className="text-[15px] font-semibold tracking-[-0.02em]">
            ClipForge <span className="text-[#ccff55]">AI</span>
          </span>
        </Link>
        <div className="flex items-center gap-4">
          <Link
            className="text-[11px] font-medium text-white/35 transition-colors hover:text-white"
            href="/"
          >
            Home
          </Link>
          <a
            className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3.5 py-2 text-[10px] font-semibold text-white/50 transition-colors hover:border-white/20 hover:text-white"
            href={apiDocsUrl()}
            rel="noreferrer"
            target="_blank"
          >
            API
            <span aria-hidden="true" className="text-[9px]">↗</span>
          </a>
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-6xl px-5 pb-24 pt-10 sm:px-8 sm:pt-16">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#ccff55]/15 bg-[#ccff55]/[0.05] px-3 py-1.5">
            <span className="size-1.5 rounded-full bg-[#ccff55]" />
            <span className="text-[9px] font-bold uppercase tracking-[0.2em] text-[#ccff55]/80">
              ClipForge Studio
            </span>
          </div>
          <h1 className="mt-6 text-balance text-[2.85rem] font-semibold leading-[0.96] tracking-[-0.06em] sm:text-6xl">
            One video.
            <span className="block text-white/35">Three scroll-stoppers.</span>
          </h1>
          <p className="mt-5 max-w-xl text-pretty text-[14px] leading-7 text-white/40">
            Paste a YouTube URL or upload a video file. We&apos;ll find three
            strong moments, reframe them for 9:16, and caption every word.
            Preview free, then unlock clean HD downloads for{" "}
            {job?.payment.amount_display || "₹49"}.
          </p>
        </div>

        <div className="mt-10 sm:mt-12">
          {initializing && !job && (
            <div className="flex min-h-64 items-center justify-center rounded-[2rem] border border-white/[0.08] bg-white/[0.02]">
              <div className="flex items-center gap-3 text-[12px] text-white/35">
                <Spinner className="size-4 text-[#ccff55]" />
                Restoring your studio session...
              </div>
            </div>
          )}

          {!initializing && !session && !job && (
            <form
              className="overflow-hidden rounded-[2rem] border border-white/[0.09] bg-[#0b0d12]/90 shadow-[0_30px_90px_-40px_rgba(0,0,0,0.95)]"
              onSubmit={handleSubmit}
            >
              <div className="relative p-5 sm:p-8">
                <div
                  aria-hidden="true"
                  className="absolute right-0 top-0 h-48 w-48 rounded-full bg-[#ccff55]/[0.055] blur-[60px]"
                />
                <div
                  aria-label="Video source"
                  className="relative inline-flex w-full rounded-xl border border-white/[0.08] bg-black/25 p-1 sm:w-auto"
                  role="tablist"
                >
                  <button
                    aria-selected={sourceMode === "youtube"}
                    className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-[11px] font-semibold transition-colors sm:flex-none ${
                      sourceMode === "youtube"
                        ? "bg-[#ccff55] text-[#0a0c05] shadow-[0_6px_20px_-10px_rgba(204,255,85,0.7)]"
                        : "text-white/40 hover:text-white/70"
                    }`}
                    onClick={() => {
                      setSourceMode("youtube");
                      setFormError(null);
                      setUploadProgress(null);
                    }}
                    role="tab"
                    type="button"
                  >
                    <YouTubeIcon className="size-3.5" />
                    Paste YouTube Link
                  </button>
                  <button
                    aria-selected={sourceMode === "upload"}
                    className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-[11px] font-semibold transition-colors sm:flex-none ${
                      sourceMode === "upload"
                        ? "bg-[#ccff55] text-[#0a0c05] shadow-[0_6px_20px_-10px_rgba(204,255,85,0.7)]"
                        : "text-white/40 hover:text-white/70"
                    }`}
                    onClick={() => {
                      setSourceMode("upload");
                      setFormError(null);
                      setUploadProgress(null);
                    }}
                    role="tab"
                    type="button"
                  >
                    <UploadIcon className="size-3.5" />
                    Upload Video File (MP4)
                  </button>
                </div>

                <div className="relative mt-5 flex flex-wrap items-center justify-between gap-3">
                  <label
                    className="text-[10px] font-bold uppercase tracking-[0.18em] text-white/40"
                    htmlFor={sourceMode === "youtube" ? "youtube-url" : "video-file"}
                  >
                    {sourceMode === "youtube" ? "YouTube video URL" : "Video file"}
                  </label>
                  <div className="flex items-center gap-3 text-[9px] text-white/25">
                    <span className="flex items-center gap-1.5">
                      <CheckCircle className="size-3 text-[#ccff55]/70" />
                      Free preview
                    </span>
                    <span className="flex items-center gap-1.5">
                      <LockIcon className="size-3 text-[#ccff55]/70" />
                      ₹49 to unlock
                    </span>
                  </div>
                </div>

                <div className="relative mt-3 flex flex-col gap-2.5 sm:flex-row">
                  {sourceMode === "youtube" ? (
                    <div className="relative flex-1">
                      <YouTubeIcon className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-red-400/75" />
                      <input
                        autoComplete="url"
                        className="h-14 w-full rounded-2xl border border-white/[0.09] bg-black/25 pl-11 pr-4 text-[13px] text-white outline-none transition placeholder:text-white/20 focus:border-[#ccff55]/40 focus:ring-4 focus:ring-[#ccff55]/[0.06]"
                        id="youtube-url"
                        inputMode="url"
                        onChange={(event) => {
                          setVideoUrl(event.target.value);
                          if (formError) setFormError(null);
                        }}
                        placeholder="https://www.youtube.com/watch?v=..."
                        required
                        spellCheck={false}
                        type="url"
                        value={videoUrl}
                      />
                    </div>
                  ) : (
                    <div className="flex-1">
                      <label
                        className="flex min-h-14 w-full cursor-pointer items-center gap-3 rounded-2xl border border-dashed border-white/[0.14] bg-black/25 px-4 py-2.5 text-left transition-colors hover:border-[#ccff55]/40 hover:bg-[#ccff55]/[0.03]"
                        htmlFor="video-file"
                        onDragOver={(event) => event.preventDefault()}
                        onDrop={(event) => {
                          event.preventDefault();
                          selectVideoFile(event.dataTransfer.files?.[0] ?? null);
                        }}
                      >
                        <input
                          accept=".mp4,.mov,.mkv,video/mp4,video/quicktime,video/x-matroska"
                          className="sr-only"
                          id="video-file"
                          onChange={(event) => {
                            selectVideoFile(event.target.files?.[0] ?? null);
                            event.target.value = "";
                          }}
                          type="file"
                        />
                        <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-[#ccff55]/10 text-[#ccff55]">
                          <UploadIcon className="size-4" />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[12px] font-semibold text-white/75">
                            {videoFile
                              ? videoFile.name
                              : "Choose an MP4, MOV, or MKV file"}
                          </span>
                          <span className="mt-0.5 block text-[10px] text-white/30">
                            {videoFile
                              ? `${formatFileSize(videoFile.size)} · click to choose another`
                              : "Up to 500 MB · drag and drop or click to browse"}
                          </span>
                        </span>
                        {videoFile && (
                          <CheckCircle className="size-4 shrink-0 text-[#ccff55]" />
                        )}
                      </label>
                    </div>
                  )}
                  <button
                    className="group flex h-14 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-2xl bg-[#ccff55] px-6 text-[12px] font-bold text-[#0a0c05] shadow-[0_12px_36px_-14px_rgba(204,255,85,0.8)] transition-transform hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 sm:min-w-[210px]"
                    disabled={
                      submitting || (sourceMode === "upload" && !videoFile)
                    }
                    type="submit"
                  >
                    {submitting ? (
                      <>
                        <Spinner className="size-4" />
                        {sourceMode === "upload"
                          ? uploadProgress !== null && uploadProgress < 100
                            ? `Uploading ${uploadProgress}%`
                            : "Preparing..."
                          : "Queueing..."}
                      </>
                    ) : (
                      <>
                        {sourceMode === "upload"
                          ? "Upload & Forge 3 Reels"
                          : "Forge 3 Reels"}
                        <ArrowRight className="transition-transform group-hover:translate-x-0.5" />
                      </>
                    )}
                  </button>
                </div>

                {sourceMode === "upload" &&
                  submitting &&
                  uploadProgress !== null && (
                    <div className="relative mt-3">
                      <div className="flex items-center justify-between gap-3 text-[10px] text-white/35">
                        <span className="truncate">
                          {videoFile?.name || "Uploading video"}
                        </span>
                        <span className="tabular-nums">{uploadProgress}%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white/10">
                        <div
                          className="h-full rounded-full bg-[#ccff55] transition-[width] duration-300"
                          style={{ width: `${uploadProgress}%` }}
                        />
                      </div>
                    </div>
                  )}

                {formError && (
                  <p
                    aria-live="polite"
                    className="mt-3 rounded-xl border border-red-300/15 bg-red-300/[0.05] px-3 py-2.5 text-[11px] leading-5 text-red-100/70"
                  >
                    {formError}
                  </p>
                )}

                <div className="relative mt-7 flex flex-col justify-between gap-5 border-t border-white/[0.06] pt-6 sm:flex-row sm:items-center">
                  <p className="max-w-md text-[10px] leading-5 text-white/25">
                    Use a public video you have the rights to use. Long videos
                    can take a few minutes to process.
                  </p>
                  <div className="flex items-center gap-5 text-[9px] font-semibold uppercase tracking-[0.12em] text-white/25">
                    <span className="flex items-center gap-1.5">
                      <span className="size-1 rounded-full bg-[#ccff55]" />
                      No signup
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="size-1 rounded-full bg-[#ccff55]" />
                      Preview free
                    </span>
                  </div>
                </div>
              </div>

              <div className="grid gap-px bg-white/[0.06] sm:grid-cols-3">
                {[
                  ["01", "Analyze", "Whisper word-level transcript"],
                  ["02", "Select", "Three strongest self-contained hooks"],
                  ["03", "Forge", "9:16 crop, captions, watermark"],
                ].map(([number, title, copy]) => (
                  <div
                    className="bg-[#0a0c10] px-5 py-5 sm:px-6"
                    key={number}
                  >
                    <p className="font-mono text-[9px] text-[#ccff55]/50">
                      {number}
                    </p>
                    <p className="mt-2 text-[12px] font-semibold text-white/65">
                      {title}
                    </p>
                    <p className="mt-1 text-[10px] leading-5 text-white/25">
                      {copy}
                    </p>
                  </div>
                ))}
              </div>
            </form>
          )}

          {!initializing && session && !job && (
            <div className="flex min-h-64 flex-col items-center justify-center gap-3 rounded-[2rem] border border-white/[0.08] bg-white/[0.02] px-6 text-center">
              <Spinner className="size-5 text-[#ccff55]" />
              <p className="text-[12px] text-white/35">
                {pollError
                  ? `${pollError} Retrying...`
                  : "Loading your job..."}
              </p>
            </div>
          )}

          {isWorking && job && (
            <ProgressPanel job={job} pollError={pollError} />
          )}

          {isFailed && job && (
            <section className="rounded-[2rem] border border-red-300/10 bg-[#120c0e]/80 p-7 sm:p-10">
              <div className="flex size-11 items-center justify-center rounded-2xl border border-red-300/15 bg-red-300/[0.06] text-red-200/80">
                <span className="text-lg">!</span>
              </div>
              <h2 className="mt-5 text-2xl font-semibold tracking-[-0.03em]">
                This one didn&apos;t make it through.
              </h2>
              <p className="mt-3 max-w-xl text-[13px] leading-6 text-white/40">
                {job.error || job.message}
              </p>
              <button
                className="mt-6 inline-flex h-11 items-center gap-2 rounded-full bg-[#ccff55] px-5 text-[11px] font-bold text-[#0a0c05]"
                onClick={startAnother}
                type="button"
              >
                Try another video
                <ArrowRight />
              </button>
            </section>
          )}

          {isCompleted && job && (
            <div>
              <section className="relative overflow-hidden rounded-[2rem] border border-white/[0.09] bg-[#0b0d12]/90 p-6 sm:p-8">
                <div
                  aria-hidden="true"
                  className="absolute -right-20 -top-24 size-72 rounded-full bg-[#ccff55]/[0.06] blur-[80px]"
                />
                <div className="relative flex flex-col justify-between gap-5 sm:flex-row sm:items-center">
                  <div className="flex items-start gap-4">
                    <div className="mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-2xl bg-[#ccff55] text-[#0a0c05]">
                      <CheckCircle className="size-5" />
                    </div>
                    <div>
                      <p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#ccff55]/75">
                        Pack complete
                      </p>
                      <h2 className="mt-1 text-2xl font-semibold tracking-[-0.035em] sm:text-3xl">
                        {job.title || "Your three Reels are ready"}
                      </h2>
                      <p className="mt-2 text-[12px] text-white/35">
                        Preview all three below. {job.payment.paid
                          ? "Clean downloads are unlocked."
                          : "Unlock watermark-free HD files for " +
                            job.payment.amount_display +
                            "."}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    {job.payment.paid ? (
                      <span className="rounded-full border border-[#ccff55]/20 bg-[#ccff55]/[0.08] px-3 py-1.5 text-[9px] font-bold uppercase tracking-[0.14em] text-[#ccff55]">
                        Unlocked
                      </span>
                    ) : (
                      <span className="flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[9px] font-semibold uppercase tracking-[0.12em] text-white/35">
                        <LockIcon className="size-3" />
                        Watermarked
                      </span>
                    )}
                    <button
                      className="h-9 rounded-full border border-white/10 bg-white/[0.03] px-4 text-[10px] font-semibold text-white/45 transition-colors hover:border-white/20 hover:text-white"
                      onClick={startAnother}
                      type="button"
                    >
                      New video
                    </button>
                  </div>
                </div>
              </section>

              <div className="mt-5 grid gap-4 md:grid-cols-3">
                {job.clips.map((clip) => (
                  <ClipCard clip={clip} key={clip.index} paid={job.payment.paid} />
                ))}
              </div>

              {!job.payment.paid ? (
                <PaymentPanel
                  job={job}
                  onRefresh={() => {
                    void refreshStatus();
                  }}
                  onUnlock={() => {
                    void handleUnlock();
                  }}
                  paying={paying}
                  paymentConfig={paymentConfig}
                  paymentError={paymentError}
                  paymentNotice={paymentNotice}
                />
              ) : (
                <div className="mt-5 flex flex-col justify-between gap-4 rounded-[1.6rem] border border-[#ccff55]/15 bg-[#10150c] px-5 py-4 sm:flex-row sm:items-center sm:px-6">
                  <div className="flex items-center gap-3">
                    <span className="flex size-9 items-center justify-center rounded-full bg-[#ccff55] text-[#0a0c05]">
                      <DownloadIcon className="size-4" />
                    </span>
                    <div>
                      <p className="text-[12px] font-semibold text-white/80">
                        Payment verified. Clean MP4s unlocked.
                      </p>
                      <p className="mt-0.5 text-[10px] text-white/30">
                        Use the download buttons under each Reel.
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 text-[9px] font-semibold uppercase tracking-[0.12em] text-[#ccff55]/55">
                    <CheckCircle className="size-3" />
                    Watermark removed
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </main>

      <SiteFooter containerClassName="max-w-6xl" />
    </div>
  );
}
