"use client";

import { cn } from "../lib/utils";
import { PRODUCT_SHORT_NAME } from "../brand";

/**
 * The product mark: a simple geometric "nexus" node motif. It is deliberately
 * original — it does not reuse or resemble Oracle Corporation logos, brand
 * assets or trade dress.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      aria-hidden
      className={cn("size-7 shrink-0 text-primary", className)}
    >
      <circle cx="12" cy="12" r="8.5" />
      <circle cx="12" cy="12" r="3" fill="currentColor" stroke="none" />
      <circle cx="12" cy="3.5" r="1.4" fill="currentColor" stroke="none" />
      <circle cx="19.5" cy="15" r="1.4" fill="currentColor" stroke="none" />
      <circle cx="4.5" cy="15" r="1.4" fill="currentColor" stroke="none" />
      <path d="M12 5l-5.5 9M12 5l5.5 9" opacity="0.5" />
    </svg>
  );
}

/**
 * Text-only wordmark. Kept `dir="ltr"` so the Latin brand reads correctly
 * inside Persian RTL layouts.
 */
export function BrandWordmark({ className }: { className?: string }) {
  return (
    <span dir="ltr" className={cn("whitespace-nowrap", className)}>
      <span className="font-light">ORACLE&nbsp;</span>
      <span className="font-bold">NEXUS</span>
    </span>
  );
}

export interface BrandProps {
  /** full = mark + "ORACLE NEXUS"; compact = mark + "NEXUS" */
  variant?: "full" | "compact";
  className?: string;
}

/**
 * Reusable product brand. Full wordmark emphasizes NEXUS while preserving the
 * Latin order in RTL. Reduced motion needs no special handling: the brand is
 * static. Use `BrandMark`/`BrandWordmark` separately for the collapsible rail.
 */
export function Brand({ variant = "full", className }: BrandProps) {
  if (variant === "compact") {
    return (
      <span dir="ltr" className={cn("inline-flex items-center gap-2", className)}>
        <BrandMark className="size-6" />
        <span className="whitespace-nowrap font-bold">{PRODUCT_SHORT_NAME}</span>
      </span>
    );
  }
  return (
    <span dir="ltr" className={cn("inline-flex items-center gap-2", className)}>
      <BrandMark />
      <BrandWordmark />
    </span>
  );
}
