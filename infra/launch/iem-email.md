# Courtesy email to the Iowa Environmental Mesonet (draft for the owner to send)

**To:** the IEM contact on <https://mesonet.agron.iastate.edu/info/contacts.php> (daryl herzmann
runs the site; use the address listed there).
**From:** `support@getedgefront.com` (or your own address).
**Subject:** Commercial use of IEM's AFOS archive (ASOS Daily Summaries) on EdgeFront

---

Hello,

I run EdgeFront (https://getedgefront.com), a small site that shows observed weather for the
U.S. airport stations that weather prediction markets settle on. It shows data only: no
forecasts of our own and no trading advice.

For 24 of our 28 stations, the ASOS Daily Summary (DSM) isn't available from api.weather.gov, so
we read it from your AFOS text-product archive. We make one small request per station every 12
minutes and fetch a product's text only when a new one appears. Every DSM we show is credited
"DSM via Iowa Environmental Mesonet, Iowa State University", on the station page and on
https://getedgefront.com/sources.

EdgeFront is a commercial product: the site is free to use, and a paid Premium plan adds other
data (NOAA's 5-minute ASOS feed and a station map). We understand IEM describes its data as public
domain, and wanted to let you know how we use it and ask whether you're OK with it, or whether
you'd prefer a different request pattern, a different credit line, or that we use another
source.

Our requests identify themselves with this User-Agent:
`EdgeFront/1.0 (getedgefront.com; <contact email>)`

Thank you for running the IEM; it's an excellent resource.

Best regards,
<your name>
EdgeFront · https://getedgefront.com

---

Notes for you before sending:
- Replace `<contact email>` with the address in the worker's `CONTACT_EMAIL` variable (Railway →
  worker → Variables), which is exactly what IEM sees in its logs. If you'd rather not share that
  address, change `CONTACT_EMAIL` to the support address first (then the User-Agent changes too).
- Replace `<your name>` (or sign as "The EdgeFront team").
- If they ask us to change anything, tell me: the request rate and credit line are one setting each.
