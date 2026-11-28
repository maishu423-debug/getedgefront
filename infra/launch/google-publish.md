# Google sign-in: publish the app (owner guide)

Until the app is published, only listed test users can sign in with Google. Publishing needs
the branding verified first. Use the **same Google account** that owns the Cloud project for
every step.

## Checked by Claude before you start (Phase 11 B2)

| Check | Result |
|---|---|
| Homepage public, explains EdgeFront, links `/privacy` and `/terms` | ✓ footer on every page, incl. the homepage |
| Privacy Policy covers Google user data, with the Limited Use statement | ✓ Privacy §3: "…will adhere to the Google API Services User Data Policy, including the Limited Use requirements" |
| Scopes requested: only `openid`, `email`, `profile` | ✓ seen in the production sign-in request (`scope=email profile openid`) |
| Redirect URI and origin on `https://getedgefront.com` | ✓ `redirect_uri=https://getedgefront.com/api/auth/callback/google`; `www.` now redirects to the bare domain |

## 1. Search Console: verify the domain

1. Open <https://search.google.com/search-console> → **Add property** → **Domain** →
   `getedgefront.com` → **Continue**.
2. Google shows a **TXT record** (`google-site-verification=…`). Copy it.
3. Namecheap → **Domain List** → `getedgefront.com` → **Manage** → **Advanced DNS** →
   **Add new record**: Type **TXT Record**, Host **@**, Value = the copied text, TTL Automatic →
   ✓ save. (Keep any existing TXT records, e.g. SPF and Resend's: add a new one, don't edit them.)
4. Back in Search Console → **Verify**. DNS can take up to an hour; try again if it fails.

## 2. Google Auth Platform → Branding

<https://console.cloud.google.com> → select the EdgeFront project → **Google Auth Platform** →
**Branding**:

| Field | Value |
|---|---|
| App name | `EdgeFront` |
| User support email | your support address (must be a Google account or group you manage) |
| App logo | **skip for now.** A logo makes Google review the branding more strictly and can take days; the EdgeFront mark is ready at `infra/launch/google-logo-120.png` if you add it later |
| Application home page | `https://getedgefront.com` |
| Privacy policy link | `https://getedgefront.com/privacy` |
| Terms of service link | `https://getedgefront.com/terms` |
| Authorized domains | `getedgefront.com` |
| Developer contact email | your email |

**Save**.

## 3. Verify and publish the branding

1. On **Branding**, click **Verify branding**. Google checks the domain ownership (step 1), that
   the home page is reachable and that the privacy link works.
2. When it passes, click **Publish branding** within **7 days**.
3. If it fails, the message says why. The usual causes:
   - *Domain not verified* → finish step 1 with the same Google account, then retry.
   - *Home page / privacy policy not found* → open the links in a private window; they must load
     without sign-in (they do today).
   - *App name doesn't match the home page* → the page title and header say "EdgeFront".
   Send me the exact message if it's something else.

## 4. Audience → Publish app

1. **Google Auth Platform → Audience** → **Publishing status: Testing** → **Publish app** →
   confirm. The status becomes **In production**.
2. Only the basic scopes are used, so no further Google review is needed.

## 5. Test

In a private window: <https://getedgefront.com/signin> → **Continue with Google** with a Google
account that was **never** a test user. It must sign in on the first try. (If it fails, the
sign-in page now shows "Sign-in didn't complete, please try again. (Error code: …)": send me the
code.)

Tick **A5** in [CHECKLIST.md](CHECKLIST.md).

## Sitemap (launch day, RUNBOOK step 3)

After `INDEXING_ENABLED=true` is set: Search Console → the `getedgefront.com` property →
**Sitemaps** → enter `sitemap.xml` → **Submit**. It lists the homepage, all 28 station pages,
`/map`, `/pricing`, `/sources`, `/status` and the three legal pages.
