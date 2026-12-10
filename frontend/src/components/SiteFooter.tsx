import Link from "next/link";

import { LogoMark } from "@/components/LogoMark";
import { apiDocsUrl } from "@/lib/api";
import { legalConfig, legalLinks } from "@/lib/legal";

export function SiteFooter({
  containerClassName = "max-w-7xl",
}: {
  containerClassName?: string;
}) {
  return (
    <footer
      className={`relative z-10 mx-auto flex w-full flex-col gap-5 border-t border-white/[0.08] px-5 py-8 text-[10px] text-white/25 sm:px-8 lg:px-10 ${containerClassName}`}
    >
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2">
          <LogoMark className="size-7 rounded-[9px]" />
          <span className="font-medium text-white/35">
            {legalConfig.brandName} · 2026
          </span>
        </div>
        <p>Only process video you have the rights to use.</p>
      </div>

      <nav
        aria-label="Legal and support"
        className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-white/[0.06] pt-4"
      >
        {legalLinks.map((link) => (
          <Link
            className="transition-colors hover:text-white/60"
            href={link.href}
            key={link.href}
          >
            {link.label}
          </Link>
        ))}
        <a
          className="transition-colors hover:text-white/60"
          href={apiDocsUrl()}
          rel="noreferrer"
          target="_blank"
        >
          API docs
        </a>
        <a
          className="ml-auto transition-colors hover:text-white/60"
          href={`mailto:${legalConfig.supportEmail}`}
        >
          {legalConfig.supportEmail}
        </a>
      </nav>
    </footer>
  );
}
