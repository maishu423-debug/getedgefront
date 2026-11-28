import type { Metadata } from "next";

import { LegalPage } from "@/components/LegalPage";
import { pageMeta } from "@/lib/site";

export const metadata: Metadata = pageMeta({
  title: "Terms of Service",
  description:
    "EdgeFront Terms of Service: the Service, Premium subscription, free trial and automatic renewal.",
  path: "/terms",
});

export default function TermsPage() {
  return <LegalPage doc="terms" />;
}
