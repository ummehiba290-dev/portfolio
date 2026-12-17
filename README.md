# Ummehiba Enterprises — Autonomous B2B Sales Engine

A controlled B2B lead-research and outreach workflow for Ummehiba Enterprises.

## Commercial delivery scopes\n\n- **$1,000 — Rapid MVP & Performance Architecture**\n- **$2,500 — Full-Stack Scalable Web Platform**\n- **$5,000+ — Custom Enterprise AI Automation & Multi-Agent Systems**\n- Approved custom contracts and milestone retainers are invoiced in USD or USDT on BNB Smart Chain (BEP-20) through a hosted NOWPayments invoice.\n- NOWPayments invoice creation requires `NOWPAYMENTS_API_KEY` and a verified HTTPS `NOWPAYMENTS_IPN_CALLBACK_URL`; merchant payout routing must be configured and verified in the NOWPayments account.\n\n## Current capabilities

- Uses SerpApi Google Search results to discover public business websites across rotating markets and sectors.
- Uses SerpApi's dedicated Upwork Jobs API plus rotating public Google-indexed searches for Freelancer, LinkedIn public posts, X public posts, Reddit, PeoplePerHour, Guru, and Contra; new signals are saved for human review only.
- Extracts publicly listed company-domain email addresses and checks domain MX records.
- Reads public Schema.org business country/type data where available.
- Runs limited website diagnostics: response time to first byte, mobile viewport, JSON-LD, and HSTS.
- Uses the Gemini Interactions API for evidence-based outreach copy, with bounded retries and multiple model fallbacks.
- Uses Gmail SMTP/IMAP for outbound messages and inbound reply processing.
- Stores CRM state encrypted with Fernet; GitHub Actions cache and a short-lived encrypted artifact preserve state between runs.
- Sends cycle and payment-stage alerts to Discord, with configured webhook fallbacks.

## Safety controls

- The scheduled workflow remains in audit mode unless the repository secret `ENABLE_AUTONOMOUS_OUTREACH` is explicitly set to `true`.
- SerpApi usage is capped at 240 searches per month by default; lead searches run every other cycle and platform search runs once on the first cycle, then every sixth cycle. The account's remaining quota is checked through SerpApi's no-credit Account API, and the engine cap is stored in encrypted CRM state.
- Audit mode never sends first-contact emails or records simulated messages as real sends.
- Production sends are limited to up to two first-contact emails per cycle and 15 attempts in a rolling 24-hour period. If observed bounce rate exceeds 2% or opt-out rate exceeds 1%, the sender falls back to a protective six-attempt cap.
- Duplicate email/domain attempts, bounces, and opt-outs are suppressed.
- Website crawling rejects non-public IP addresses, local hosts, unsafe ports, and unsafe redirects.
- Email recipient and subject headers are validated to prevent header injection.
- Gemini failure never causes a generic or unverified AI email to be sent. Interactions use `store: false`; client email contents are not sent to Gemini unless the explicit `GEMINI_CLIENT_DATA_ALLOWED` variable is enabled.
- Country compliance is fail-closed. A business country must be found in its public structured data and included in the operator-approved country allowlist. The engine implements conservative gates for the United States, Canada, the United Kingdom, Pakistan, Australia, the United Arab Emirates, Germany, France, Singapore, Saudi Arabia, and New Zealand. Australia, UAE, Germany, Singapore, Saudi Arabia, Canada, and Pakistan require recorded consent evidence; France requires documented role-relevant professional outreach, prior information, and no recorded objection. Countries outside this set remain held. These are conservative operational gates, not a substitute for country-specific legal review.
- A valid business postal address is required before production mode can start.
- Canada, Pakistan, Australia, UAE, Germany, Singapore, Saudi Arabia, and New Zealand require structured consent evidence (source, method, and recorded date) before any marketing email. France B2B outreach requires a verified professional recipient, relevance to their role, prior information, and a recorded absence of objection. UK outreach requires corporate-subscriber verification and a recorded legitimate-interests assessment. US commercial outreach must retain accurate sender identity, valid postal address, advertising disclosure, and a working opt-out.
- Final scope, approved amount and invoice issuance require an authenticated human approval; a verified NOWPayments IPN alone can move a deal to PAID.

## GitHub Actions modes

Pushes to `main` run tests only; they do not start the sales cycle. Scheduled runs and explicit manual dispatch are the only sales-engine triggers.

Open **Actions → B2B Agency Autonomous Sales Engine → Run workflow**.

- **audit** — runs the scheduled-style audit cycle; no cold email is sent.
- **preflight** — runs credential/provider checks without sending any email. It verifies Gmail SMTP/IMAP authentication, Gemini response, SerpApi access, encrypted CRM readability, and required compliance configuration.
- **production** — only enters live mode when `ENABLE_AUTONOMOUS_OUTREACH=true` and all production preflight requirements are present. Do not select this until the no-send preflight and market legal review are complete. Every scheduled or manually selected live production cycle now reruns the no-send preflight immediately before the sales cycle; any failed check stops the cycle before email dispatch. Discord is verified with a read-only GET, not a test message.

## Required GitHub Actions configuration

### Secrets

- `GMAIL_USER`
- `GMAIL_APP_PASSWORD`
- `SERPAPI_API_KEY`
- `GEMINI_API_KEY` or `GEMINI_KEY`
- `CRM_ENCRYPTION_KEY`
- `DISCORD_BOSS_WEBHOOK` (fallbacks: `DEAL_LOCK_WEBHOOK`, `BOSS_DISCORD`, `BOSS_DISCORD_WEBHOOK`)
- `BUSINESS_POSTAL_ADDRESS` — `71-75 Shelton Street, Covent Garden, London, WC2H 9JQ, United Kingdom`. Set `BUSINESS_POSTAL_ADDRESS_VERIFIED=true` only after verifying the business's right to use this address.\n- `NOWPAYMENTS_API_KEY` — merchant API key stored only as a GitHub Actions secret; never commit it.\n- `NOWPAYMENTS_IPN_CALLBACK_URL` — public HTTPS endpoint that validates NOWPayments IPN signatures before marking an invoice paid.
- `ENABLE_AUTONOMOUS_OUTREACH` — keep `false` until explicitly approved.

