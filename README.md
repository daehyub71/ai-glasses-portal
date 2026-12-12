# AI Glasses Portal (ai-glasses-portal)

[한국어](README_KO.md)

A free public portal that gathers AI glasses information in one place. The site is in Korean. It covers products sold in Korea, upcoming launches, overseas-only products, a map of stores where you can buy or try the glasses (Seoul metropolitan area first), official prices with links to price comparison sites, and more.

**Live:** https://ai-glasses-portal.50vibelog.workers.dev
**GitHub:** https://github.com/daehyub71/ai-glasses-portal

![Home](docs/images/screen-home.png)

## Features

- **Store map (main page)** — Where to buy or try AI glasses. Seoul metropolitan area first. Stores come from official sources only: chain store locators, manufacturers' store lists, and press releases (for example, Samsung Newsroom names Gentle Monster stores and Samsung stores for trying the Samsung × Gentle Monster glasses). Each store shows its status per product (try confirmed · buy confirmed · being checked) with a source link. Coordinates come only from the public address database of the Ministry of the Interior and Safety.
- **Domestic products** — Products sold in Korea, with a spec table of the main five specs plus links to the source.
- **Upcoming launches** — Launch plans and news on products not yet on sale, each marked as an official announcement, press report, or rumor.
- **Overseas-only products** — Products sold abroad only, with an estimate of direct-purchase cost (duty shown as 0% or 8% cases, marked as estimates).
- **Compare** — Representative products by category side by side.
- **Recommend** — Pick by conditions, or get suggestions from a few questions.
- **Feature table** — Which functions work in Korea.
- **Prices** — Official prices and links to price comparison search. Prices collected from comparison sites are not published.
- **Videos** — Gathered review videos.
- **News** — Items from official media RSS feeds, each with a one-line AI summary.
- **Search interest** — Search interest trend from Naver DataLab.
- **Store reports** — Visitors can report a store. A report appears at once as "제보 · 미확인" (reported, unverified) and its marker changes when confirmed.

| Store map | Compare |
|---|---|
| ![Store map](docs/images/screen-stores.png) | ![Compare](docs/images/screen-compare.png) |

## Principles

- Specs, prices, stores, and launch dates are not shown without a source link and a check date. When unknown, the page says "확인 중" (being checked).
- Coordinates come only from the public address database. Nothing else is used for them.
- Prices gathered from comparison sites are kept private. Only the personal target-price alert uses them, and that data stays outside the repository.
- Product photos are loaded from the manufacturer's servers and are not stored in the repository.
- The background photos are AI-generated, and the site says so on screen.

## Data flow

```
official sources ─┐
news RSS / APIs ──┼─> pipeline/ (standard library only) ─> data/*.json ─> web/ (Next.js static export)
browser (ego lite)┘                                                          │
                                                   Worker + D1 (store reports) ◀┘
```

- `pipeline/` — Collection and processing CLI: news, price links, direct-purchase cost, videos, search interest, stores.
- `watch/` — Private personal price watch and alerts. Not part of the public site.
- `data/` — JSON files the site reads.
- `sources/` — Store source settings.
- `web/` — Next.js 16 static export with TypeScript, Tailwind v4, and react-leaflet. `web/worker/` is the Cloudflare Worker report API with D1.

Browser collection is used only where there is no API, through ego lite (human-like pace, with no login or CAPTCHA bypass).

## Automation

macOS launchd runs two jobs:

| When | What |
|---|---|
| Daily 07:30 | News · price links · direct-purchase cost · personal price watch |
| Saturday 11:00 | Videos · search interest · trend notes · stores |

If the working tree has uncommitted changes, the run is skipped. If verification fails, the data goes back to yesterday's version and a notification is sent.

## Deployment

Cloudflare Workers static assets, a Worker for the report API, and D1. Connected to GitHub for automatic deploys. Security headers (including CSP) are in `web/public/_headers`.

## Run locally

Requires Python 3.11+ and Node 20.9+.

```bash
# pipeline (standard library at runtime; dev tools in requirements-dev.txt)
python3 -m venv venv && venv/bin/pip install -r requirements-dev.txt

# web
cd web
npm ci
npm run dev
```

Checks: `scripts/verify.sh` runs ruff, mypy, pytest, data checks, coordinate checks, and then the web lint, typecheck, test, and build.

## Environment variables

Keep `.env` outside version control.

| Name | Purpose |
|---|---|
| `NAVER_HUB_CLIENT_ID`, `NAVER_HUB_CLIENT_SECRET` | Search interest trend (Naver DataLab) |
| `ANTHROPIC_API_KEY` | Summary fallback path |
| `NEXT_PUBLIC_CARTO_KEY` (web build) | Map tiles. Without it, OSM grayscale is used |
| `NEXT_PUBLIC_TURNSTILE_SITE_KEY` (web build) | Report form. Without it, the form shows "준비 중" (in preparation) |

Worker secrets `TURNSTILE_SECRET` and `RATE_SALT` are set with `wrangler secret`.

## Tests

pytest · vitest

## Structure

```
pipeline/   standard-library collection and processing CLI
watch/      private personal price watch (not public)
data/       JSON read by the site
sources/    store source settings
web/        Next.js 16 static site, web/worker/ report API (Cloudflare Worker + D1)
scripts/    verify.sh, daily_update.sh, weekly_update.sh, install_launchd.sh, reports_admin.py
docs/       SPEC · PLAN · DESIGN · TASKS · SCHEMA · MEASURE (Korean)
```

## License

MIT
