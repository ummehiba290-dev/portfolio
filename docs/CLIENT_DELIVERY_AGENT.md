# Autonomous client preview agent — Phase 2

## Current scope
- A manually dispatched client brief is passed to Gemini using the existing gateway.
- The generator writes only `index.html`, `styles.css`, and `app.js`; it rejects path traversal, unexpected files, oversized output, missing mobile viewport/semantic markup, and inline scripts.
- Generated code is treated as untrusted and is not executed during generation or Python validation.
- The workflow deploys to a Vercel project selected for that client, then runs a real HTTPS browser smoke test at 390px mobile width.
- Production deployment is a separate GitHub Environment job named `client-production`.

## Required one-time setup
1. Add repository Actions secrets: `GEMINI_API_KEY` (or existing `GEMINI_KEY`), `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `DISCORD_BOSS_WEBHOOK` (optional alert fallback).
2. Create a separate Vercel project for each client. At workflow dispatch, supply that client's Vercel Project ID. Do not point client jobs at the agency portfolio project.
3. In GitHub: Settings → Environments → create `client-production` → add the owner as a required reviewer. Do not run production until this reviewer protection is saved and verified.
4. Run Actions → Autonomous Client Preview & Approved Deployment → Run workflow with a client brief and the matching client Vercel Project ID.

## Approval flow
The preview job must pass HTTP, mobile viewport, no-horizontal-overflow, browser JavaScript/console error, and TTFB <200ms checks. It then posts a Discord alert with the preview URL and GitHub Actions run link. Open the run and approve the `client-production` environment deployment. GitHub Environment protection is the approval gate; a Discord incoming webhook itself cannot provide a secure interactive approval button.

## Limitations in this first release
- Static HTML/CSS/JS with optional Tailwind CDN only; Next.js generation is not implemented yet.
- TTFB <200ms is a strict preview gate and may fail due to hosting/network variability; a failed gate blocks production.
- This workflow does not send the final link to the client or accept payment/contract terms. Boss reviews the production run and shares the final source/live URL with the client.
- Client requirements must not include secrets, credentials, or sensitive personal data.
