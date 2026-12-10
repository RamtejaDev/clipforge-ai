export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

export const MAX_UPLOAD_BYTES = 500 * 1024 * 1024;
export const ALLOWED_VIDEO_EXTENSIONS = [".mp4", ".mov", ".mkv"] as const;

export type JobStatusValue = "queued" | "processing" | "completed" | "failed";

export interface JobClip {
  index: number;
  title: string;
  hook: string;
  hook_headline: string;
  duration: number;
  virality_score: number;
  preview_url: string;
  poster_url: string | null;
  download_url: string | null;
}

export interface JobPayment {
  status: "unpaid" | "paid";
  paid: boolean;
  amount_paise: number;
  amount_display: string;
  currency: string;
}

export interface JobStatus {
  job_id: string;
  status: JobStatusValue;
  stage: string;
  progress: number;
  message: string;
  error: string | null;
  title: string | null;
  youtube_url: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  clips: JobClip[];
  preview_watermarked: boolean;
  downloads_unlocked: boolean;
  payment: JobPayment;
}

export interface CreatedJob {
  job_id: string;
  access_token: string;
  job: JobStatus;
}

export interface PaymentConfig {
  provider: "razorpay";
  enabled: boolean;
  key_id: string | null;
  amount_paise: number;
  amount_display: string;
  currency: string;
}

export interface RazorpayOrder {
  provider: "razorpay";
  job_id: string;
  key_id: string;
  order_id: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  theme_color: string;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type ErrorPayload = {
  detail?: string | Array<{ msg?: string }>;
};

async function parseApiError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as ErrorPayload;
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
    if (Array.isArray(payload.detail)) {
      return payload.detail
        .map((item) => item.msg)
        .filter(Boolean)
        .join(" ");
    }
  } catch {
    // Fall back to a generic status message below.
  }
  if (response.status === 429) {
    return "Too many requests. Wait a moment and try again.";
  }
  if (response.status >= 500) {
    return "The ClipForge server hit an error. Please try again.";
  }
  return `Request failed (${response.status}).`;
}

async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("X-Job-Token", token);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "Could not reach the ClipForge API. Make sure the backend is running.",
      0,
    );
  }

  if (!response.ok) {
    throw new ApiError(await parseApiError(response), response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function createJob(youtubeUrl: string): Promise<CreatedJob> {
  return apiFetch<CreatedJob>("/api/jobs", {
    method: "POST",
    body: JSON.stringify({ youtube_url: youtubeUrl }),
  });
}

function uploadErrorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg?: unknown }).msg ?? "")
            : "",
        )
        .filter(Boolean);
      if (messages.length) return messages.join(" ");
    }
  }
  if (status === 413) return "The video must be 500 MB or smaller.";
  if (status === 415) return "Upload an MP4, MOV, or MKV file.";
  if (status >= 500) return "The upload failed on the server. Please try again.";
  return `Upload failed (${status}).`;
}

export function createUploadJob(
  file: File,
  onProgress?: (percent: number) => void,
): Promise<CreatedJob> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("file", file);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/jobs/upload`);
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || !onProgress) return;
      const percent = Math.round((event.loaded / event.total) * 100);
      try {
        onProgress(Math.max(0, Math.min(100, percent)));
      } catch {
        // Progress UI errors should never abort an upload.
      }
    };
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        body = null;
      }
      if (
        xhr.status >= 200 &&
        xhr.status < 300 &&
        body &&
        typeof body === "object" &&
        "job_id" in body
      ) {
        resolve(body as CreatedJob);
        return;
      }
      reject(new ApiError(uploadErrorMessage(body, xhr.status), xhr.status));
    };
    xhr.onerror = () => {
      reject(
        new ApiError(
          "Could not upload the video. Check your connection and try again.",
          0,
        ),
      );
    };
    xhr.onabort = () => reject(new ApiError("The upload was cancelled.", 0));
    xhr.send(form);
  });
}

export async function getJob(
  jobId: string,
  token: string,
): Promise<JobStatus> {
  return apiFetch<JobStatus>(
    `/api/jobs/${encodeURIComponent(jobId)}`,
    { method: "GET" },
    token,
  );
}

export async function getPaymentConfig(): Promise<PaymentConfig> {
  return apiFetch<PaymentConfig>("/api/payments/config", { method: "GET" });
}

export async function createRazorpayOrder(
  jobId: string,
  token: string,
): Promise<RazorpayOrder> {
  return apiFetch<RazorpayOrder>(
    "/api/payments/razorpay/order",
    {
      method: "POST",
      body: JSON.stringify({ job_id: jobId }),
    },
    token,
  );
}

export interface VerifyPaymentInput {
  jobId: string;
  token: string;
  razorpayOrderId: string;
  razorpayPaymentId: string;
  razorpaySignature: string;
}

export async function verifyRazorpayPayment({
  jobId,
  token,
  razorpayOrderId,
  razorpayPaymentId,
  razorpaySignature,
}: VerifyPaymentInput): Promise<JobStatus> {
  return apiFetch<JobStatus>(
    "/api/payments/razorpay/verify",
    {
      method: "POST",
      body: JSON.stringify({
        job_id: jobId,
        razorpay_order_id: razorpayOrderId,
        razorpay_payment_id: razorpayPaymentId,
        razorpay_signature: razorpaySignature,
      }),
    },
    token,
  );
}

export function mediaUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) {
    return path;
  }
  return `${API_BASE_URL}${path}`;
}

export function apiDocsUrl(): string {
  return `${API_BASE_URL}/docs`;
}
