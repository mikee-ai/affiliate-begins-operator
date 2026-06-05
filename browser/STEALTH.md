# Browser anti-detection notes

Goal: behave like a tired human on a residential Wi-Fi using a real Chrome
profile. We are not trying to defeat hard anti-bot vendors (Cloudflare Turnstile
hard mode, Datadome interactive challenges); for those we route through the
`mcp_chrome` adapter where Claude looks at a screenshot and decides what to do,
which moves the OS-level cursor and triggers genuine browser events.

### Baseline (always on)

| Surface | What we do | Why |
|---|---|---|
| User-Agent | Match the actual installed Chrome major version | Servers fingerprint UA vs feature support |
| `navigator.webdriver` | Removed | Single biggest "bot" tell |
| `chrome.runtime`, `Notification.permission` | Restored to "default" | Headless drops them |
| `navigator.plugins`, `mimeTypes` | Realistic length | Empty arrays are a tell |
| WebGL vendor/renderer | Set to a common Intel/NVIDIA combo | Canvas fingerprint diversity |
| Canvas / AudioContext | Noise injected per-pixel/sample | Common fingerprint defeat |
| `navigator.languages` | `["en-US", "en"]` (overridable per task) | Country/lang consistency with IP |
| Timezone, `Intl.DateTimeFormat` | Match IP geo | Required by FB/Google |
| `screen.*` properties | Real desktop values | Mobile UA + 4K screen = bot |
| User-data dir | **Persistent** per identity | Cookies/cache survive runs; mimics returning user |
| Profile warmup | New profile auto-runs 10 min of casual browsing before any "work" | New profile + immediate work = bot |

### Human-motion layer

Every Playwright `click()` is replaced with `humanize.click()`:

1. **Mouse path**: Bezier curve through 3–6 control points from current
   position to target. Step count proportional to distance. Per-step delay
   from a log-normal (μ=8 ms, σ=2 ms). Adds 0–4 px Gaussian jitter to each
   waypoint.
2. **Overshoot**: 1-in-6 clicks overshoot the target by 5–15 px and correct.
3. **Hover dwell**: 80–250 ms after arrival before `mousedown`.
4. **Click-down ↔ up gap**: 40–120 ms log-normal.
5. **Type**: per-character delay from Gaussian (μ=110 ms, σ=35 ms) with
   occasional 300–900 ms "thinking" pauses inserted at word boundaries.
   1-in-40 chars are typed wrong and corrected with backspace.
6. **Scroll**: wheel events in 80–160 px increments with 50–120 ms between,
   not `page.evaluate("scrollTo")`.
7. **Idle**: random 800–2500 ms reads after page load before first action,
   plus occasional micro-scrolls back-and-forth.

### Network layer

* Optional residential proxy (`PROXY_URL` env). Sticky-session for
  ≥30 minutes per identity.
* Same TLS-fingerprint as Chrome (Playwright launches the bundled Chromium
  build — JA3 matches when you don't tamper).
* Throttling: 12 Mbps down / 4 Mbps up with 30 ms RTT by default
  (residential Wi-Fi feel).

### Per-platform notes

* **Facebook**: load `m.facebook.com` first if cold, then desktop. Always log
  in via the email/password form, never via "Continue with Google". After
  login, scroll the feed for 3–5 minutes before doing anything in
  business.facebook.com.
* **YouTube**: watch ≥30 s of one video and like-or-comment one before
  navigating to Studio.
* **WordPress**: most attacks come from XML-RPC + login brute-force, not bot
  detection. Stealth here is less important than not getting banned by the
  host's WAF — keep request rate < 1 Hz.
