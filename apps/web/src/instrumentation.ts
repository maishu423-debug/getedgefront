/**
 * Runs once when the web server starts (Next.js instrumentation hook).
 * Phase 11 B1: refuse to start when STRIPE_MODE and the Stripe key don't match. Railway then
 * keeps serving the previous deployment (its healthcheck never passes), so a wrong variable can't
 * take real payments by accident or put test checkout in front of the public.
 */
export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const { checkStripeModeOrExit } = await import("./lib/startup-check");
    checkStripeModeOrExit();
  }
}
