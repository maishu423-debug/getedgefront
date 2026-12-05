import AxeBuilder from "@axe-core/playwright";
import { expect, type APIRequestContext, type Page, test } from "@playwright/test";

import registry from "../src/generated/stations.json" with { type: "json" };

import {
  blockOpenFreeMap,
  isPhone,
  recordRequests,
  setBilling,
  userIn,
  type BillingCase,
} from "./premium-helpers";

// v2 Phase 10: Premium UI, gating, leak tests and the live map. Needs the web server and API on a
// database seeded with `python -m edgefront_core.e2e_seed` (5-minute data with a stale station,
// a QC spike and two stations outside the feed) and DATABASE_URL pointing at it, plus the email
// outbox for sign-up. OpenFreeMap is blocked in every test: the map must work without it.
test.skip(!process.env.E2E_EMAIL_OUTBOX || !process.env.DATABASE_URL, "needs E2E_EMAIL_OUTBOX and DATABASE_URL"); // prettier-ignore

const NOTE = "This station isn't in the 5-minute feed. Values are from the hourly METAR.";
const TOTAL = registry.stations.length;
const IN_FEED = registry.stations.filter((s) => s.fiveMinute !== false).length;

const PREMIUM_ROUTES = [
  "/api/premium/map",
  "/api/premium/stations/KDFW/hf-current",
  "/api/premium/stations/KDFW/hf?hours=6",
  "/api/premium/stations/KDFW/hf?hours=24",
  // v3 Phase 12
  "/api/premium/stations/KDFW/nearby",
  "/api/premium/map/nearby?bbox=-97.6,32.6,-96.6,33.4",
  // v3 Phase 13
  "/api/premium/stations/KDFW/climate",
  "/api/premium/stations/KDFW/climate?range=12m",
  // v3 Phase 14 (data only)
  "/api/premium/stations/KDFW/forecast/ranges",
  "/api/premium/stations/KDFW/forecast/accuracy",
  "/api/premium/stations/KDFW/forecast/rise",
  "/api/premium/stations/KDFW/forecast/evolution",
];

/** Strings that only appear in 5-minute data (never in the free METAR rendering). */
// ("hfmetar" alone is allowed: the public /status block of the status strip is named so.)
const PREMIUM_MARKERS = [
  '"source":"hfmetar"', "hf_latest", "hf_so_far", "5-MIN", "· reading ",
  // v3 Phase 12: nearby values and the upwind notice
  "change_30", "no_recent_reading", "upwind of", "dropped", "nearby-sketch",
]; // prettier-ignore

async function expect403(request: APIRequestContext) {
  for (const r of PREMIUM_ROUTES) {
    const res = await request.get(r);
    expect(res.status(), r).toBe(403);
    expect(res.headers()["cache-control"]).toBe("private, no-store");
    expect(await res.json()).toEqual({ error: "premium_required" });
  }
}

/** The server HTML and the RSC payload of the public pages never contain 5-minute values. */
async function expectNoPremiumInHtml(request: APIRequestContext) {
  for (const path of ["/", "/station/KDFW", "/station/KSEA", "/map"]) {
    for (const headers of [{}, { RSC: "1" }] as Record<string, string>[]) {
      const body = await (await request.get(path, { headers })).text();
      for (const m of PREMIUM_MARKERS) expect(body, `${path} ${JSON.stringify(headers)} has ${m}`).not.toContain(m); // prettier-ignore
    }
  }
}

async function visitPublicPages(page: Page) {
  await page.goto("/station/KDFW");
  await expect(page.getByRole("heading", { name: "Current temperature" })).toBeVisible();
  await page.getByRole("heading", { name: "Observed conditions" }).scrollIntoViewIfNeeded();
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Settlement stations" })).toBeVisible();
  await page.goto("/map");
  await expect(page.getByTestId("map-teaser")).toBeVisible();
  await page.waitForTimeout(1500);
}

async function axe(page: Page, label: string) {
  // Sections below the fold use content-visibility:auto (Phase 6 B1): until scrolled to, they are
  // not laid out and axe would measure their text against whatever lies underneath (the footer).
  await page.addStyleTag({ content: ".below-fold { content-visibility: visible !important; }" });
  const res = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  const bad = res.violations.map((v) => `${v.id}: ${v.nodes.map((n) => `${n.target.join(" ")} ${n.html.slice(0, 120)} ${(n.failureSummary ?? "").slice(0, 160)}`).slice(0, 3).join(" | ")}`); // prettier-ignore
  expect(bad, `axe ${label}`).toEqual([]);
}