### Actions variable

- `OUTREACH_APPROVED_COUNTRIES` — comma-separated markets reviewed and approved by the operator after checking the laws that apply to each recipient country. Do not add a country merely because its businesses appear in search results.
- \`UK_B2B_LIA_POLICY_APPROVED\` — must remain \`false\` until the operator has reviewed and signed off the UK corporate B2B campaign LIA. The engine requires \`UK_B2B_LIA_REVIEWER\` and \`UK_B2B_LIA_REVIEWED_AT\` alongside it. The recorded template is only applied to verified corporate leads with explicit role-relevance evidence; it is not a blanket approval for every UK domain.
- \`UK_B2B_LIA_REVIEWER\` and \`UK_B2B_LIA_REVIEWED_AT\` — operator identity and ISO-8601 review timestamp for the campaign-level LIA sign-off. Do not invent these values or set the approval flag before completing the assessment and updating privacy information.
- Live commercial email dispatch appends the configured, verified business mailing address, commercial-message identification, and a reply-STOP opt-out footer at the SMTP boundary; it also adds a List-Unsubscribe mailto header. STOP replies are added to the suppression list.
- `SERPAPI_MONTHLY_SEARCH_CAP` — optional monthly request budget; defaults to `240`. Only raise it if the SerpApi plan allows the higher volume.
- `GEMINI_CLIENT_DATA_ALLOWED` — optional Actions variable; defaults to `false`. Client email contents stay out of Gemini and use a deterministic safe reply unless you explicitly accept the data-handling terms for sending client messages to Gemini and set this to `true`. `store: false` does not override provider-tier data-use terms; verify them before enabling.

## Important limitations

- Upwork discovery uses SerpApi's Upwork Jobs API; the other platform sources use public Google-indexed results, not direct platform APIs. The engine does not access private/login-only content or submit proposals/DMs automatically. Each opportunity must be reviewed and actioned manually on its platform.
- MX validation confirms that a domain advertises mail exchange; it does not prove a specific mailbox exists or that the recipient consented to marketing. Verified public contacts are queued immediately and retained when compliance review is pending.
- Country detection depends on public structured data and may be missing. Public-contact/MX-verified leads remain in the encrypted pending CRM queue for re-evaluation, but are not sent until every applicable country, recipient, consent/LIA, sender-identity and suppression gate passes.
- NOWPayments hosted invoice creation is provided by `crypto_checkout.py`; it creates invoices only and does not verify IPN signatures, confirm payment, or configure merchant payout destinations. Configure the merchant payout wallet in NOWPayments and verify it in the merchant dashboard before accepting funds.\n- The website checks are limited automated diagnostics, not a full Core Web Vitals, security, accessibility, or conversion audit. Slow TTFB, missing HSTS, mobile viewport or JSON-LD are recorded as sales opportunities, not lead-rejection criteria; the website must still be reachable.
- A successful GitHub Actions run confirms the workflow completed; it does not mean an email was sent, a client replied, or a deal was won. Only verified CRM send records count as sends.

## Repository history security note

The public CRM/lead-data history was rewritten from a clean baseline. Existing local clones may still contain the old commits; do not push or merge an old clone/branch back into `main`. Delete the old local clone and clone the current `main` branch again before making future local changes. GitHub Support may still need to purge cached or directly addressable unreachable commit objects.

## Local tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```


## Portfolio deal payment lifecycle

The hosted invoice generator is connected to the portfolio inquiry workflow through Vercel Python functions. The approval route is `POST /api/approve-deal` (Bearer token required); the NOWPayments callback is `POST /api/payment-ipn` (mandatory `x-nowpayments-sig` HMAC-SHA512 verification). Payment confirmation is performed by the transactional `confirm_portfolio_payment` database function. Duplicate callbacks do not repeat the Discord alert. Every deal status transition is recorded in `portfolio_deal_status_events`.

### Deployment configuration (server-side only)

Configure these Vercel environment variables before enabling payment operations:
- `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` (server-side only; never expose the service key in browser code).
- `DEAL_APPROVAL_TOKEN` (high-entropy secret used by the authorized operator to approve an invoice).
- `NOWPAYMENTS_API_KEY`, `NOWPAYMENTS_IPN_SECRET`, and `NOWPAYMENTS_IPN_CALLBACK_URL` (the latter must equal the deployed HTTPS `/api/payment-ipn` URL).
- `GMAIL_USER=ummehiba290@gmail.com` and `GMAIL_APP_PASSWORD`.
- `DISCORD_BOSS_WEBHOOK` (or a supported fallback webhook).

Configure GitHub Actions secrets `DEAL_PIPELINE_ENABLED`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `GMAIL_USER`, and `GMAIL_APP_PASSWORD`. Keep `DEAL_PIPELINE_ENABLED` unset/false until the operator has applied and verified the migration, configured credentials, and approved live proposal email processing. The workflow runs every 15 minutes only when the flag is true.

Apply `supabase/migrations/202612170001_crypto_payment_lifecycle.sql` to the intended Supabase project using its migration process. This repository change does not itself apply a production database migration. Verify NOWPayments merchant payout routing and perform a controlled low-value test invoice before accepting customer payments.
