# Production secrets: check and rotate (owner guide)

The three secrets that matter most:

| Variable | Where (Railway) | What it protects | Effect of rotating it |
|---|---|---|---|
| `BETTER_AUTH_SECRET` | web | signs session cookies and sign-in tokens | **Everyone is signed out** (must sign in again). Open email links (verify, reset) stop working; people request new ones. Subscriptions are not affected. |
| `INTERNAL_API_TOKEN` | web **and** api (same value) | the web → API Premium routes | Premium data shows "not available" for the minute between the two services restarting. Nobody is signed out. |
| `MADIS_API_TOKEN` | worker, and the LDM server | the worker → LDM file API | 5-minute data pauses until both sides have the new value. |

## What was checked from here (2026-11-29)

- The CI and local test values are fixed placeholders (`ci-only-…`, `local-e2e-…`), so production
  values can't be the same as those unless someone copied one by hand.
- Your local `.env` has **no** `BETTER_AUTH_SECRET` or `INTERNAL_API_TOKEN`, so neither can be
  shared with your PC.
- Your local `.env` **does** hold a 64-character `MADIS_API_TOKEN`, most likely the production
  one (it was used to test the LDM API from your PC). Recommended: after launch, rotate it and
  keep the new value only in Railway and on the LDM server (steps below), or delete the line from
  `.env`.

## Check production values (without showing them to anyone)

Railway → service → **Variables** → click the eye icon on one variable at a time. Each must be:
- at least **32 random characters** (the ones below are 64);
- not a word, a date or anything reused from another service;
- different between web and every other environment (local, CI).

If any fails, rotate it.

## Generate a new value (PowerShell)

```powershell
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [Convert]::ToBase64String($b).TrimEnd('=').Replace('+','-').Replace('/','_')
```

It prints a 64-character random value. Copy it straight into Railway; don't save it anywhere else.

## Rotate

- **BETTER_AUTH_SECRET:** Railway → web → Variables → replace → Deploy. Pick a quiet time; every
  user is signed out once.
- **INTERNAL_API_TOKEN:** generate one value; set it on **api** and **web** (Raw Editor on each),
  deploy both. A minute of "Premium data not available" in between is expected.
- **MADIS_API_TOKEN:** generate one value. On the LDM server
  (`ssh root@143.110.213.207`), put it where the LDM API reads its token (the same place it was set
  up in Phase 9: the API service's environment file), then restart the API service. Then
  Railway → worker → Variables → `MADIS_API_TOKEN` → the same value → Deploy. Check
  <https://getedgefront.com/status>: the 5-minute row shows "OK" again within 2 minutes.
