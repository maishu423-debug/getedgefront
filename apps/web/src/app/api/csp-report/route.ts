import { sanitizeCspReport } from "@/lib/csp-report";
import { logJson } from "@/lib/deploy";

/** CSP violation reports: one JSON log line per violation, without personal data (see
 * lib/csp-report.ts), nothing stored. Kept when the CSP is enforced (Phase 11 B3). */
export async function POST(req: Request) {
  const text = (await req.text()).slice(0, 8000);
  let body: unknown = null;
  try {
    body = JSON.parse(text);
  } catch {
    // not JSON: nothing worth logging
  }
  for (const v of sanitizeCspReport(body)) logJson("warn", "csp violation", { ...v });
  return new Response(null, { status: 204 });
}
