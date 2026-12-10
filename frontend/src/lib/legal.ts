/**
 * Central place for every legal / contact detail shown on the public site.
 *
 * Razorpay KYC reviewers look for a real business identity, a working contact
 * email, pricing, and complete policies. Replace these values if the business
 * name, support address, or registered location changes.
 */
export const legalConfig = {
  brandName: "ClipForge AI",
  legalName: "ClipForge AI",
  supportEmail: "seetaramateja568@gmail.com",
  /** Displayed as the registered location until a full street address is added. */
  registeredAddress: "India",
  jurisdiction: "India",
  lastUpdated: "10 December 2026",
  price: "₹49",
  supportHours: "Monday–Friday, 10:00–18:00 IST",
  responseTime: "2 business days",
} as const;

export const legalLinks = [
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/terms", label: "Terms & Conditions" },
  { href: "/refund", label: "Refund Policy" },
  { href: "/contact", label: "Contact Us" },
] as const;

export const legalLinkClass =
  "text-[#ccff55] underline decoration-[#ccff55]/35 underline-offset-4 transition-colors hover:text-white";
