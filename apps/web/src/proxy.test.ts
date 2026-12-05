import { describe, expect, it } from "vitest";

import { authErrorMessage } from "@/components/auth/SignInForm";

import { canonicalRedirect, stationRoute } from "./proxy";

describe("one host (Google sign-in state cookie lives on the host the flow starts on)", () => {
  const site = "https://getedgefront.com";
  it("www → the canonical host", () => {
    expect(canonicalRedirect("www.getedgefront.com", site)).toBe("https://getedgefront.com");
    expect(canonicalRedirect("WWW.getedgefront.com:443", site)).toBe("https://getedgefront.com");
  });
  it("everything else is left alone", () => {
    expect(canonicalRedirect("getedgefront.com", site)).toBeNull();
    expect(canonicalRedirect("edgefront-web.up.railway.app", site)).toBeNull();
    expect(canonicalRedirect("www.example.com", site)).toBeNull();
    expect(canonicalRedirect("www.localhost:3000", "http://localhost:3000")).toBeNull(); // dev
    expect(canonicalRedirect(null, site)).toBeNull();
    expect(canonicalRedirect("www.getedgefront.com", undefined)).toBeNull();
  });
});

describe("Google callback errors: plain words and a short code, never a technical page", () => {
  it("callback codes", () => {
    expect(authErrorMessage("state_mismatch")).toBe(
      "Sign-in didn't complete, please try again. (Error code: state_mismatch)",
    );
    expect(authErrorMessage("please_restart_the_process")).toMatch(/^Sign-in didn't complete/);
  });
  it("account_not_linked keeps its own explanation; odd input never echoes back", () => {
    expect(authErrorMessage("account_not_linked")).toMatch(/already an EdgeFront account/);
    expect(authErrorMessage("<script>alert(1)</script>")).toBe(
      "Something went wrong. Please try again.",
    );
  });
});

describe("station URLs: 404 or redirect before rendering (owner A4; Climate page v3 Phase 13)", () => {
  const known = new Set(["KDFW", "KNYC"]);
  it("the station page and its Climate page", () => {
    expect(stationRoute("/station/KDFW", known)).toEqual({ kind: "pass" });
    expect(stationRoute("/station/KDFW/climate", known)).toEqual({ kind: "pass" });
    expect(stationRoute("/station/KZZZ", known)).toEqual({ kind: "not-found" });
    expect(stationRoute("/station/KZZZ/climate", known)).toEqual({ kind: "not-found" });
    expect(stationRoute("/station/kdfw/climate", known)).toEqual({ kind: "redirect", to: "/station/KDFW/climate" }); // prettier-ignore
    expect(stationRoute("/station/kdfw/", known)).toEqual({
      kind: "redirect",
      to: "/station/KDFW",
    });
    expect(stationRoute("/station/%E0%A4%A", known)).toEqual({ kind: "not-found" }); // bad escape
  });
  it("other paths are left alone", () => {
    expect(stationRoute("/station/KDFW/opengraph-image", known)).toEqual({ kind: "pass" });
    expect(stationRoute("/stations", known)).toEqual({ kind: "pass" });
  });
});