test.describe("gating and leaks", () => {
  test("signed out: 403 everywhere, no 5-minute values in HTML/RSC, no Premium or map requests", async ({ page, request }) => {
    await expect403(request);
    await expectNoPremiumInHtml(request);
    const urls = recordRequests(page);
    await visitPublicPages(page);
    expect(urls.filter((u) => u.includes("/api/premium/") || u.includes("openfreemap") || u.includes("/vendor/maplibre"))).toEqual([]);
    await page.goto("/station/KDFW");
    const locked = page.getByRole("button", { name: /5-minute · Premium/ });
    await locked.scrollIntoViewIfNeeded();
    await expect(locked).toHaveAttribute("aria-disabled", "true");
    await expect(page.locator("#chart-teaser")).toContainText("5-minute readings catch peaks and dips between hourly reports.");
    await expect(page.locator("#chart-teaser").getByRole("link", { name: "Start 7-day free trial" })).toHaveAttribute("href", "/signin?mode=signup&next=%2Fpricing");
  }); // prettier-ignore

  for (const state of ["free", "expired"] as BillingCase[]) {
    test(`${state}: 403, no Premium requests, METAR cards and the teaser`, async ({
      page,
    }, info) => {
      await userIn(page, info, state);
      await expect403(page.request);
      await expectNoPremiumInHtml(page.request);
      const urls = recordRequests(page);
      await visitPublicPages(page);
      expect(urls.filter((u) => u.includes("/api/premium/") || u.includes("openfreemap") || u.includes("/vendor/maplibre"))).toEqual([]); // prettier-ignore
      await page.goto("/station/KDFW");
      await expect(page.getByTestId("premium-now")).toHaveCount(0);
      await expect(page.getByText("METAR", { exact: true }).first()).toBeVisible();
      if (!isPhone(page)) {
        await expect(page.getByRole("navigation", { name: "Main" }).getByTestId("pro-pill")).toHaveAttribute("data-state", "locked"); // prettier-ignore
      }
    });
  }

  test("Premium: the same HTML as everyone (values only arrive after load)", async ({
    page,
  }, info) => {
    await userIn(page, info, "trialing");
    await expectNoPremiumInHtml(page.request);
    for (const r of PREMIUM_ROUTES) {
      const res = await page.request.get(r);
      expect(res.status(), r).toBe(200);
      expect(res.headers()["cache-control"]).toBe("private, no-store");
    }
    expect((await page.request.get("/api/premium/stations/KDFW/hf?hours=5")).status()).toBe(400);
    expect((await page.request.get("/api/premium/stations/KZZZ/hf-current")).status()).toBe(400);
  });
});

