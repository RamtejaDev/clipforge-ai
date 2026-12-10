import Link from "next/link";
import type { ReactNode } from "react";

import { LogoMark } from "@/components/LogoMark";
import { SiteFooter } from "@/components/SiteFooter";
import { legalConfig } from "@/lib/legal";

export function LegalShell({
  title,
  intro,
  children,
}: {
  title: string;
  intro: string;
  children: ReactNode;
}) {
  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#06070a] text-[#f5f5ef]">
      <div
        aria-hidden="true"
        className="hero-atmosphere pointer-events-none fixed inset-0"
      />
      <div
        aria-hidden="true"
        className="hero-grid pointer-events-none absolute inset-x-0 top-0 h-[520px]"
      />

      <header className="relative z-20 mx-auto flex h-20 max-w-5xl items-center justify-between px-5 sm:px-8">
        <Link className="group flex items-center gap-2.5" href="/">
          <LogoMark />
          <span className="text-[15px] font-semibold tracking-[-0.02em]">
            ClipForge <span className="text-[#ccff55]">AI</span>
          </span>
        </Link>

        <div className="flex items-center gap-4">
          <Link
            className="hidden text-[12px] font-medium text-white/45 transition-colors hover:text-white sm:block"
            href="/contact"
          >
            Contact
          </Link>
          <Link
            className="inline-flex h-9 items-center rounded-full bg-[#ccff55] px-4 text-[11px] font-bold text-[#0a0c05] transition-transform hover:-translate-y-0.5"
            href="/studio"
          >
            Open studio
          </Link>
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-3xl px-5 pb-24 pt-8 sm:px-8 sm:pt-14">
        <div className="rounded-[2rem] border border-white/[0.08] bg-white/[0.02] p-6 sm:p-10 lg:p-12">
          <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[#ccff55]">
            Legal
          </p>
          <h1 className="mt-4 text-balance text-4xl font-semibold leading-[1.02] tracking-[-0.045em] sm:text-5xl">
            {title}
          </h1>
          <p className="mt-5 max-w-2xl text-pretty text-[14px] leading-7 text-white/45">
            {intro}
          </p>
          <p className="mt-5 border-t border-white/[0.07] pt-4 text-[10px] uppercase tracking-[0.12em] text-white/25">
            Last updated {legalConfig.lastUpdated} · {legalConfig.legalName}
          </p>

          <div className="mt-10 space-y-10">{children}</div>
        </div>

        <p className="mt-6 text-center text-[10px] leading-5 text-white/25">
          Questions about this policy? Email{" "}
          <a
            className="text-white/45 underline underline-offset-4 transition-colors hover:text-white"
            href={`mailto:${legalConfig.supportEmail}`}
          >
            {legalConfig.supportEmail}
          </a>
          .
        </p>
      </main>

      <SiteFooter containerClassName="max-w-5xl" />
    </div>
  );
}

export function LegalSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section>
      <h2 className="text-[17px] font-semibold tracking-[-0.02em] text-white/90">
        {title}
      </h2>
      <div className="mt-3 space-y-3 text-[13px] leading-7 text-white/50">
        {children}
      </div>
    </section>
  );
}
