"use client";

import { useBilling } from "@/lib/billing/client";

import { LockIcon } from "../LockIcon";

/**
 * The PRO pill on "Map", header and mobile menu (v2 Phase 8 B5, unlocked state v2-polish):
 * - Premium (trialing, active, past_due, cancelled until the period ends: tier "premium"): an
 *   open lock in the accent colour, so members see the map is theirs.
 * - Free and signed out: the locked pill (/map shows them the teaser).
 * - While the session loads: the same box, invisible. Both states have the same size, so nothing
 *   shifts and nothing flashes locked → unlocked.
 */
export function ProPill() {
  const { isPending, billing } = useBilling();
  const state = isPending ? "pending" : billing.tier === "premium" ? "unlocked" : "locked";
  const tone =
    state === "unlocked" ? "bg-brand-tint text-brand" : "bg-premium-bg text-premium-text";
  return (
    <span
      aria-hidden={state === "pending" || undefined}
      data-testid="pro-pill"
      data-state={state}
      title={state === "unlocked" ? "Included in your Premium plan" : undefined}
      className={`inline-flex items-center gap-1 rounded-full px-[7px] py-[3px] text-[10px] font-semibold tracking-[.05em] ${tone} ${state === "pending" ? "invisible" : ""}`}
    >
      <LockIcon open={state === "unlocked"} />
      PRO
    </span>
  );
}
