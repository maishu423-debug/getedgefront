import type { Metadata } from "next";

import { LegalPage } from "@/components/LegalPage";
import { pageMeta } from "@/lib/site";

export const metadata: Metadata = pageMeta({
  title: "Privacy Policy",
  description: "How EdgeFront collects, uses and shares personal information.",
  path: "/privacy",
});

export default function PrivacyPage() {
  return <LegalPage doc="privacy" />;
}
