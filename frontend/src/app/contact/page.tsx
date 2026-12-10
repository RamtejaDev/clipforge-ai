import type { Metadata } from "next";
import Link from "next/link";

import { LegalSection, LegalShell } from "@/components/LegalShell";
import { legalConfig } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Contact Us",
  description:
    "Contact ClipForge AI support for help with a video pack, payment, refund, privacy request, or grievance.",
};

const policyLinks = [
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/terms", label: "Terms & Conditions" },
  { href: "/refund", label: "Refund Policy" },
] as const;

export default function ContactPage() {
  return (
    <LegalShell
      title="Contact Us"
      intro="Questions about a video pack, a payment, a refund, or your data? Email us with the details below and we will help."
    >
      <section className="rounded-2xl border border-[#ccff55]/15 bg-[#10150c] p-5 sm:p-6">
        <p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#ccff55]/70">
          Support email
        </p>
        <a
          className="mt-2 inline-block text-xl font-semibold tracking-[-0.03em] text-white transition-colors hover:text-[#ccff55] sm:text-2xl"
          href={`mailto:${legalConfig.supportEmail}`}
        >
          {legalConfig.supportEmail}
        </a>
        <p className="mt-3 text-[12px] leading-6 text-white/40">
          We aim to reply within {legalConfig.responseTime}. Support hours are{" "}
          {legalConfig.supportHours}. Email is our primary support channel; we do
          not currently offer phone support.
        </p>
        <a
          className="mt-5 inline-flex h-10 items-center justify-center rounded-full bg-[#ccff55] px-5 text-[11px] font-bold text-[#0a0c05] transition-transform hover:-translate-y-0.5"
          href={`mailto:${legalConfig.supportEmail}?subject=ClipForge%20AI%20support%20request`}
        >
          Email support
        </a>
      </section>

      <LegalSection title="What to include">
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>
            <strong className="font-semibold text-white/70">For a payment or refund:</strong>{" "}
            the Razorpay payment ID and order ID, the amount, and the date.
          </li>
          <li>
            <strong className="font-semibold text-white/70">For a missing download:</strong>{" "}
            the job link or the YouTube URL you submitted, plus the clip number
            that is not downloading.
          </li>
          <li>
            <strong className="font-semibold text-white/70">For a processing error:</strong>{" "}
            the job link, any error message shown on screen, and the time it
            happened.
          </li>
          <li>
            <strong className="font-semibold text-white/70">For privacy or deletion:</strong>{" "}
            the job link, payment ID if you have one, and the right you want to
            exercise.
          </li>
        </ul>
        <p>
          Never send your full card number, CVV, UPI PIN, passwords, or one-time
          codes. We do not need them and will never ask for them.
        </p>
      </LegalSection>

      <LegalSection title="Business and legal details">
        <p>
          {legalConfig.legalName}
          <br />
          Registered location: {legalConfig.registeredAddress}
          <br />
          Email:{" "}
          <a
            className="text-[#ccff55] underline decoration-[#ccff55]/35 underline-offset-4 transition-colors hover:text-white"
            href={`mailto:${legalConfig.supportEmail}`}
          >
            {legalConfig.supportEmail}
          </a>
        </p>
        <p>
          For grievances, mark your email &quot;Grievance&quot; and include the
          order or job reference. Our Grievance Officer will acknowledge it and
          aim to resolve it within 30 days.
        </p>
      </LegalSection>

      <LegalSection title="Policies">
        <p>Please read the policy that applies to your question:</p>
        <ul className="space-y-2">
          {policyLinks.map((link) => (
            <li key={link.href}>
              <Link
                className="text-[#ccff55] underline decoration-[#ccff55]/35 underline-offset-4 transition-colors hover:text-white"
                href={link.href}
              >
                {link.label}
              </Link>
            </li>
          ))}
        </ul>
      </LegalSection>

      <LegalSection title="Before you email">
        <p>
          If a payment succeeded but the download still looks locked, open the
          Studio and choose &quot;Refresh status&quot;. Razorpay confirms most
          payments within a few seconds. If it is still locked after a few
          minutes, email us with the payment ID and we will fix it.
        </p>
        <p>
          Only submit videos you own or have permission to use. We cannot help
          with downloading or editing content that infringes someone else&apos;s
          rights.
        </p>
      </LegalSection>
    </LegalShell>
  );
}
