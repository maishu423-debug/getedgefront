# Accounts: two-factor sign-in and recovery codes (owner guide)

Every account that can change EdgeFront, take its money or read its users' data gets two-factor
sign-in (2FA) before launch. Prefer an **authenticator app** (Google Authenticator, Microsoft
Authenticator, 1Password, Authy) or a **passkey / security key** over SMS.

**Recovery codes:** when a site shows them, print them or write them on paper, and keep them
offline (not in email, not in a screenshot on the same PC). Without them, a lost phone can lock
you out of the account for days.

| Account | Where to turn on 2FA | Done |
|---|---|---|
| GitHub | Avatar → **Settings → Password and authentication → Two-factor authentication → Enable** | [ ] |
| Railway | Avatar → **Account Settings → Security → Two-Factor Authentication** | [ ] |
| Stripe | Avatar → **Profile → Two-step authentication** (live and test share it); also passkey | [ ] |
| Google (Cloud project + Search Console owner) | <https://myaccount.google.com> → **Security → 2-Step Verification** | [ ] |
| AWS (backups bucket) | Console → account name → **Security credentials → Multi-factor authentication (MFA) → Assign MFA device**; for the **root user** too | [ ] |
| Namecheap (DNS) | **Profile → Security → Two-Factor Authentication** (TOTP app) | [ ] |
| Resend (email sending) | **Settings → Account → Two-factor authentication** | [ ] |
| Support email provider (the `support@getedgefront.com` inbox) | that provider's security settings | [ ] |
| UptimeRobot | **My Settings → Two-factor authentication** | [ ] |
| LDM server (`root@143.110.213.207`) | SSH key only (already); keep the private key's passphrase | [ ] |

## Support inbox test (gate A4)

From an outside address (e.g. a personal Gmail), send "test" to `support@getedgefront.com`. When
it arrives, write the date in [CHECKLIST.md](CHECKLIST.md) A4. Then reply from the support inbox
to the outside address and check the reply arrives too (not in spam).
