// Creates or verifies EdgeFront's Stripe setup (v2 Phase 8; live mode Phase 11). Safe to run again:
// it finds what already exists and only creates or updates what's missing.
//
//   test: STRIPE_SECRET_KEY=sk_test_... node scripts/stripe-setup.mjs [options]
//   live: STRIPE_SECRET_KEY=sk_live_... node scripts/stripe-setup.mjs --live [options]
//   options: [--webhook-url https://getedgefront.com/api/stripe/webhook]
//            [--site https://getedgefront.com] [--tax-code txcd_10000000]
//
// Creates or checks: product + price ($20.00 USD monthly, tax-exclusive), Customer Portal
// configuration, webhook endpoint, the Managed Payments payment-method configurations (cards,
// Apple Pay, Google Pay and Link only), and reports the account's public details.
// Prints only IDs and settings, never a secret: the webhook signing secret is revealed in the
// Dashboard (Developers → Webhooks → the endpoint → Signing secret → Reveal).
import { readFileSync } from "node:fs";

import Stripe from "stripe";

const API_VERSION = "2026-11-18.endive"; // same as src/lib/billing/stripe.ts
const PRODUCT_KEY = "edgefront_premium";
const LOOKUP_KEY = "edgefront_premium_monthly_usd";
const AMOUNT = 2000; // $20.00 a month; change the price in Stripe, not here (see the doc)
const EVENTS = [
  "checkout.session.completed",
  "customer.subscription.created",
  "customer.subscription.updated",
  "customer.subscription.deleted",
  "customer.subscription.trial_will_end",
  "invoice.paid",
  "invoice.payment_failed",
]; // same list as src/lib/billing/stripe-mapping.ts (WEBHOOK_EVENTS)

const arg = (name) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : undefined;
};
const key = process.env.STRIPE_SECRET_KEY ?? "";
const LIVE = process.argv.includes("--live");
const mode = LIVE ? "live" : "test";
if (!new RegExp(`^(sk|rk)_${mode}_`).test(key)) {
  console.error(
    LIVE
      ? "--live needs STRIPE_SECRET_KEY set to a LIVE key (sk_live_… or rk_live_…) for this command."
      : "Set STRIPE_SECRET_KEY to a TEST key (sk_test_… or rk_test_…), or pass --live with a live key.",
  );
  process.exit(2);
}
console.log(`Stripe ${mode.toUpperCase()} mode`);
const site = (arg("site") ?? "https://getedgefront.com").replace(/\/+$/, "");
const webhookUrl = arg("webhook-url");
const stripe = new Stripe(key, { apiVersion: API_VERSION, appInfo: { name: "EdgeFront setup" } });
const out = [];

// 1. Product, with a tax code eligible for Managed Payments (Stripe as merchant of record
// requires one on every product). Default: "General – electronically supplied services";
// your accountant may prefer a SaaS code (txcd_10103000 personal use / txcd_10103001 business).
const TAX_CODE = arg("tax-code") ?? "txcd_10000000";
// Counted from the registry like the site (v2 Phase 10 fixes): Checkout shows this text.
const reg = JSON.parse(
  readFileSync(new URL("../src/generated/stations.json", import.meta.url), "utf8"),
);
const outside = reg.stations.filter((s) => s.fiveMinute === false).map((s) => s.id);
const PRODUCT_DESCRIPTION = `5-minute ASOS data for ${reg.stations.length - outside.length} of ${reg.stations.length} settlement stations${outside.length ? ` (not ${outside.join(" or ")})` : ""} and a live map of all ${reg.stations.length}.`;
const products = await stripe.products.list({ limit: 100, active: true });
let product = products.data.find((p) => p.metadata?.edgefront_key === PRODUCT_KEY);
if (product) {
  const code = typeof product.tax_code === "string" ? product.tax_code : product.tax_code?.id;
  if (code !== TAX_CODE) {
    product = await stripe.products.update(product.id, { tax_code: TAX_CODE });
    console.log(`✓ product ${product.id} "${product.name}" exists; tax code set to ${TAX_CODE}`);
  } else console.log(`✓ product ${product.id} "${product.name}" exists (tax code ${code})`);
  if (product.description !== PRODUCT_DESCRIPTION) {
    product = await stripe.products.update(product.id, { description: PRODUCT_DESCRIPTION });
    console.log(`✓ product description updated: ${PRODUCT_DESCRIPTION}`);
  }
} else {
  product = await stripe.products.create({
    name: "EdgeFront Premium",
    description: PRODUCT_DESCRIPTION,
    tax_code: TAX_CODE,
    metadata: { edgefront_key: PRODUCT_KEY },
  });
  console.log(`+ created product ${product.id} (tax code ${TAX_CODE})`);
}

// 2. Price (found by lookup key; the amount shown on the site is read from it)
const prices = await stripe.prices.list({ lookup_keys: [LOOKUP_KEY], active: true, limit: 1 });
let price = prices.data[0];
if (price) {
  // Prices can't be edited in Stripe; a wrong one is reported, never silently replaced.
  const ok =
    price.currency === "usd" &&
    price.recurring?.interval === "month" &&
    price.unit_amount === AMOUNT &&
    price.tax_behavior === "exclusive";
  console.log(
    `✓ price ${price.id} ${price.unit_amount / 100} ${price.currency}/${price.recurring?.interval} tax ${price.tax_behavior}${ok ? "" : "  ⚠ expected 20.00 usd/month, tax exclusive"}`,
  );
} else {
  price = await stripe.prices.create({
    product: product.id,
    unit_amount: AMOUNT,
    currency: "usd",
    recurring: { interval: "month" },
    lookup_key: LOOKUP_KEY,
    tax_behavior: "exclusive", // sales tax added on top when Stripe Tax collection is switched on
    nickname: "Premium monthly (USD)",
  });
  console.log(`+ created price ${price.id} $${AMOUNT / 100}/month`);
}
out.push(`STRIPE_PRICE_ID=${price.id}`);