test.describe("station page, Premium", () => {
  test("5-MIN cards with the B9 lines, METAR comparison, QC exclusion, info button, chart", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/station/KDFW");
    const now = page.getByTestId("premium-now");
    await expect(now).toBeVisible();
    await expect(now.getByText("5-MIN", { exact: true })).toHaveCount(3);
    await expect(now).toContainText("Premium · 5-minute ASOS data via NOAA MADIS · latest");
    await expect(now).toContainText(/°F unrounded · \d+ °C · reading \d+/);
    await expect(now).toContainText(/Observed \d\d:\d\dZ/);
    await expect(now).toContainText(/Hourly METAR at \d\d:\d\dZ: \d+° \(\d+\.\d\d °F\)/);
    // The seed's METARs are at :53, up to the seed time. Early in KDFW's climate day (midnight
    // standard time, UTC-6; 90 min covers the seed running before the tests) there may be none yet,
    // and the card says so; at any other time there must be one.
    const lstMinutes = (new Date().getUTCHours() * 60 + new Date().getUTCMinutes() - 360 + 1440) % 1440; // prettier-ignore
    await expect(now).toContainText(lstMinutes < 90 ? /Highest hourly METAR: (\d+° \(\d+\.\d\d °F\) at|none yet today)/ : /Highest hourly METAR: \d+° \(\d+\.\d\d °F\) at/); // prettier-ignore
    await expect(now).toContainText("1 reading excluded (QC)");
    await expect(now).toContainText(/Updated \d\d:\d\dZ/);
    const info_ = page.getByRole("button", { name: "About 5-minute data" });
    await info_.click();
    await expect(page.getByRole("note")).toContainText("Not official METAR reports and no METAR quality control.");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("note")).toBeHidden();
    await expect(info_).toBeFocused();
    // chart: 5-minute by default, METAR one click away
    await page.getByRole("heading", { name: "Observed conditions" }).scrollIntoViewIfNeeded();
    await expect(page.getByRole("button", { name: "5-minute", exact: true })).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByText(/\d+ five-minute readings in the last 24 h/)).toBeVisible();
    await expect(page.getByText(/; \d+ hourly METAR reports marked/)).toBeVisible();
    await page.getByRole("button", { name: "Hourly METAR", exact: true }).click();
    await expect(page.getByText(/\d+ reports in the last 24 h/)).toBeVisible();
    await expect(page.getByTestId("observed-legend")).toHaveText(/Observed \(5-min\)/, { timeout: 20_000 });
    await axe(page, "station premium");
  }); // prettier-ignore

  test("stale 5-minute data: greyed cards, never METAR numbers inside them", async ({
    page,
  }, info) => {
    await userIn(page, info, "active");
    await page.goto("/station/KSEA");
    const now = page.getByTestId("premium-now");
    await expect(now).toHaveAttribute("data-stale", "true");
    await expect(page.getByText(/5-minute data delayed · last reading .+ ago/)).toBeVisible();
    await expect(now.getByText("5-MIN", { exact: true })).toHaveCount(3);
  });

  test("a station not in the 5-minute feed keeps METAR, with a note, and asks for nothing", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    const urls = recordRequests(page);
    await page.goto("/station/KNYC");
    await expect(page.getByText(NOTE).first()).toBeVisible();
    await expect(page.getByTestId("premium-now")).toHaveCount(0);
    await page.getByRole("heading", { name: "Observed conditions" }).scrollIntoViewIfNeeded();
    await expect(page.locator("#chart-not-in-feed")).toContainText(NOTE);
    await expect(page.getByRole("button", { name: "Hourly METAR", exact: true })).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByRole("button", { name: "5-minute", exact: true })).toHaveAttribute("aria-disabled", "true");
    await page.waitForTimeout(1500);
    // no 5-minute requests (the Nearby section's /nearby call is expected: neighbours report)
    expect(urls.filter((u) => /\/api\/premium\/stations\/KNYC\/hf/.test(u))).toEqual([]);
  }); // prettier-ignore

  test("free users see the same note on the locked tab of KNYC and KBKF (no trial pitch)", async ({ page }) => {
    for (const id of ["KNYC", "KBKF"]) {
      await page.goto(`/station/${id}`);
      await page.getByRole("heading", { name: "Observed conditions" }).scrollIntoViewIfNeeded();
      const tab = page.getByRole("button", { name: /5-minute · Premium/ });
      await expect(tab).toHaveAttribute("aria-disabled", "true");
      await expect(tab).toHaveAccessibleDescription(new RegExp(NOTE.replace(/[.']/g, ".")));
      await expect(page.locator("#chart-teaser")).toHaveCount(0);
    }
    await page.goto("/station/KDFW"); // a station in the feed keeps the teaser
    await page.getByRole("heading", { name: "Observed conditions" }).scrollIntoViewIfNeeded();
    await expect(page.locator("#chart-teaser")).toBeVisible();
  }); // prettier-ignore

  test("coverage copy is counted from the registry, never 'every station'", async ({ page }) => {
    const sentence = `${IN_FEED} of ${TOTAL} stations`;
    for (const path of ["/pricing", "/map", "/sources", "/"]) {
      const html = await (await page.request.get(path)).text();
      expect(html, path).toContain(sentence);
      expect(html, path).not.toMatch(/5-minute[^.<]{0,60}(every settlement station|all 28)/i);
    }
    await page.goto("/pricing");
    await expect(page.getByText(/not in NOAA.s 5-minute feed/)).toBeAttached();
    const meta = await page.locator('meta[name="description"]').getAttribute("content");
    expect(meta).toContain(sentence);
  }); // prettier-ignore

  test("API error: free cards stay, with a retry note", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.route("**/api/premium/stations/*/hf-current", (r) =>
      r.fulfill({ status: 502, body: "{}" }),
    );
    await page.goto("/station/KDFW");
    await expect(page.getByText("Couldn't load Premium data · retrying")).toBeVisible();
    await expect(page.getByRole("heading", { name: "Current temperature" })).toBeVisible();
    await expect(page.getByTestId("premium-now")).toHaveCount(0);
  });

  test("refresh: every interval while visible, paused when hidden, updated in place", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.addInitScript(() => window.localStorage.setItem("ef:poll-ms", "2000"));
    const hits: number[] = [];
    page.on("request", (r) => { if (r.url().includes("/hf-current")) hits.push(Date.now()); });
    await page.goto("/station/KDFW");
    const card = page.getByTestId("premium-now");
    await expect(card).toBeVisible();
    const handle = await card.elementHandle();
    await page.waitForTimeout(5_500);
    expect(hits.length).toBeGreaterThanOrEqual(3); // first load + at least 2 refreshes
    expect(await handle!.evaluate((el) => el.isConnected)).toBe(true); // same element: updated in place
    await page.evaluate(() => {
      Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
      document.dispatchEvent(new Event("visibilitychange"));
    });
    const hidden = hits.length;
    await page.waitForTimeout(6_000);
    expect(hits.length).toBe(hidden);
    await page.evaluate(() => {
      Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await expect.poll(() => hits.length, { timeout: 1_500 }).toBeGreaterThan(hidden); // at once
  }); // prettier-ignore
});

test.describe("billing states", () => {
  test("past_due: Premium plus the banner with the portal button", async ({ page }, info) => {
    await userIn(page, info, "past_due");
    await page.goto("/station/KDFW");
    await expect(page.getByTestId("premium-now")).toBeVisible();
    const banner = page.getByRole("alert").filter({ hasText: "Payment failed. Update your card to keep Premium." });
    await expect(banner).toBeVisible();
    await expect(banner.getByRole("button", { name: "Update card" })).toBeVisible();
    await axe(page, "past_due banner");
  }); // prettier-ignore

  test("cancelled, period not over: Premium plus 'Premium until'", async ({ page }, info) => {
    await userIn(page, info, "canceling");
    await page.goto("/station/KDFW");
    await expect(page.getByTestId("premium-now")).toBeVisible();
    await expect(page.getByTestId("premium-until")).toContainText(/Premium until \w{3} \d+, \d{4}/);
  });

  test("after checkout: 'Activating Premium…' until the mirror says Premium", async ({
    page,
  }, info) => {
    const email = await userIn(page, info, "free");
    await page.goto("/account?checkout=success");
    await expect(page.getByText("Activating Premium…")).toBeVisible();
    await page.waitForTimeout(1_000);
    await expect(page.getByText("Activating Premium…")).toBeVisible(); // nothing granted by the URL
    await setBilling(email, "trialing"); // what the webhook would do
    await expect(page.locator("[data-billing-state]")).toHaveAttribute("data-billing-state", "trialing", { timeout: 15_000 }); // prettier-ignore
  });
});

test.describe("board, Premium", () => {
  test("5-MIN values swapped in; stations outside the feed keep METAR", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/");
    await expect(page.getByTestId("board-5min").first()).toBeVisible();
    await expect(page.getByText(/5-minute ASOS values \(5-MIN\) where available/)).toBeVisible();
    const nyc = page.getByRole("row").filter({ hasText: "KNYC" });
    await expect(nyc.getByText("5-MIN")).toHaveCount(0);
    await axe(page, "home premium");
  });
});

test.describe("live map", () => {
  test("teaser for signed-out visitors, accessible", async ({ page }) => {
    await page.goto("/map");
    await expect(page.getByTestId("map-teaser")).toBeVisible();
    await expect(page.getByRole("link", { name: "Start 7-day free trial" })).toBeVisible();
    await axe(page, "map teaser");
  });

  test("Premium: outline backup when OpenFreeMap is unreachable, markers, list, panel", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await blockOpenFreeMap(page);
    await page.goto("/map");
    await expect(page.getByTestId("map-fallback")).toHaveText("Street map unavailable · showing a simple outline", { timeout: 15_000 });
    await expect(page.getByTestId("map-header")).toContainText("5-minute ASOS data for 26 of 28 settlement stations");
    await expect(page.getByTestId("map-list").getByRole("button")).toHaveCount(28);
    await expect(page.getByText("Outline: U.S. Census Bureau cartographic boundaries (public domain)")).toBeAttached();
    // stale and no-5-minute markers
    await expect(page.getByTestId("marker-KSEA")).toHaveAttribute("data-kind", "stale");
    await expect(page.getByTestId("marker-KSEA")).toHaveAttribute("aria-label", /^\d+: KSEA, .+\(delayed\)$/);
    await expect(page.getByTestId("marker-KNYC")).toHaveAttribute("aria-label", /^\d+ METAR: KNYC, /);
    await expect(page.getByTestId("marker-KNYC")).toHaveAttribute("data-kind", "metar");
    // list → panel and marker in sync
    const row = page.getByTestId("row-KDFW");
    await expect(row).toHaveAccessibleDescription(/^KDFW, .+, now \d+ °F \(\d+\.\d °F unrounded\) at .+, (Kalshi|Polymarket|Robinhood)/);
    await row.click();
    await expect(page.getByTestId("map-panel")).toContainText("KDFW");
    await expect(page.getByTestId("map-panel")).toContainText(/°F unrounded · \d+ °C · reading/);
    await expect(page.getByTestId("marker-KDFW")).toHaveAttribute("aria-pressed", "true");
    await expect(row).toHaveAttribute("aria-pressed", "true");
    // metric tabs change the list title
    await page.getByRole("group", { name: "Show" }).getByRole("button", { name: "High so far" }).click();
    await expect(page.getByRole("heading", { name: /Highest so far/ })).toBeVisible();
    await page.getByRole("group", { name: "Venue" }).getByRole("button", { name: "Kalshi" }).click();
    await expect(page.getByTestId("row-KLGA")).toHaveCount(0);
    await axe(page, "map premium");
  }); // prettier-ignore

  test("keyboard: Tab between markers, Enter opens the panel, Esc returns focus", async ({ page }, info) => {
    test.skip(isPhone(page), "phones start zoomed out with clusters (next test)");
    await userIn(page, info, "trialing");
    await blockOpenFreeMap(page);
    await page.goto("/map");
    const dfw = page.getByTestId("marker-KDFW");
    await expect(dfw).toBeVisible({ timeout: 15_000 });
    await dfw.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("map-panel")).toContainText("KDFW");
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("map-panel")).toHaveCount(0);
    await expect(dfw).toBeFocused();
    await page.keyboard.press("Tab");
    const next = await page.evaluate(() => document.activeElement?.getAttribute("data-testid"));
    expect(next).toMatch(/^marker-K/);
    // the New York stations overlap at this zoom: both stay reachable
    for (const id of ["KNYC", "KLGA"]) {
      await page.getByTestId(`marker-${id}`).click();
      await expect(page.getByTestId("map-panel")).toContainText(id);
    }
  }); // prettier-ignore

  test("phone: clusters expand on tap, the list and panel work", async ({ page }, info) => {
    test.skip(!isPhone(page), "desktop shows every marker at the start zoom");
    await userIn(page, info, "trialing");
    await blockOpenFreeMap(page);
    await page.goto("/map");
    const cluster = page.getByTestId("map-cluster").first();
    await expect(cluster).toBeVisible({ timeout: 15_000 });
    await expect(cluster).toHaveAttribute("aria-label", /^\d+ stations here: K/);
    const before = await page.getByTestId("map-cluster").count();
    await cluster.click();
    await expect.poll(async () => (await page.locator("[data-testid^=marker-]:visible").count()), { timeout: 5_000 }).toBeGreaterThan(1);
    expect(await page.getByTestId("map-cluster").count()).toBeLessThanOrEqual(before + 2);
    await page.getByTestId("row-KATL").click();
    await expect(page.getByTestId("map-panel")).toContainText("KATL");
  }); // prettier-ignore
});

