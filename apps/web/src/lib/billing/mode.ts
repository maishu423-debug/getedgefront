/**
 * Stripe mode guard (Phase 11 B1). STRIPE_MODE says which kind of key the server must have:
 *   STRIPE_MODE=test (the default when unset) → only sk_test_/rk_test_ keys
 *   STRIPE_MODE=live                          → only sk_live_/rk_live_ keys
 * A mismatch stops the web server at startup (src/instrumentation.ts) with one clear log line, so a
 * wrong Railway variable can never take real payments by accident or show test checkout to the
 * public: Railway keeps the previous deployment running when the new one fails its healthcheck.
 * Pure (no server imports), so it is unit-tested and usable from the startup hook.
 */

export type StripeMode = "test" | "live";
type Env = Record<string, string | undefined>;

export function stripeMode(env: Env = process.env): StripeMode {
  return env.STRIPE_MODE === "live" ? "live" : "test";
}

export function keyMode(secretKey: string): StripeMode | null {
  if (/^(sk|rk)_live_/.test(secretKey)) return "live";
  if (/^(sk|rk)_test_/.test(secretKey)) return "test";
  return null;
}

/** null when the configuration is consistent (or billing isn't configured), else the reason. */
export function stripeModeProblem(env: Env = process.env): string | null {
  const raw = env.STRIPE_MODE;
  if (raw !== undefined && raw !== "" && raw !== "test" && raw !== "live") {
    return `STRIPE_MODE must be "test" or "live" (got "${raw.slice(0, 20)}")`;
  }
  const key = env.STRIPE_SECRET_KEY ?? "";
  if (!key) return null; // billing off: nothing to check
  const k = keyMode(key);
  const mode = stripeMode(env);
  if (!k) return "STRIPE_SECRET_KEY is not a Stripe secret (sk_) or restricted (rk_) key";
  if (k !== mode) {
    return `STRIPE_MODE=${mode}${raw ? "" : " (default)"} but STRIPE_SECRET_KEY is a ${k}-mode key`;
  }
  return null;
}
