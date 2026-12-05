/**
 * Phase 12 report screenshots (local only, test data). Runs only with SHOTS_DIR set, e.g.
 *   SHOTS_DIR=../../docs/screenshots/phase12 pnpm exec playwright test e2e/shots-phase12.spec.ts
 * CI lists its spec files explicitly and never runs this one. Map tiles load from OpenFreeMap.
 */
import { expect, type Locator, type Page, test } from "@playwright/test";

import { userIn } from "./premium-helpers";

const DIR = process.env.SHOTS_DIR ?? "";
test.skip(!DIR, "set SHOTS_DIR to capture the Phase 12 screenshots");
test.describe.configure({ mode: "serial" });

const width = (page: Page) => page.viewportSize()?.width ?? 1440;
async function shot(page: Page, name: string, target?: Locator) {
  const path = `${DIR}/${name}-${width(page)}.png`;
  if (target) return target.screenshot({ path });
  // `.below-fold` sections use content-visibility: auto (Phase 6 B1) and would be captured
  // blank in a full-page shot: draw them all for the capture only.
  await page.addStyleTag({ content: ".below-fold { content-visibility: visible !important; }" });
  await page.waitForTimeout(1500);
  await page.screenshot({ path, fullPage: true });
}

const jump = (page: Page, lon: number, lat: number, zoom: number) =>
  page.getByTestId("map-canvas").evaluate((el, a) => {
    const m = (el as HTMLElement & { __efMap: { jumpTo(o: object): void } }).__efMap;
    m.jumpTo({ center: [a.lon, a.lat], zoom: a.zoom });
  }, { lon, lat, zoom }); // prettier-ignore

/** Lets the basemap tiles finish after a move (no network idle on a live map). */
const settle = (page: Page) => page.waitForTimeout(2500);

async function pickVenue(page: Page, station: string, label: RegExp) {
  await page.goto(`/station/${station}`);
  const view = page.getByTestId("venue-view");
  await view.scrollIntoViewIfNeeded();
  await view.locator("label", { hasText: label }).click();
  await expect(page.getByTestId("venue-station")).toHaveText(`Station: ${station}`);
  return view;
}

test("station page: free (signed out)", async ({ page }) => {
  await page.goto("/station/KDFW");
  await expect(page.getByTestId("nearby-locked")).toBeVisible();
  await shot(page, "station-free");
});

test("station page Premium with the upwind notice, and the venue toggle on each venue", async ({
  page,
}, info) => {
  await userIn(page, info, "trialing");
  await page.goto("/station/KDFW");
  await expect(page.getByTestId("nearby-notice")).toBeVisible({ timeout: 15_000 });
  await shot(page, "station-premium-upwind");
  await shot(page, "nearby-premium-section", page.locator("section", { has: page.getByTestId("nearby-notice") })); // prettier-ignore

  for (const [station, label, name] of [
    ["KNYC", /^Kalshi$/, "venue-kalshi-KNYC"],
    ["KNYC", /^Polymarket US$/, "venue-polymarket-us-KNYC"],
    ["KLGA", /^Polymarket \(intl\)$/, "venue-polymarket-intl-KLGA"],
    ["KDAL", /^Robinhood ≈$/, "venue-robinhood-KDAL"],
  ] as const) {
    const view = await pickVenue(page, station, label);
    await shot(page, name, view);
  }
});

test("map: zoom levels, 30-min change, Layers menu", async ({ page }, info) => {
  await userIn(page, info, "trialing");
  await page.goto("/map");
  await expect(page.getByTestId("map-list").getByRole("button")).toHaveCount(28, { timeout: 15_000 }); // prettier-ignore
  await settle(page);
  await shot(page, "map-1-zoomed-out");

  await page.getByTestId("row-KDFW").click();
  await expect(page.getByTestId("map-panel").getByTestId("panel-nearby")).toBeVisible();
  await jump(page, -97.04, 32.9, 8.2);
  await expect(page.getByTestId("map-canvas")).toHaveAttribute("data-nearby", "dots");
  await settle(page);
  await shot(page, "map-2-dots-zoom8");

  await jump(page, -97.2, 33.2, 9.7);
  await expect(page.getByTestId("map-canvas")).toHaveAttribute("data-nearby", "values");
  await expect(page.getByTestId("nearby-marker-KDTO")).toHaveAttribute("data-kind", "value");
  await settle(page);
  await shot(page, "map-3-values-zoom9_5");

  await jump(page, -97.2, 33.2, 11.2);
  await expect(page.getByTestId("nearby-marker-KDTO")).toHaveText(/^KDTO /);
  await settle(page);
  await shot(page, "map-4-ids-zoom11");

  await page.getByRole("group", { name: "Show" }).getByRole("button", { name: "30-min change" }).click(); // prettier-ignore
  await jump(page, -97.2, 33.2, 9.7);
  await expect(page.getByTestId("map-legend")).toHaveAttribute("data-metric", "change");
  await settle(page);
  await shot(page, "map-5-30min-change");

  await page.getByRole("button", { name: /Layers/ }).click();
  await expect(page.getByTestId("map-layers")).toBeVisible();
  await shot(page, "map-6-layers-menu");
});
