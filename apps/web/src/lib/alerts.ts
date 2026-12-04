import "server-only";

import { sendEmail } from "@/lib/auth/email";
import * as T from "@/lib/auth/templates";
import { logJson } from "@/lib/deploy";

/**
 * Operator alerts from the web service (Phase 11 B4), e.g. Stripe webhook failures: one email to
 * ALERT_EMAIL per issue per hour at most (the web service runs one instance, so an in-memory
 * clock is enough; a restart may send one more). Off when ALERT_EMAIL isn't set. Never throws.
 */
const REPEAT_MS = 60 * 60 * 1000;
const lastSent = new Map<string, number>();

export function shouldSend(
  key: string,
  now: number,
  sent: Map<string, number> = lastSent,
): boolean {
  const last = sent.get(key);
  if (last !== undefined && now - last < REPEAT_MS) return false;
  sent.set(key, now);
  return true;
}

export async function operatorAlert(key: string, subject: string, lines: string[]): Promise<void> {
  const to = process.env.ALERT_EMAIL;
  if (!to || !shouldSend(key, Date.now())) return;
  try {
    await sendEmail(T.operatorAlert(to, subject, lines));
  } catch {
    lastSent.delete(key); // try again on the next occurrence
    logJson("error", "alert email failed", { alert: key });
  }
}
