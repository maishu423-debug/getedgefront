import type { Metadata } from "next";

import { LegalPage } from "@/components/LegalPage";
import { pageMeta } from "@/lib/site";

export const metadata: Metadata = pageMeta({
  title: "Refund & Cancellation Policy",
  description: "EdgeFront Premium: free trial, cancelling online at any time, and refunds.",
  path: "/refund",
});

export default function RefundPage() {
  return <LegalPage doc="refund" />;
}