test.describe("5-minute readings table", () => {
  test("Premium: rows newest first, hour dividers, QC chip, conversion tooltip, ranges, no Raw view", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/station/KDFW");
    const sec = page.getByTestId("hf-readings");
    await sec.scrollIntoViewIfNeeded();
    await expect(sec.getByRole("heading", { name: "5-minute readings" })).toBeVisible();
    await expect(sec.getByTestId("hf-latest")).toContainText(/^Latest \d\d:\d\dZ · received \d\d:\d\dZ$/);
    const rows = sec.getByTestId("hf-row");
    await expect.poll(() => rows.count()).toBeGreaterThanOrEqual(20);
    expect(await rows.count()).toBeLessThanOrEqual(25); // 2 hours by default
    await expect(sec.locator("th[scope=rowgroup]").first()).toHaveText(/^\d\dZ · \d{1,2} (AM|PM)$/);
    const chip = sec.locator('[title^="MADIS quality control"]');
    await expect(chip).toHaveCount(1);
    await expect(chip).toHaveAttribute("title", /^MADIS quality control: Q = questioned/);
    const t = rows.first().locator("td").nth(5);
    await expect(t).toHaveAttribute("title", /^Converted from -?\d+ °C → -?\d+\.\d °F, rounds to -?\d+ °F\. The station's own reading was/);
    for (const h of ["Time (UTC)", "Local", "Wind", "Visibility", "Sky", "Temp °F", "Exact °F", "°C", "Dew °F", "Altimeter"]) {
      await expect(sec.getByRole("columnheader", { name: h, exact: true })).toBeVisible();
    }
    await sec.getByRole("button", { name: "Show 6 hours" }).click();
    await expect.poll(() => rows.count()).toBeGreaterThan(60);
    await expect(sec.getByRole("button", { name: "Raw", exact: true })).toHaveCount(0); // owner: no Raw view
    await axe(page, "5-minute table");
  }); // prettier-ignore

  test("stale station: the header says delayed; a gap shows as one muted row", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/station/KSEA");
    const sec = page.getByTestId("hf-readings");
    await sec.scrollIntoViewIfNeeded();
    await expect(sec.getByTestId("hf-latest")).toContainText(/ · delayed$/);
    await page.goto("/station/KBOS");
    const bos = page.getByTestId("hf-readings");
    await bos.scrollIntoViewIfNeeded();
    await bos.getByRole("button", { name: "Show 6 hours" }).click();
    await expect(bos.getByTestId("hf-gap").filter({ hasText: /^No readings \d\d:\d\dZ–\d\d:\d\dZ$/ })).toHaveCount(1);
  }); // prettier-ignore

  test("free and signed out: a locked block with placeholder bars only; KNYC: the note", async ({ page }, info) => {
    await page.goto("/station/KDFW");
    const sec = page.getByTestId("hf-readings");
    await sec.scrollIntoViewIfNeeded();
    await expect(sec.getByTestId("hf-locked")).toBeVisible();
    await expect(sec.getByTestId("hf-locked")).toHaveText(/^Every 5-minute reading for this station, newest firstStart 7-day free trial$/);
    await expect(sec.getByTestId("hf-row")).toHaveCount(0);
    await page.goto("/station/KNYC");
    await page.getByTestId("hf-readings").scrollIntoViewIfNeeded();
    await expect(page.getByTestId("hf-not-in-feed")).toHaveText("This station isn't in the 5-minute feed.");
    await expect(page.getByTestId("hf-locked")).toHaveCount(0);
    await userIn(page, info, "trialing");
    await page.goto("/station/KNYC");
    await expect(page.getByTestId("hf-not-in-feed")).toBeAttached();
    await expect(page.getByTestId("hf-row")).toHaveCount(0);
  }); // prettier-ignore
});

