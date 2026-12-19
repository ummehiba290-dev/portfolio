# UMMEHIBA ENTERPRISES — Institutional Memory

Last verified: 2026-12-19 (UTC). PR #125 merged to main as 520def70173f55c588ccbc4d3e3eb767e295013c. MX-gate correction is in PR #127 merged to main as e8ce89538e6b0134bf584814eae93d3013c8adb2. CI runs #50485944483 (Safety Regression), #50485944522 (Agency CI), #50485944484 (Payment Lifecycle), and #50485939363 (Safety Regression) passed before merge. Main push CI #50486032256 and Pages build #50486031038 are pending. Production workflow verification with a live Gmail test remains pending. Maintained as an operational handover; statuses are evidence-based and must be refreshed after each change. Never infer live health from a green CI badge alone.

## 1. Business engines — current known status

| Engine | Business | Primary live URL | Repository / deployment | Evidence-based status |
|---|---|---|---|---|
| 1 | Ummehiba Tech / B2B software agency | https://ummehiba-agency-hq.vercel.app/ | GitHub: https://github.com/ummehiba290-dev/portfolio ; Vercel deployment above | Site exists. Autonomous deal pipeline workflow run #50484705731 completed GREEN, but the controlled inquiry was marked INVALID_LEAD at SMTP dispatch due to no MX route on the supplied test domain. No successful CRM SCOPE_REVIEW transition or SMTP Message-ID proven in that run. Hunter has recent zero/poor discovery results; do not call it revenue-generating or fully autonomous. |
| 2 | UMMEHIBA AUDITOS / Web-Audit | https://ummehiba290-dev.github.io/web-audit/ ; API https://web-audit-pi.vercel.app | GitHub: https://github.com/ummehiba290-dev/web-audit | PR #71 hardening work was previously tested but Vercel deployment was rate-limited; production rollout and real payment/email verification were not established. Verify current main/deployment before claiming healthy. |
| 3 | Ummehiba Watches / Luxury Store | https://ummehiba-watches-pk.vercel.app/ | Vercel deployment; repository identity and latest deployment must be rechecked | Pakistan COD store; previously configured models W-01 to W-04, three units each, open-parcel check, 2–4 day express and 7-day warranty. Current stock/order health not reverified on this date. |

## 2. Golden rules — mandatory

1. B2B agency and Web-Audit public pages, outbound emails, repository docs and scripts must contain ZERO WhatsApp links/numbers or WhatsApp sales channel. WhatsApp is restricted to the Pakistan watches store only.
2. Client payment instructions: prices may be quoted in USD, but payment is accepted exclusively in USDT on BNB Smart Chain (BEP-20), NOWPayments pay_currency `usdtbsc`. Never imply USD bank/card settlement unless separately authorized and implemented.
3. Outbound cap: maximum 2 emails per run, 120-second throttle, and 24 emails in any rolling 24-hour window. Never increase without a separately approved and verified scale plan. Current cap remains 2/run.
4. Canonical London office address: 71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom. Only state registered-office status if the right to use that address is verified.
5. Web-Audit customer delivery is Option B: exactly five clean delivery files (audit-report.html, critical-speed.css, defer-loader.js, image-optimization-guide.md, README.txt). No customer GitHub/Vercel/cPanel/FTP credentials. Note: JavaScript source is part of the requested bundle; do not describe it as containing no executable code.
6. Discord Red Alert: @everyone only for verified PAID with validated transaction ID, or other explicitly authorized critical event with independently verified state. Never alert on unverified payment claims; deduplicate alerts.
7. Never treat workflow GREEN as proof of lead conversion, inbox delivery, payment settlement, or production deployment. Require CRM transition, SMTP Message-ID/provider evidence, signed IPN and live deployment evidence separately.
8. Keep public metrics customer-safe. Never publish internal lead counts, run IDs, workflow logs, raw CRM data, email addresses or internal timestamps.
9. Inbound email qualification must use syntax/domain format validation only; Gmail, Yahoo, Outlook, iCloud, ProtonMail and other personal mailboxes are valid prospects. DNS MX checks are for outbound delivery, not inbound inquiry acceptance.
10. Respect recipient-country marketing laws, consent/legitimate-interest review, suppression lists, sender identity and STOP opt-out. Never bypass compliance to increase volume.

