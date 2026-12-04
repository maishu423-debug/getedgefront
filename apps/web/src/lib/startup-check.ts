import { stripeModeProblem } from "./billing/mode";

/** Node.js only (loaded from src/instrumentation.ts): stop the server when STRIPE_MODE and the
 * Stripe key don't match (Phase 11 B1). One clear log line, never the key itself. */
export function checkStripeModeOrExit(): void {
  const problem = stripeModeProblem(process.env);
  if (!problem) return;
  console.error(
    JSON.stringify({
      ts: new Date().toISOString(),
      level: "ERROR",
      logger: "edgefront.web",
      msg: "refusing to start: Stripe mode and key don't match",
      problem,
    }),
  );
  process.exit(1);
}