test.describe("Map PRO badge in the header and mobile menu", () => {
  // Premium members see it unlocked (open lock, accent colour); everyone else locked. While the
  // session loads it is the same box, invisible: no locked → unlocked flash, no layout shift.
  async function pill(page: Page) {
    if (isPhone(page)) {
      await page.getByRole("button", { name: "Menu", exact: true }).click();
      return page.locator("[id^=mobile-menu]").getByTestId("pro-pill");
    }
    return page.getByRole("navigation", { name: "Main" }).getByTestId("pro-pill");
  }
  async function watchStates(page: Page) {
    // every state the desktop pill ever shows on this load (first paint included)
    await page.addInitScript(() => {
      const seen: string[] = [];
      (window as unknown as { __pill: string[] }).__pill = seen;
      new MutationObserver(() => {
        const el = document.querySelector('header nav[aria-label="Main"] [data-testid=pro-pill]');
        const s = el?.getAttribute("data-state");
        if (s && seen.at(-1) !== s) seen.push(s);
      }).observe(document, { subtree: true, childList: true, attributes: true });
    });
  }

  test("signed out: locked", async ({ page }) => {
    await page.goto("/");
    const p = await pill(page);
    await expect(p).toHaveAttribute("data-state", "locked");
    await expect(p).toBeVisible();
  });

  for (const state of ["free", "trialing", "active", "past_due", "canceling"] as const) {
    const unlocked = state !== "free";
    test(`${state}: ${unlocked ? "unlocked" : "locked"}, without a flash on load`, async ({ page }, info) => {
      await userIn(page, info, state);
      await watchStates(page);
      await page.goto("/sources");
      const p = await pill(page);
      await expect(p).toHaveAttribute("data-state", unlocked ? "unlocked" : "locked");
      await expect(p).toBeVisible();
      if (!isPhone(page)) {
        const seen = await page.evaluate(() => (window as unknown as { __pill: string[] }).__pill);
        expect(seen.filter((s) => s !== "pending")).toEqual([unlocked ? "unlocked" : "locked"]);
      }
    }); // prettier-ignore
  }
});

