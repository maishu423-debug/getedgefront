/**
 * Who may start Checkout (v2 Phase 8, owner decision 2026-11-27; Phase 11). With STRIPE_MODE=live
 * everyone may subscribe. In test mode (local, CI, and the rollback state) only emails in
 * BILLING_TEST_ALLOWLIST may; everyone else sees "Subscriptions aren't available right now".
 * Entries are comma- or space-separated: a full address (owner@example.com) or a whole domain
 * (@example.com). An empty list allows nobody. Pure, so it is unit-tested.
 */
import { stripeMode } from "./mode";

export function parseAllowlist(raw: string | undefined): string[] {
  return (raw ?? "")
    .split(/[\s,]+/)
    .map((e) => e.trim().toLowerCase())
    .filter(Boolean);
}

export function checkoutAllowed(
  email: string,
  env: Record<string, string | undefined> = process.env,
): boolean {
  if (stripeMode(env) === "live") return true; // live mode: everyone (Phase 11)
  const address = email.trim().toLowerCase();
  const domain = address.slice(address.lastIndexOf("@"));
  return parseAllowlist(env.BILLING_TEST_ALLOWLIST).some((entry) =>
    entry.startsWith("@") ? entry === domain : entry === address,
  );
}

/** True while checkout is limited to the allowlist (anonymous visitors can't start it). */
export function testModeGate(env: Record<string, string | undefined> = process.env): boolean {
  return Boolean(env.STRIPE_SECRET_KEY) && stripeMode(env) === "test";
}
