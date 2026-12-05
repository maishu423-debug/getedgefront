import { expect, type Page, test } from "@playwright/test";

/** Layout-shift scores since navigation (buffered), after things settle: whole page and the
 * part caused by elements inside the header. */
async function shifts(page: Page): Promise<{ total: number; header: number }> {
  return page.evaluate(
    () =>
      new Promise<{ total: number; header: number }>((resolve) => {
        const out = { total: 0, header: 0 };
        type Shift = { value: number; hadRecentInput: boolean; sources: { node?: Node }[] };
        new PerformanceObserver((list) => {
          for (const e of list.getEntries() as unknown as Shift[]) {
            if (e.hadRecentInput) continue;
            out.total += e.value;
            const header = document.querySelector("header");
            if (e.sources.some((s) => s.node && header?.contains(s.node))) out.header += e.value;
          }
        }).observe({ type: "layout-shift", buffered: true });
        setTimeout(() => resolve(out), 1500);
      }),
  );
}

const isPhone = (page: Page) => (page.viewportSize()?.width ?? 1440) < 640;

test.describe("layout stability", () => {
  test("home: the data-status strip is one 38 px line and the page doesn't shift", async ({
    page,
  }) => {
    await page.goto("/");
    const strip = page.getByTestId("status-strip");
    await expect(strip).toBeVisible();
    const score = (await shifts(page)).total;
    expect((await strip.boundingBox())?.height).toBe(38);
    // one line: no item sits below the first one
    const tops = await strip.evaluate((el) =>
      [...el.children].map((c) => Math.round(c.getBoundingClientRect().top)),
    );
    expect(new Set(tops).size).toBe(1);
    expect(score, "CLS on /").toBeLessThan(0.05);
  });

  test("header is one fixed-height row; the menu works below 640 px", async ({ page }) => {
    await page.goto("/sources");
    const header = page.getByRole("banner");
    const menuButton = header.getByRole("button", { name: "Menu" });
    if (!isPhone(page)) {
      await expect(menuButton).toBeHidden();
      await expect(header.getByRole("navigation", { name: "Main" })).toBeVisible();
      return;
    }
    expect((await header.boundingBox())?.height).toBe(65); // 64 px row + 1 px border
    const cls = await shifts(page);
    expect(cls.header, "shift caused by the header").toBe(0);
    expect(cls.total, "CLS on /sources").toBeLessThan(0.05);
    await expect(header.getByRole("link", { name: "Sign in", exact: true })).toBeVisible();
    await expect(menuButton).toHaveAttribute("aria-expanded", "false");
    const panelId = await menuButton.getAttribute("aria-controls");
    expect(panelId).toBeTruthy();

    // open: focus moves into the panel
    await menuButton.click();
    await expect(menuButton).toHaveAttribute("aria-expanded", "true");
    const panel = page.locator(`[id="${panelId}"]`);
    await expect(panel).toBeVisible();
    await expect(panel.getByRole("link", { name: "Stations" })).toBeFocused();
    for (const name of ["Stations", "Sources", "Pricing", "Start free trial"])
      await expect(panel.getByRole("link", { name, exact: true })).toBeVisible();
    await expect(panel.getByRole("link", { name: /Map/ })).toContainText("PRO");
    await expect(panel.getByRole("link", { name: "Sources" })).toHaveAttribute(
      "aria-current",
      "page",
    );

    // Esc closes and returns focus to the button
    await page.keyboard.press("Escape");
    await expect(panel).toBeHidden();
    await expect(menuButton).toBeFocused();
    await expect(menuButton).toHaveAttribute("aria-expanded", "false");

    // keyboard: nothing is trapped — Tab walks through the panel and out of it, which closes it
    await page.keyboard.press("Enter");
    await expect(panel).toBeVisible();
    for (let i = 0; i < 8; i++) await page.keyboard.press("Tab");
    await expect(panel).toBeHidden();
    await expect(menuButton).toHaveAttribute("aria-expanded", "false");

    // choosing a link navigates and closes the menu
    await menuButton.click();
    await panel.getByRole("link", { name: "Pricing" }).click();
    await expect(page).toHaveURL(/\/pricing$/);
    await expect(page.getByRole("banner").getByRole("button", { name: "Menu" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });
});

test.describe("/sources and /status (v2-polish)", () => {
  test("/sources: compact cards with the required credits, live status linked, about one screen", async ({ page }) => {
    await page.goto("/sources");
    await expect(page.getByRole("heading", { level: 1, name: "Sources" })).toBeVisible();
    await expect(page.getByTestId("source-card")).toHaveCount(9);
    for (const credit of [
      "Contains ECMWF open data © ECMWF, licensed under Creative Commons Attribution 4.0 (CC BY 4.0)",
      "Map data © OpenStreetMap contributors (ODbL)",
      "DSM via Iowa Environmental Mesonet, Iowa State University.",
      "Not official METAR reports; no METAR quality control.",
    ]) {
      await expect(page.getByText(credit, { exact: false }).first()).toBeVisible();
    }
    await expect(page.getByTestId("rounding-note")).toContainText("1–2 °F off the station's own reading");
    await expect(page.getByText("How often")).toHaveCount(0);
    await expect(page.getByText("Live status", { exact: true })).toHaveCount(0);
    await page.getByTestId("status-link").getByRole("link", { name: "Status" }).click();
    await expect(page).toHaveURL(/\/status$/);
    await expect(page.getByRole("heading", { level: 1, name: "Status" })).toBeVisible();
  }); // prettier-ignore

  test("/sources fits about one screen on desktop", async ({ page }) => {
    test.skip(isPhone(page), "phones scroll");
    await page.goto("/sources");
    const h = await page.locator("main").evaluate((m) => m.getBoundingClientRect().height);
    expect(h).toBeLessThan(1000);
  });

  test("/status lists every feed with its state, the 5-minute feed included", async ({ page }) => {
    await page.goto("/status");
    const rows = page.getByTestId("status-row");
    await expect(rows.first()).toBeVisible();
    for (const key of ["hfmetar", "metar", "cli", "forecast"]) {
      await expect(page.locator(`[data-testid=status-row][data-key=${key}]`)).toHaveCount(1);
    }
    await expect(page.locator("[data-key=hfmetar]")).toContainText(/\d+ of \d+ stations reported/);
    await expect(page.getByTestId("status-nearby")).toHaveText(/^Nearby stations reporting in the last 75 min: \d+ of \d+$/);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }); // prettier-ignore
});

test.describe("search and sharing (Phase 11 B7)", () => {
  const PUBLIC = [
    "/",
    "/station/KDFW",
    "/map",
    "/pricing",
    "/sources",
    "/status",
    "/terms",
    "/privacy",
    "/refund",
  ];

  test("every public page: its own title and description, a canonical URL, Open Graph and Twitter tags", async ({ page }) => {
    test.skip(isPhone(page), "same HTML on phones");
    const titles = new Set<string>();
    const descriptions = new Set<string>();
    for (const path of PUBLIC) {
      await page.goto(path);
      const meta = (sel: string) => page.locator(sel).first().getAttribute("content");
      const title = await page.title();
      const desc = (await meta('meta[name="description"]')) ?? "";
      expect(title, path).not.toBe("");
      expect(desc.length, path).toBeGreaterThan(30);
      titles.add(title);
      descriptions.add(desc);
      const canonical = await page.locator('link[rel="canonical"]').getAttribute("href");
      expect(canonical, path).toBe(`https://getedgefront.com${path === "/" ? "" : path}`); // Next drops the root's "/"
      expect(await meta('meta[property="og:title"]'), path).toBeTruthy();
      expect(await meta('meta[property="og:url"]'), path).toBe(canonical);
      expect(await meta('meta[property="og:image"]'), path).toMatch(/opengraph-image/);
      expect(await meta('meta[name="twitter:card"]'), path).toBe("summary_large_image");
    }
    expect(titles.size).toBe(PUBLIC.length);
    expect(descriptions.size).toBe(PUBLIC.length);
  }); // prettier-ignore

  test("station share image: a static PNG with the station, no live values", async ({ page, request }) => {
    test.skip(isPhone(page), "once is enough");
    await page.goto("/station/KDFW");
    const og = await page.locator('meta[property="og:image"]').getAttribute("content");
    expect(og).toContain("/station/KDFW/opengraph-image");
    const res = await request.get(new URL(og!).pathname + new URL(og!).search);
    expect(res.status()).toBe(200);
    expect(res.headers()["content-type"]).toContain("image/png");
  }); // prettier-ignore

  test("sitemap: home, all 28 stations, map, pricing, sources, status and the legal pages", async ({ request, page }) => {
    test.skip(isPhone(page), "once is enough");
    const xml = await (await request.get("/sitemap.xml")).text();
    const urls = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]!.replace("https://getedgefront.com", ""));
    expect(urls.filter((u) => u.startsWith("/station/"))).toHaveLength(28);
    for (const p of ["/", "/map", "/pricing", "/sources", "/status", "/terms", "/privacy", "/refund"]) expect(urls).toContain(p);
    expect(urls.some((u) => /account|signin|api/.test(u))).toBe(false);
  }); // prettier-ignore

  test("data freshness route: states and ages only, never cached", async ({ request, page }) => {
    test.skip(isPhone(page), "once is enough");
    const res = await request.get("/api/health/freshness");
    expect([200, 503]).toContain(res.status());
    expect(res.headers()["cache-control"]).toBe("no-store");
    const body = await res.json();
    expect(["ok", "stale", "unavailable"]).toContain(body.status);
    if (body.feeds) expect(Object.keys(body.feeds).sort()).toEqual(["five_minute", "forecast", "metar"]);
  }); // prettier-ignore
});