## 3. Infrastructure reference

- Portfolio/Agency Supabase project ref: `miunbukzbfzhjpbtzmxa`.
- Primary inbound table: `public.portfolio_inquiries`; relevant fields include business_name, client_email, project_tier, project_brief, deal_status, created_at. Inbound initial status: `NEW_LEAD`.
- Browser Supabase endpoint used by existing static forms: `https://miunbukzbfzhjpbtzmxa.supabase.co/rest/v1/portfolio_inquiries`; public publishable key is in client source. Never expose service-role keys.
- Agency Vercel: `https://ummehiba-agency-hq.vercel.app/`.
- Web-Audit Vercel API: `https://web-audit-pi.vercel.app`; Pages: `https://ummehiba290-dev.github.io/web-audit/`.
- Watches Vercel: `https://ummehiba-watches-pk.vercel.app/`.
- SMTP provider: Gmail SMTP using GitHub Actions/Vercel secrets `GMAIL_USER`, `GMAIL_APP_PASSWORD` (and legacy aliases only where explicitly supported). Never store secret values in this file or source control.
- Deal pipeline GitHub workflow: `.github/workflows/deal-pipeline.yml`, scheduled every 15 minutes and manually dispatchable. Requires `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CRM_ENCRYPTION_KEY`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`; encrypted CRM cache must restore successfully.
- Portfolio inquiry endpoint is currently direct Supabase REST from browser JS. Server-side validation, rate limiting and anti-bot protection are still required.
- NOWPayments configuration: `NOWPAYMENTS_API_KEY`, `NOWPAYMENTS_IPN_SECRET`, callback URL, pay currency `usdtbsc`; secrets are operator-managed and must never be copied here.
- Discord webhook secret names include `DISCORD_BOSS_WEBHOOK` and supported fallbacks; never store webhook URL/token here.

## 4. Active bugs and audit register (20 findings)

Status values: OPEN = known issue remains; FIXED = source change made but not fully verified live; VERIFIED = independent evidence confirms behavior. Recheck each before changing status.

| # | Area / finding | Status | Notes / evidence |
|---|---|---|---|
| 1 | Public /dashboard.html exposes internal workflow/lead telemetry | OPEN | Previous source audit confirmed raw operational metrics on public page. |
| 2 | /public_metrics.json exposes raw counts, run reference and timestamp | OPEN | Public static JSON was present in repository at last inspection. |
| 3 | Dashboard future/stale timestamp presentation | OPEN | JSON carried 2026-12-17 timestamp; check data freshness and clock semantics. |
| 4 | Dashboard lacks authenticated admin-only access | OPEN | No verified access gate found; replace with trust-only public page or protected admin route. |
| 5 | Public navigation links expose operational dashboard | OPEN | index.html and dashboard.html nav linked dashboard publicly. |
| 6 | Scope Call /meeting.html is a conversion dead end | OPEN | Page says it is not a live meeting; no booking or scope builder. |
| 7 | Scope Call uses mailto fallback | OPEN | mailto link found in meeting.html. |
| 8 | Main inquiry form Supabase direct insert not end-to-end verified | OPEN | Browser POST exists; no live controlled insertion verification on current revision. |
| 9 | Inquiry validation is client-side only; no shared server-side/rate-limit/anti-bot layer verified | OPEN | Direct public Supabase REST POST in page JS. |
| 10 | Inquiry form action="#" has no non-JS server fallback | OPEN | Form relies on JavaScript interception. |
| 11 | Personal email domains rejected by inquiry form and AI widget | FIXED — merged | PR #125 squash merge commit 520def70173f55c588ccbc4d3e3eb767e295013c. Both validators accept free-mail domains while retaining syntax checks; CI run #50485056559 passed. |
| 12 | AI Architect widget posts directly to Supabase without shared server-side controls | OPEN | Direct REST insert remains; needs unified validated API. |
| 13 | Navigation/footer text collision concern | OPEN — unconfirmed | Crawl text concatenation was not proof of visual collision; responsive screenshot tests still needed. |
| 14 | London canonical address inconsistency | VERIFIED — no defect found | Previous source audit found canonical address consistent on inspected homepage/dashboard/meeting pages. |
| 15 | Public website phone/WhatsApp leakage | VERIFIED — no match in inspected pages | This was a limited source inspection, not exhaustive deployment/repository scan. |
| 16 | WhatsApp wording in agency voice_meeting.py | FIXED — merged | PR #125 squash merge commit 520def70173f55c588ccbc4d3e3eb767e295013c. Removed direct WhatsApp integration wording from voice_meeting.py; exhaustive repository scan remains pending. |
| 17 | CSP script-src includes unsafe-inline | OPEN | Inline scripts and unsafe-inline in page CSP and vercel.json. Must migrate scripts or use nonce/hash; report-only first. |
| 18 | Payment copy ambiguously says USD & USDT / USD or USDT | OPEN | Public copy and AI FAQ need exact USDT BEP-20 only wording. |
| 19 | Payment backend currency/signature/transaction checks | VERIFIED — source only | Prior source audit found usdtbsc, USD quote currency, HMAC IPN and TxID checks. No live transaction verified. |
| 20 | Deal pipeline failed due missing cryptography dependency; later test inquiry invalidated at SMTP due no MX | FIXED dependency / FIX IN PROGRESS for MX semantics | PR #124 merged commit d1d84e31280f7ae30b4cfec82908fcf162300545. Run #50484705731 showed SMTP MX error incorrectly changed lead to INVALID_LEAD. PR #127 merged as e8ce89538e6b0134bf584814eae93d3013c8adb2. Inbound qualification is syntax + non-empty brief + recognized tier; outbound MX failure becomes MX_PENDING with CRM note and Discord alert. Live schema includes deal_notes and MX_PENDING constraint. PR checks passed: #50485944483, #50485944522, #50485944484, #50485939363 (347-test Safety Regression). Main push CI and real workflow test with pipeline-test@gmail.com / SMTP acceptance remain pending. |

## 5. Completed fixes log

| Date (UTC) | What was broken | What changed | Commit / evidence | Status |
|---|---|---|---|---|
| 2026-12-19 | Deal pipeline crashed importing cryptography because dedicated workflow skipped requirements installation | Added pip install requirements, config preflight, encrypted CRM cache restore/save, concurrency serialization and read-only dispatch option | PR #124 merged; main commit d1d84e31280f7ae30b4cfec82908fcf162300545. Run #50484705731 GREEN for job execution. | Dependency fix merged; conversion still unverified |
| 2026-12-19 | Personal email addresses blocked by static main form and AI Architect widget | Removed free-mail deny lists; kept syntax and domain-shape checks; updated labels/messages | PR #125 squash merge 520def70173f55c588ccbc4d3e3eb767e295013c. Main form and AI widget validators now accept personal mail domains; test suite run #50485056559 passed. Live UI submit still not verified. |
| 2026-12-19 | Agency voice script mentioned direct WhatsApp AI integration | Replaced wording with secure AI-assisted client support | Branch commit 7ed7008eeaf9064316c1cef3b2fbf250253899f4 | Repository-wide scan, CI and merge pending |
| 2026-12-19 | Production pipeline verification test record required cleanup | Deleted record after run; it had status INVALID_LEAD | Supabase DELETE returned ID 1e38538e-0077-4070-b043-cf4d8a0305b5 and INVALID_LEAD | Verified deleted |

## 6. Pending action items (strict priority)

1. P0 — Run production verification after PR #127 merge: create controlled NEW_LEAD with pipeline-test@gmail.com, trigger Portfolio Inquiry Deal Pipeline manually, verify SCOPE_REVIEW then outbound MX check and SMTP Message-ID; clean up test row. PR code and schema are merged; do not claim live conversion until run proof.
2. P0 — Verify Hunter sources individually: SerpAPI secret/quota/status, DDG block handling and ≥5s request spacing, Nominatim policy-compliant 1 req/sec and retry/backoff, Overpass mirror failover, Bing result parsing. Run one controlled Houston dentist cycle; report actual leads, MX pass, SMTP acceptance and Message-ID. Never send unless compliance gates pass.
3. P0 — Lock down dashboard: remove or protect /dashboard.html; remove public_metrics.json; ensure raw operational counts/run IDs/timestamps unavailable publicly; publish only approved trust statements if desired.
4. P1 — Complete this PR: add automated Gmail acceptance tests for both form validators, syntax-negative tests, source scan, update this memory in same PR, run CI, review and merge only when checks pass.
5. P1 — Main inquiry form: server-side validation via Edge Function/API, anti-bot, rate limits, controlled Supabase insertion/read-back and cleanup.
6. P1 — Scope Call: replace dead-end and mailto with an async project scope form posting NEW_LEAD to CRM or approved booking integration.
7. P1 — CSP: remove unsafe-inline after moving inline scripts/styles to files or nonce/hash; test report-only before enforcement.
8. P1 — Payment language: replace every public/email phrase implying USD payment rail with “Prices quoted in USD. Payment accepted exclusively in USDT on BNB Smart Chain (BEP-20).”
9. P2 — Repository-wide WhatsApp scan; keep only explicitly approved Pakistan watches store references outside this B2B repo.
10. P2 — Verify all three live deployments, uptime, stock, payment callbacks and current run schedules. Update this document after every material fix in the same PR.

## 7. Latest production verification record

- PR #125 merged to main: https://github.com/ummehiba290-dev/portfolio/pull/125; squash merge commit 520def70173f55c588ccbc4d3e3eb767e295013c. It contains ENTERPRISE_MEMORY.md, personal-email acceptance, voice_meeting.py WhatsApp wording removal and inquiry-email tests. PR CI run #50485056559 completed success.
- MX architecture correction is under development on branch fix/inbound-mx-gate-and-pr125. Commits: c1f7ab45d43b31c89a48d8f059c924158bd52546 (pipeline), 4fd920772f8d6acb6a3aaab001d57a6631b6ee5f (Discord alert), 36c02bbeba93f3278e188a1a55d193c9dc32be27 (migration), bf349f214527d0f0bcf4aabf0e9a799d6aaefeeb (NEW_LEAD validation claim fix), 5a11145fcf73266c3a3ff1773e73a196658baa3e (regression tests).
- Supabase project schema has been updated and verified: `deal_notes` column exists and `portfolio_inquiries_deal_status_check` permits `MX_PENDING`. Git migration file is included on the working branch. Application-level workflow tests passed; production Gmail/SMTP acceptance and CRM transition remain pending.



- GitHub run: https://github.com/ummehiba290-dev/portfolio/actions/runs/50484705731
- Run ID: 50484705731; workflow: Portfolio Inquiry Deal Pipeline; conclusion: success; commit: d1d84e31280f7ae30b4cfec82908fcf162300545.
- Job: process-inquiries; success. The test record was claimed but not processed.
- Exact error: `PaymentRequestError: Recipient domain has no valid DNS MX route`.
- Pipeline summary: claimed 1, processed 0, invalid 1, message_ids [].
- Test record UUID 1e38538e-0077-4070-b043-cf4d8a0305b5 was subsequently deleted; DELETE returned that ID and prior status INVALID_LEAD.
- Therefore: workflow infrastructure green; business pipeline conversion not green.

## 7A. Verified audit addendum — 2026-12-19 (supersedes stale pending notes above)

### Inbound MX gate / PR #127
- PR #127 merged to main: https://github.com/ummehiba290-dev/portfolio/pull/127; merge commit `e8ce89538e6b0134bf584814eae93d3013c8adb2`.
- Main `deal_pipeline.py` qualifies inbound NEW_LEAD by email syntax, non-empty project brief and recognized project tier; it contains no MX lookup in that qualification function. It claims the row as SCOPE_REVIEW before calling the outbound mail path.
- Main `email_policy.py` performs `is_valid_email_and_mx(address, check_dns=True)` inside `authorize_and_reserve`, called by `send_client_email`; therefore MX is checked during outbound dispatch before SMTP send.
- On MX errors, `deal_pipeline.py` records MX_PENDING and a CRM `deal_notes` explanation, then calls `send_mx_pending_alert`. The alert function returns false if no Discord webhook is configured; actual Discord delivery is not independently verified.
- PR #127 regression tests cover mocked Gmail qualification, SCOPE_REVIEW then PROPOSAL_SENT, MX_PENDING + note + mocked alert, and malformed email/brief/tier rejection. They do not prove real DNS resolution, live SMTP acceptance or a real Message-ID.
- PR #127 CI runs #50485944483, #50485944522, #50485944484 and #50485939363 completed successfully. Main push Agency CI run #50486032256 completed successfully. The user-referenced run #50485056559 belongs to PR #125's personal-email acceptance work, not PR #127's MX correction; its test job completed successfully.
- Vercel deployment checks on the PR failed with the account daily deployment cap (>100 deployments/day). Pages build run #50486031038 was cancelled; no successful production deployment is established.
- Live controlled inquiry using `pipeline-test@gmail.com` remains NOT VERIFIED. The workflow processes the oldest up-to-two NEW_LEAD rows and the available GitHub integration has no workflow-dispatch action; do not launch an unfiltered live run because it could email unrelated customers. No real SMTP Message-ID is recorded.

### PR #125 institutional memory and personal email policy
- PR #125 merged to main as `520def70173f55c588ccbc4d3e3eb767e295013c`. It added this file, removed personal-mailbox provider denial from the main form and AI widget, and removed WhatsApp wording from `voice_meeting.py`.
- Run #50485056559 test job completed successfully. This is source/test evidence only; a real live Gmail form submission has not been verified.

### Hunter source audit — blocked pending SerpAPI owner confirmation
- Main `scraper.py` explicitly hard-disables SerpAPI (`api_key = ""`) and labels it permanently disabled. GitHub Actions secret values are not readable through the available integration; key presence/validity/quota cannot be confirmed. Per operating instruction, do not proceed with the Houston hunter cycle until the owner confirms/renews SerpAPI access or explicitly authorizes a keyless-only alternative.
- `discovery_fallback.py` rotates DDG HTML, DDG Lite and Bing with distinct application User-Agents, but no 5-second inter-request delay was found in this module.
- `country_verification.py` currently sends User-Agent `UmmehibaLeadResearch/1.0`, not the requested `UmmehibaEnterprises/1.0`; its minimum Nominatim interval is 15.1 seconds (more conservative than 1 req/sec, but identifier requirement remains unmet).
- Required Overpass mirror trio (overpass-api.de, overpass.kumi.systems, maps.mail.ru) has not been verified in the current main source audit. Bing parser exists, but verified business website extraction and lead yield remain unproven.
- No Houston dentist cycle was run; discovered leads, MX-passing leads and SMTP acceptance are therefore not measured.

### Dashboard lockdown — still open
- `dashboard.html` remains in main and its public navigation/footer links expose it. It fetches `public_metrics.json`.
- `public_metrics.json` remains in main and includes internal aggregate counts, source workflow run number/URL and timestamp. Neither asset has been removed or protected; public exposure remains open.


## 8. Change-management rule

Every future source/configuration change must update this file in the same pull request, including current status, evidence, commit SHA, date, residual risks and next action. New AI sessions should read this file first, then verify current GitHub/Supabase/Vercel state rather than treating this snapshot as inherently current. Do not place secrets, tokens, webhook URLs, customer PII or credentials in this document.
