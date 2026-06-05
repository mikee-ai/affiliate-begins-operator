# Ban-Day Playbook (Module 10)

> Course says "almost every affiliate gets banned." Set up recovery
> infrastructure *before* it happens. This playbook is preflight — not
> reactive. Read it once, save the vendor contacts, then come back here
> only when FB actually disables an account.

Three independent recovery paths. Pick by signal:

| Signal | Path |
|---|---|
| Account disabled, appeal failed once | **Path A — backup admin profile** |
| Account disabled, repeated bans across this identity | **Path B — agency ad account** |
| Disabled because of payment-method flag | **Path C — virtual-card swap** |

Combine paths as needed. Order: A → C → B (cheapest → most expensive).

---

## Path A — Backup admin profile (GoLogin + proxy + warmup)

Cost: ~$24/mo (GoLogin Custom plan) + ~$5/mo proxy + $0 virtual number.

### Five-step setup (do this BEFORE the ban)

1. **GoLogin profile creation.** Sign up at
   <https://gologin.com>. Create a Custom plan account (Free tier
   limits to 3 profiles, Custom = 10). For each profile:
   - Pick a unique fingerprint preset (different OS + screen + GPU
     than the main BM machine).
   - Region match the proxy you'll use (don't put a US fingerprint
     behind a Spain proxy).
   - Save the profile name like `fb-backup-01`, `fb-backup-02`.

2. **Residential proxy.** Buy 1 GB at
   <https://iproyal.com/residential-proxies/> (~$3) or
   <https://www.smartproxy.com/> (~$8/mo entry). Bind each GoLogin
   profile to its own dedicated rotating-session IP. Never share an
   IP between profiles.

3. **Virtual phone number.** Use
   <https://smspool.net> ($0.30–1.50 per FB number) or
   <https://www.textverified.com/> ($1–2). Don't reuse a number
   across profiles. Save the number in the profile's notes field.

4. **Identity seed.** Create a real-looking Facebook personal profile
   from within the GoLogin profile:
   - Real-sounding first + last name (avoid keyboard mash).
   - Birthday >= 18, location matching the proxy's city.
   - Profile photo: AI-generated face from
     <https://thispersondoesnotexist.com> (rotate page until you get
     a face that matches the demographic).
   - Add 3–5 cover photo / about-section details before friending
     anyone.

5. **21–30 day warmup before linking to BM.** During warmup the profile
   must:
   - Friend 8–15 real-looking people (use FB suggestions; accept first).
   - Like 30+ pages organically (mix interests — sports, news, retail).
   - Post 2–3 status updates per week (text + one image).
   - Like + comment on 5+ posts per week.
   - **Do not log in from any other device or IP during warmup.**
   - **Do not create or attach a Business Manager until day 21.**
   After day 21: create BM, invite the main BM's email as an admin
   so the two share the same business — then the new ad account
   inherits trust.

---

## Path B — Agency ad account (instant trust, $$$)

Cost: $500–1,000/mo retainer + spend (3–5% fee on top of media).

Use when Path A has been burned through (3+ profiles disabled) or when
launching above ~$300/day where personal-account fragility is the
bottleneck.

### Two vendor contacts (intake URLs)

1. **Lemonads (formerly known as MyLead)** —
   <https://www.lemonads.com/affiliate-network/agency-ad-accounts>
   Intake: contact form on that page. Ask for "Agency Ad Account for
   Facebook with $500/day spend cap". Typical onboarding: 3–7 business
   days. Verification: company name + EIN or sole-prop receipt + 30-day
   plan.

2. **AdsBudget** — <https://adsbudget.com/contact-us>
   Intake: Telegram or email from the contact-us page. Slightly faster
   onboarding (often 2–4 business days). Better for non-US affiliates.
   Verification: similar; plus they may ask for a sample creative +
   landing-page URL.

Both vendors offer pre-warm accounts — when you sign up, ask
explicitly for an account that's been spending $50+/day for >= 30 days.
A brand-new agency account is no better than a personal one.

### Drafted intake email (paste, edit, send)

> Subject: Agency ad account inquiry — affiliate marketing
>
> Hi,
>
> I run a small affiliate operation in the [dog-training] niche
> (Clickbank vendor `tdct`). Looking for a Facebook agency ad account
> with:
> - Initial $50–100/day spend cap (will ramp to $500/day over 30 days
>   if profitable)
> - Pre-warm history (at least 30 days of consistent $50+/day spend)
> - US billing + USD
>
> Compliance posture: I follow Facebook's affiliate-marketing policies
> verbatim — no medical claims, no income claims, no "guaranteed
> results" language. Pre-landers carry full FTC affiliate disclosure
> and "Results not typical" footers.
>
> Could you share your onboarding flow + retainer + agency-fee
> percentage? Happy to send a sample lander on request.
>
> Thanks,
> [name + contact]

---

## Path C — Virtual-card provisioning (Wise + Revolut)

When the ban signal is payment-related (sudden "Verify your payment
method" interstitial, or new accounts disabled within 24h of adding a
card), the card itself is poisoned. Swap to a fresh virtual card.

### Wise Business virtual cards

1. Sign up for **Wise Business** at <https://wise.com/business/>. Free
   tier supports up to 3 virtual cards. Each card has a unique BIN +
   number — FB sees them as independent.
2. Generate a new virtual card from the Wise dashboard:
   `Cards → Order new card → Virtual debit Mastercard`. Set a $200
   spending limit for the test period.
3. In FB Ads Manager: `Billing → Payment Methods → Add` → paste the
   Wise card. Set as primary. Remove the previous (flagged) card.
4. Wait 24 h before launching. Card-change cooldown reduces flag risk.

### Revolut Business (alternative)

If Wise blocks a country or the account is rate-limited on card
issuance:
1. Sign up at <https://www.revolut.com/business/>. Free Basic tier
   includes 5 virtual cards.
2. `Cards → Create new card → Virtual`. Same $200 limit pattern.
3. Same FB Ads Manager swap as above.

### Per-profile card hygiene

- One virtual card per GoLogin profile. Never reuse a card across
  profiles — that's the cross-account fingerprint FB uses to roll
  bans across "unrelated" accounts.
- Fund the Wise/Revolut account in small batches (max $500 at a time)
  so a future stop-payment / freeze on one card doesn't lock all
  funds.

---

## On the day a ban happens

1. **Don't appeal twice.** FB's appeal API blocks repeated submissions
   from the same identity. One appeal → wait 7–14 days → if denied,
   pivot to Path A or B. Repeated appeals get the entire FB account
   permanently disabled.
2. **Save the ad creative + lander + audience CSV** to
   `recovery/<date>-banned-account/`. You'll re-use them on the
   backup profile.
3. **Read the FB email's exact reason code.** "Unusual activity" =
   Path A (new profile). "Policy violation" = re-review the lander
   (FTC disclosure? medical claims? earnings claims?) before
   launching on a new account. Same lander on a new account just gets
   the new account banned.
4. **Update this playbook** with what worked, what didn't, and the
   actual ban-to-recovery timeline. The next ban (there will be one)
   is faster if this doc reflects current reality.

---

*Last updated: 2026-05-26. Update on next ban event.*