// 3. Customer Portal: update card, invoices, cancel at period end; no plan or quantity changes
const portalFeatures = {
  customer_update: { enabled: false }, // the email is the account's; changed in EdgeFront only
  invoice_history: { enabled: true },
  payment_method_update: { enabled: true },
  subscription_cancel: {
    enabled: true,
    mode: "at_period_end",
    proration_behavior: "none",
    cancellation_reason: { enabled: false }, // owner: no "why are you cancelling?" question
  },
  subscription_update: { enabled: false }, // no plan switching, no quantity changes
};
const portalBody = {
  business_profile: {
    headline: "EdgeFront: manage your Premium subscription",
    privacy_policy_url: `${site}/privacy`,
    terms_of_service_url: `${site}/terms`,
  },
  default_return_url: `${site}/account`,
  features: portalFeatures,
  metadata: { edgefront_key: "portal" },
};
const configs = await stripe.billingPortal.configurations.list({ active: true, limit: 100 });
let portal = configs.data.find((c) => c.metadata?.edgefront_key === "portal");
if (portal) {
  portal = await stripe.billingPortal.configurations.update(portal.id, portalBody);
  console.log(`✓ portal configuration ${portal.id} updated`);
} else {
  portal = await stripe.billingPortal.configurations.create(portalBody);
  console.log(`+ created portal configuration ${portal.id}`);
}
out.push(`STRIPE_PORTAL_CONFIGURATION_ID=${portal.id}`);

// 4. Webhook endpoint (production URL; local development uses the Stripe CLI instead)
if (webhookUrl) {
  const endpoints = await stripe.webhookEndpoints.list({ limit: 100 });
  const existing = endpoints.data.find((e) => e.url === webhookUrl);
  if (existing) {
    await stripe.webhookEndpoints.update(existing.id, { enabled_events: EVENTS, disabled: false });
    console.log(
      `✓ webhook ${existing.id} → ${webhookUrl} (events updated, API ${existing.api_version})`,
    );
    console.log(
      "  Signing secret: Dashboard → Developers → Webhooks → this endpoint → Signing secret → Reveal",
    );
  } else {
    const created = await stripe.webhookEndpoints.create({
      url: webhookUrl,
      enabled_events: EVENTS,
      api_version: API_VERSION,
      description: "EdgeFront web (billing mirror)",
    });
    console.log(`+ created webhook ${created.id} → ${webhookUrl}`);
    console.log(
      "  Signing secret: Dashboard → Developers → Webhooks → this endpoint → Signing secret → Reveal",
    );
  }
}

// 5. Payment methods (owner): cards, Apple Pay, Google Pay and Link only, in every Managed
// Payments configuration; everything else off. Methods Stripe doesn't let us change are listed.
const KEEP = new Set(["card", "apple_pay", "google_pay", "link"]);
const pmcs = await stripe.paymentMethodConfigurations.list({ limit: 100 });
const managed = pmcs.data.filter((c) =>
  (c.name ?? "").startsWith("Managed Payments Configuration"),
);
if (!managed.length) console.log("⚠ no Managed Payments payment-method configurations found");
const methodsOf = (c) =>
  Object.entries(c).filter(([, v]) => v && typeof v === "object" && "display_preference" in v);
for (const c of managed) {
  const off = [];
  const locked = [];
  for (const [m, v] of methodsOf(c).filter(([m, v]) => !KEEP.has(m) && v.available)) {
    if (!v.display_preference?.overridable) {
      locked.push(m);
      continue;
    }
    await stripe.paymentMethodConfigurations.update(c.id, {
      [m]: { display_preference: { preference: "off" } },
    });
    off.push(m);
  }
  const after = await stripe.paymentMethodConfigurations.retrieve(c.id);
  const on = methodsOf(after)
    .filter(([, v]) => v.available)
    .map(([m]) => m);
  console.log(`✓ ${c.name} (${c.id}): on = ${on.join(", ") || "none"}`);
  console.log(`  turned off now: ${off.join(", ") || "nothing (already off)"}`);
  if (locked.length)
    console.log(`  ⚠ can't be changed by API (set by Stripe): ${locked.join(", ")}`);
}

// 6. Account details customers see (statement, receipts, Checkout). Stripe doesn't let an account
// edit its own public details through the API: anything missing goes in the owner's guide.
const acct = await stripe.accounts.retrieve();
const bp = acct.business_profile ?? {};
const checks = [
  ["statement descriptor", acct.settings?.payments?.statement_descriptor, null],
  ["support email", bp.support_email, null],
  ["support URL", bp.support_url, `${site}/refund`],
  ["website", bp.url, site],
];
for (const [label, value, want] of checks) {
  const norm = (v) =>
    String(v)
      .replace(/^https?:\/\//, "")
      .replace(/\/+$/, "");
  const ok = Boolean(value) && (!want || norm(value) === norm(want));
  const hint = ok || !want ? "" : `  (expected ${want})`;
  console.log(`${ok ? "✓" : "⚠"} ${label}: ${value || "not set"}${hint}`);
}
console.log(
  `• privacy and terms URLs: Dashboard → Settings → Public details (expected ${site}/privacy and ${site}/terms)`,
);

console.log(`\nPut these in Railway → web → Variables (${mode} mode):`);
for (const line of out) console.log(`  ${line}`);
console.log(`  STRIPE_MODE=${mode}`);
console.log(
  `  STRIPE_SECRET_KEY=<your ${mode} key>   STRIPE_WEBHOOK_SECRET=<revealed in the Dashboard>`,
);