test.describe("Nearby stations (v3 Phase 12)", () => {
  test("Premium: upwind first, the notice, 30-min change, no recent reading, the sketch", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/station/KDFW");
    const sec = page.getByTestId("nearby");
    await sec.scrollIntoViewIfNeeded();
    await expect(sec.getByRole("heading", { name: "Nearby stations" })).toBeVisible();
    await expect(sec.getByTestId("nearby-notice")).toHaveText(/^KDTO dropped \d+° in \d+ min with the wind turning north \(010° 22G31 kt\)\. It is \d+ km upwind of KDFW\.$/);
    await expect(sec.getByTestId("nearby-sub")).toContainText(/\(KDFW wind \d{3}° at 14 kt\)/);
    const rows = sec.getByTestId("nearby-row");
    await expect(rows.first()).toHaveAttribute("data-station", "KDFW"); // pinned
    await expect(rows.nth(1)).toHaveAttribute("data-station", "KDTO"); // upwind first
    const dto = sec.locator("[data-testid=nearby-row][data-station=KDTO]");
    await expect(dto).toContainText("UPWIND");
    await expect(dto.locator("td").nth(3)).toHaveText(/^−\d+°$/); // 30-min change, rounded
    await expect(sec.locator("[data-testid=nearby-row][data-station=KADS]")).toContainText("no recent reading");
    await expect(sec.getByTestId("nearby-sketch")).toHaveAttribute("aria-label", /Sketch of KDFW and \d+ nearby stations/);
    await axe(page, "nearby stations");
  }); // prettier-ignore

  for (const state of ["signed-out", "free", "expired"] as const) {
    test(`${state}: names and distances only, no readings anywhere`, async ({ page }, info) => {
      if (state !== "signed-out") await userIn(page, info, state);
      const urls = recordRequests(page);
      await page.goto("/station/KDFW");
      const sec = page.getByTestId("nearby");
      await sec.scrollIntoViewIfNeeded();
      await expect(sec.getByTestId("nearby-locked")).toBeVisible();
      await expect(sec.locator("[data-testid=nearby-row][data-station=KDTO]")).toContainText(/KDTO[\s\S]*\d+ km [NESW]+/);
      // the shared trial button: "Start 7-day free trial", or "See Premium" once the trial is used
      await expect(sec.getByTestId("nearby-locked").locator("a, button").first()).toBeVisible();
      await expect(sec.getByTestId("nearby-notice")).toHaveCount(0);
      expect(urls.filter((u) => u.includes("/nearby"))).toEqual([]);
      await expect403(page.request);
    }); // prettier-ignore
  }
});

test.describe("venue view (v3 Phase 12 D)", () => {
  const box = (page: Page) => page.getByTestId("settlement-box");
  const opt = (page: Page, name: string) =>
    page
      .getByTestId("venue-view")
      .getByRole("radio", { name: new RegExp(`^${name.replace(/[()]/g, (c) => `\\${c}`)}`) });

  test("New York (KNYC): Kalshi by default, Polymarket (intl) points to KLGA, choice remembered", async ({ page }) => {
    await page.goto("/station/KNYC");
    const view = page.getByTestId("venue-view");
    await view.scrollIntoViewIfNeeded();
    await expect(opt(page, "Kalshi")).toBeChecked();
    await expect(box(page).getByTestId("venue-station")).toHaveText("Station: KNYC");
    await expect(box(page).getByTestId("our-reading")).toContainText("Our reading so far today");
    await expect(box(page)).toContainText("METAR only. 5-minute peaks are Premium.");
    await expect(opt(page, "Polymarket (intl)")).toBeDisabled();
    await expect(view.getByRole("link", { name: "Polymarket (intl): go to KLGA" })).toHaveAttribute("href", "/station/KLGA");
    await page.getByTestId("venue-view").locator("label", { hasText: /^Polymarket US$/ }).click();
    await expect(box(page).getByTestId("our-reading")).toContainText("Our reading so far today");
    await page.reload();
    await page.getByTestId("venue-view").scrollIntoViewIfNeeded();
    await expect(opt(page, "Polymarket US")).toBeChecked();
    await expect(page.locator("body")).not.toContainText(/will settle at|settles on|rules ↗/i);
    await axe(page, "venue view");
  }); // prettier-ignore

  test("Chicago (KORD): Polymarket (intl) shows the station and our reading, no rule", async ({ page }) => {
    await page.goto("/station/KORD");
    await page.getByTestId("venue-view").scrollIntoViewIfNeeded();
    await expect(opt(page, "Kalshi")).toBeDisabled();
    await expect(page.getByTestId("venue-view").getByRole("link", { name: "Kalshi: go to KMDW" })).toBeVisible();
    await expect(opt(page, "Polymarket (intl)")).toBeChecked();
    await expect(box(page).getByTestId("venue-station")).toHaveText("Station: KORD");
    await expect(box(page).getByTestId("our-reading")).toContainText("Our reading so far today");
    await expect(box(page)).not.toContainText(/rule|settles/i);
  }); // prettier-ignore

  test("Dallas: Robinhood ≈ on KDAL shows the station and our reading, no rule", async ({ page }) => {
    await page.goto("/station/KDAL");
    await page.getByTestId("venue-view").scrollIntoViewIfNeeded();
    await expect(opt(page, "Kalshi")).toBeDisabled();
    await page.getByTestId("venue-view").locator("label", { hasText: /^Robinhood ≈$/ }).click();
    await expect(box(page).getByTestId("venue-station")).toHaveText("Station: KDAL");
    await expect(box(page).getByTestId("robinhood-note")).toHaveText("Nearest station to Robinhood's point · not its data source");
    await expect(box(page).getByTestId("our-reading")).toContainText("Our reading so far today");
    await expect(box(page)).not.toContainText(/RTMA|rule|settles on/i);
  }); // prettier-ignore

  test("Denver (KBKF): every venue uses another station", async ({ page }) => {
    await page.goto("/station/KBKF");
    await page.getByTestId("venue-view").scrollIntoViewIfNeeded();
    await expect(box(page)).toContainText("None of the venues we list uses KBKF");
    await expect(opt(page, "Kalshi")).toBeDisabled();
  }); // prettier-ignore

  test("Premium (KDFW): our reading includes the 5-minute peaks", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await page.goto("/station/KDFW");
    await page.getByTestId("venue-view").scrollIntoViewIfNeeded();
    await expect(opt(page, "Kalshi")).toBeChecked();
    await expect(box(page)).toContainText("Highest/lowest of the METAR and 5-minute readings.");
    await expect(box(page).getByTestId("our-high")).toContainText(/\d+ °F/);
    await expect(box(page).getByTestId("our-reading")).toContainText("Low:");
  }); // prettier-ignore
});

