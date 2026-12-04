# DMARC: from monitoring to `p=quarantine` (owner guide, after 2026-12-11)

DMARC tells mail providers what to do with mail that claims to be from `getedgefront.com` but
fails SPF/DKIM. It is in monitoring mode now (`p=none`): nothing is blocked, reports are sent.
Moving to `p=quarantine` makes forged mail go to spam.

## When

On or after **2026-12-11**, and only if the DMARC reports are clean: every source sending as
`getedgefront.com` is one of yours (Resend, your support mailbox provider) and passes SPF or
DKIM. If a report shows a real sender of yours failing, fix that first (tell me what it is).

## How to read the reports

They arrive at the `rua=` address in the DMARC record (XML attachments, usually daily, from
Google, Microsoft, Yahoo…). The quick way: forward a few to a free viewer such as
<https://dmarcian.com/dmarc-xml/> or open the XML: each `<record>` shows a sending IP, how many
messages, and `<dkim>pass</dkim>` / `<spf>pass</spf>`. Clean = all of your own senders pass;
anything else is someone else (spam/forgery), which is exactly what quarantine stops.

## Change it at Namecheap

1. Namecheap → **Domain List** → `getedgefront.com` → **Manage** → **Advanced DNS**.
2. Find the TXT record with Host **`_dmarc`**. Click the pencil.
3. Change `p=none` to `p=quarantine`. Keep everything else (the `rua=` address etc.). Example:
   `v=DMARC1; p=quarantine; rua=mailto:<your report address>; adkim=r; aspf=r`
4. ✓ save. Takes effect within the TTL (up to an hour).
5. Send yourself a password-reset email from EdgeFront: it must still land in the inbox.

Later (optional, after another clean month): `p=reject`.
