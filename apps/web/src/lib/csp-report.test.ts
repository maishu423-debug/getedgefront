import { describe, expect, it } from "vitest";

import { sanitizeCspReport } from "./csp-report";

describe("CSP reports are logged without personal data", () => {
  it("legacy report-uri body: directive, blocked origin, page path only", () => {
    const v = sanitizeCspReport({
      "csp-report": {
        "document-uri": "https://getedgefront.com/reset-password?token=SECRET123#x",
        referrer: "https://mail.example.com/inbox?u=someone@example.com",
        "effective-directive": "img-src",
        "blocked-uri": "https://tiles.example.org/a/b.png?key=abc",
        disposition: "enforce",
        "script-sample": "alert(1)",
      },
    });
    expect(v).toEqual([{ directive: "img-src", blocked: "https://tiles.example.org", page: "/reset-password", disposition: "enforce" }]);
    expect(JSON.stringify(v)).not.toMatch(/SECRET123|someone@|key=abc|alert/);
  });
  it("Reporting API arrays and keywords", () => {
    const v = sanitizeCspReport([{ type: "csp-violation", body: { effectiveDirective: "script-src-elem", blockedURL: "inline", documentURL: "https://getedgefront.com/?q=1", disposition: "report" } }]);
    expect(v).toEqual([{ directive: "script-src-elem", blocked: "inline", page: "/", disposition: "report" }]);
  });
  it("junk logs nothing", () => {
    expect(sanitizeCspReport("x")).toEqual([]);
    expect(sanitizeCspReport(null)).toEqual([]);
  });
}); // prettier-ignore