test.describe("live map, nearby stations (v3 Phase 12 F)", () => {
  const jump = (page: Page, lon: number, lat: number, zoom: number) =>
    page.getByTestId("map-canvas").evaluate((el, a) => {
      const m = (el as HTMLElement & { __efMap: { jumpTo(o: object): void } }).__efMap;
      m.jumpTo({ center: [a.lon, a.lat], zoom: a.zoom });
    }, { lon, lat, zoom }); // prettier-ignore

  test("30-min change tab, Layers menu, popup and list rows, markers by zoom", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    await blockOpenFreeMap(page);
    const urls = recordRequests(page);
    await page.goto("/map");
    await expect(page.getByTestId("map-list").getByRole("button")).toHaveCount(28, { timeout: 15_000 });
    // 30-min change: legend and list order
    await page.getByRole("group", { name: "Show" }).getByRole("button", { name: "30-min change" }).click();
    await expect(page.getByTestId("map-legend")).toHaveAttribute("data-metric", "change");
    await expect(page.getByTestId("map-legend")).toContainText("°F in 30 min");
    await expect(page.getByRole("heading", { name: /30-min change, largest first/ })).toBeVisible();
    await expect(page.getByTestId("row-KDFW")).toHaveAccessibleDescription(/30-min change (no change|(up|down) \d+ °F)/);
    // Layers: Nearby on, the rest "Coming soon", keyboard and Esc
    const layers = page.getByRole("button", { name: /Layers/ });
    await layers.focus();
    await page.keyboard.press("Enter");
    const menu = page.getByTestId("map-layers");
    await expect(menu.getByRole("switch", { name: "Nearby stations" })).toBeChecked();
    for (const n of ["Radar", "Fronts", "Clouds", "Buoys"]) await expect(menu.getByRole("switch", { name: `${n} Coming soon` })).toBeDisabled();
    await page.keyboard.press("Escape");
    await expect(menu).toHaveCount(0);
    await expect(layers).toBeFocused();
    // zoomed out: no neighbour data asked for
    expect(urls.filter((u) => u.includes("/map/nearby"))).toEqual([]);
    // select KDFW: popup rows upwind first + notice; neighbours indented in the list
    await page.getByTestId("row-KDFW").click();
    const panel = page.getByTestId("map-panel");
    await expect(panel.getByTestId("panel-nearby")).toContainText("Nearby · upwind first");
    await expect(panel.getByTestId("panel-nearby").locator(":scope > span").nth(1)).toContainText("KDTO");
    await expect(panel.getByTestId("panel-notice")).toContainText(/^KDTO dropped \d+° in \d+ min/);
    await expect(page.getByTestId("map-list-nearby").getByTestId("nearby-KDTO")).toBeVisible();
    // zoom ≥ 8: the selected station's neighbours as dots, still no data call
    await jump(page, -97.04, 32.9, 8.2);
    await expect(page.getByTestId("map-canvas")).toHaveAttribute("data-nearby", "dots");
    await expect(page.getByTestId("nearby-marker-KDTO")).toHaveAttribute("data-kind", "dot");
    expect(urls.filter((u) => u.includes("/map/nearby"))).toEqual([]);
    // zoom ≥ 9.5: values for every neighbour in view, loaded by bbox
    await jump(page, -97.2, 33.2, 9.7);
    await expect(page.getByTestId("map-canvas")).toHaveAttribute("data-nearby", "values");
    await expect(page.getByTestId("nearby-marker-KDTO")).toHaveAttribute("data-kind", "value");
    await expect(page.getByTestId("nearby-marker-KDTO")).toHaveText(/^(−|\+)?\d+°$|^—$/);
    await expect.poll(() => urls.filter((u) => /\/api\/premium\/map\/nearby\?bbox=-?\d/.test(u)).length).toBeGreaterThan(0);
    // zoom ≥ 11: with the station id
    await jump(page, -97.2, 33.2, 11.2);
    await expect(page.getByTestId("nearby-marker-KDTO")).toHaveText(/^KDTO /);
    // Nearby off: gone
    await layers.click();
    await page.getByTestId("map-layers").getByRole("switch", { name: "Nearby stations" }).uncheck();
    await expect(page.getByTestId("nearby-marker-KDTO")).toHaveCount(0);
    await axe(page, "map nearby");
  }); // prettier-ignore
});

test.describe("climate strip and release schedule (v3 Phase 13, free)", () => {
  test("KDFW: normals, tied record years, today excluded, source line, schedule", async ({ page }) => {
    await page.goto("/station/KDFW");
    const clim = page.getByTestId("climate-today");
    await clim.scrollIntoViewIfNeeded();
    await expect(clim.getByRole("heading", { name: /^Today vs climate · [A-Z][a-z]{2} \d{1,2}$/ })).toBeVisible();
    await expect(clim.getByTestId("climate-normal-high")).toHaveText(/Normal high\s*60° \(RCC-ACIS 1991–2020\)/);
    await expect(clim.getByTestId("climate-normal-low")).toHaveText(/Normal low\s*41° \(RCC-ACIS 1991–2020\)/);
    await expect(clim.getByTestId("climate-record-high")).toContainText("84° (1998, 2017)");
    await expect(clim.getByTestId("climate-record-low")).toContainText("22° (2006)");
    await expect(clim.getByTestId("climate-source")).toContainText(/Records: NOAA RCC-ACIS; normals as labelled · records since \d{4} \(NWS threaded record\)/);
    await expect(clim.getByTestId("climate-source")).toContainText("Today does not count toward a record here.");
    const sched = page.getByTestId("release-schedule");
    await expect(sched.getByTestId("release-cli_intraday")).toContainText("CLI · intraday");
    await expect(sched.getByTestId("release-cli_intraday")).toContainText(/(Next expected|Usually) 4:3\d PM CST/);
    await expect(sched).toContainText("Not an NWS schedule.");
    await expect(page.locator("body")).not.toContainText(/will settle|likely to/i);
    await axe(page, "climate strip");
  }); // prettier-ignore

  test("a station without climate data says so; no release rows", async ({ page }) => {
    await page.goto("/station/KNYC");
    const clim = page.getByTestId("climate-today");
    await clim.scrollIntoViewIfNeeded();
    await expect(clim.getByTestId("climate-none")).toBeVisible();
    await expect(page.getByTestId("release-schedule")).toContainText("No DSM or CLI reports received for this station yet.");
  }); // prettier-ignore
});

test.describe("Climate page (v3 Phase 13)", () => {
  for (const state of ["signed-out", "free"] as const) {
    test(`${state}: the free card, the locked teaser, no Premium requests`, async ({ page }, info) => {
      if (state === "free") await userIn(page, info, "free");
      const urls = recordRequests(page);
      await page.goto("/station/KDFW/climate");
      await expect(page.getByRole("heading", { level: 1, name: "Climate" })).toBeVisible();
      await expect(page.getByTestId("climate-free-normal")).toContainText("60°");
      await expect(page.getByTestId("climate-free-record-high")).toContainText("84° (1998, 2017)");
      await expect(page.getByTestId("climate-free-ytd")).toContainText(/(warmer|colder) than normal|at the normal high/);
      await expect(page.getByTestId("climate-locked")).toContainText("Climate charts are Premium");
      await expect(page.getByTestId("climate-glance")).toHaveCount(0);
      expect(urls.filter((u) => u.includes("/api/premium/"))).toEqual([]);
      await axe(page, `climate ${state}`);
    }); // prettier-ignore
  }

  test("Premium: every chart with its summary or table; the range switch; the station link", async ({ page }, info) => {
    await userIn(page, info, "trialing");
    const urls = recordRequests(page);
    await page.goto("/station/KDFW");
    await page.getByTestId("climate-charts-link").click();
    await expect(page).toHaveURL(/\/station\/KDFW\/climate$/);
    const glance = page.getByTestId("climate-glance");
    await expect(glance).toBeVisible({ timeout: 15_000 });
    await expect(glance.locator("#glance-sum")).toContainText(/^Summary: \d{4} has run .+ days were warmer than normal for both the high and the low/);
    await expect(page.getByTestId("climate-howoften").locator("#hist-sum")).toContainText("History only, not a forecast.");
    // threshold control: starts at max(high so far, normal high); − / + by 2 °F, keyboard too
    const thr = page.getByTestId("climate-threshold");
    const start = Number((await thr.innerText()).match(/^(\d+)°/)![1]);
    const sum = page.getByTestId("climate-howoften-summary");
    await expect(sum).toContainText(new RegExp(`^Highs of ${start}° or more: \\d+ of \\d+ days \\(\\d+%\\)\\.`));
    await page.getByRole("button", { name: "Raise the threshold by 2 °F" }).focus();
    await page.keyboard.press("Enter");
    await expect(thr).toHaveText(`${start + 2}° or more`);
    await expect(sum).toContainText(`Highs of ${start + 2}° or more:`);
    await page.getByRole("button", { name: "Lower the threshold by 2 °F" }).click();
    await page.getByRole("button", { name: "Lower the threshold by 2 °F" }).click();
    await expect(thr).toHaveText(`${start - 2}° or more`);
    await page.getByRole("button", { name: `Back to ${start}°` }).click();
    await expect(thr).toHaveText(`${start}° or more`);
    await expect(page.getByTestId("climate-warmest").locator("tbody tr")).toHaveCount(10);
    await page.getByTestId("climate-months").getByText("Show as a table").click();
    await expect(page.getByTestId("climate-months").getByRole("table")).toContainText(/Normal/);
    const cells = page.getByTestId("climate-calendar").getByRole("listitem");
    expect(await cells.count()).toBeGreaterThanOrEqual(28);
    await expect(page.getByTestId("climate-calendar").getByRole("listitem", { name: /: high \d+°, [+−]?\d+° vs normal$/ }).first()).toBeVisible();
    await expect(page.getByTestId("climate-charts-source")).toContainText("records use the NWS threaded city record");
    await expect(page.locator("body")).not.toContainText(/will (reach|hit|settle)|likely to|expected to (reach|hit)/i);
    await axe(page, "climate premium");
    await page.getByRole("group", { name: "Range" }).getByRole("button", { name: "Last 12 months" }).click();
    await expect(page.getByRole("group", { name: "Range" }).getByRole("button", { name: "Last 12 months" })).toHaveAttribute("aria-pressed", "true");
    await expect(glance.locator("#glance-sum")).toContainText(/^Summary: The last 12 months have run/);
    expect(urls.some((u) => u.includes("/api/premium/stations/KDFW/climate?range=12m"))).toBe(true);
  }); // prettier-ignore

  test("unknown station: 404", async ({ page }) => {
    const res = await page.goto("/station/KZZZ/climate");
    expect(res?.status()).toBe(404);
  });
});
