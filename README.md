<div align="center">

# FreshersBridge

**Verified off-campus jobs, internships, career guides, and ATS tools for freshers & 2024–2026 graduates.**

[![Live Site](https://img.shields.io/badge/Live-freshersbridge.in-0EA5E9?style=for-the-badge&logo=vercel&logoColor=white)](https://freshersbridge.in)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Supabase](https://img.shields.io/badge/Supabase-Postgres-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com)
[![Python](https://img.shields.io/badge/Scraper-Python_3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org)

</div>

---

## Overview

**FreshersBridge** ([freshersbridge.in](https://freshersbridge.in)) is a production full-stack career platform built for entry-level engineers and recent graduates in India. It combines a fast Next.js 16 web application, client-side resume/ATS utilities, a decoupled Python + AI job ingestion pipeline, and automated SEO and distribution workflows.

---

## Key Features

- **Jobs & Internships Portal:** Dedicated views for freshers jobs, internships, companies, career guides, and admin management (`/admin`).
- **Career & Resume Tools:** Client-side PDF generation and resume tooling built with `jsPDF`, `html2canvas`, and `pdfjs-dist`, plus ATS analytics and resume-tailoring APIs.
- **Decoupled AI Job Scraper (`scraper/`):** Aggregates entry-level listings across LinkedIn, Indeed India, Instahyre, Shine, Naukri, Foundit, and tech job boards, then filters and normalizes them with **Google Gemini Flash** (multi-layer fallback) enforcing `<= 1 year` experience and 2024–2026 graduate eligibility.
- **Automated Operations (7 GitHub Actions Workflows):** Scheduled scraping & auto-publishing, Google Search Console sync, SEO keyword mining, rank tracking, student outreach, and social media workflows.
- **Technical SEO Built In:** Dynamic `sitemap.ts`, `robots.ts`, `feed.xml`, and `llms.txt` endpoints.
- **Multi-Target Deployment:** Production-ready for **Vercel** and **Cloudflare Workers / OpenNext** (`wrangler.jsonc`, `open-next.config.ts`).

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript 5, Tailwind CSS v4, Framer Motion, Lucide React |
| **Backend & DB** | Next.js Route Handlers & Server Actions, Supabase (PostgreSQL) |
| **PDF / Resume Tools** | `pdfjs-dist`, `jspdf`, `html2canvas` |
| **Scraper & Automation** | Python 3.11, Google Gemini Flash API, GitHub Actions |
| **Hosting & Edge** | Vercel (`freshersbridge.in`), Cloudflare OpenNext / Wrangler |

---

## Project Structure

```text
freshersbridge/
├── .github/workflows/       # 7 scheduled automation workflows
├── data/                    # Runtime reports, SEO insights & automation state
├── public/                  # Static assets
├── scraper/                 # Decoupled Python job scraper & AI normalizer
│   ├── ai_normalizer.py
│   └── README.md
├── scripts/                 # Maintenance & utility scripts
├── src/
│   ├── app/                 # Next.js App Router pages, SEO routes & API routes
│   ├── components/          # Reusable UI components
│   ├── lib/                 # Database clients, helpers & utilities
│   └── types/               # TypeScript types
├── supabase/                # Database configuration & SQL assets
├── DEPLOYMENT.md            # Vercel & custom domain setup guide
├── SUPABASE_SETUP.md        # Database schema & category seeding guide
├── next.config.ts
├── open-next.config.ts
└── wrangler.jsonc
```

---

## API Routes

| Route | Purpose |
|---|---|
| `/api/admin/jobs/bulk` | Bulk job ingestion endpoint (protected by `ADMIN_ACCESS_KEY`) |
| `/api/analytics/ats` | ATS resume check analytics |
| `/api/contact` | Contact form submissions |
| `/api/jobs/view` | Job view counter tracking |
| `/api/newsletter/subscribe` | Newsletter subscription handler |
| `/api/resume/tailor` | Resume tailoring endpoint |

---

## Environment Variables

> **Security Note:** Never commit `.env`, `.env.local`, API keys, service account JSONs, or hardcoded fallback secrets. Store production secrets strictly in **Vercel Environment Variables** and **GitHub Actions Repository Secrets**.

### 1. Core Web App (`.env.local` & Vercel — Required)

| Variable | Required | Description |
|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Yes | Supabase project URL (`https://<project-ref>.supabase.co`) |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Yes | Supabase public anon key (protected by Row-Level Security) |
| `ADMIN_ACCESS_KEY` | Yes | Strong secret key protecting `/admin` and `/api/admin/jobs/bulk` |

### 2. Job Scraper & AI Normalization (GitHub Secrets — Required for Automation)

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Google Gemini API key for job normalization and filtering |
| `FRESHERSBRIDGE_API_URL` | Yes | Production bulk-ingest endpoint (`https://freshersbridge.in/api/admin/jobs/bulk`) |
| `SUPABASE_URL` | Optional | Alias fallback if `NEXT_PUBLIC_SUPABASE_URL` is not set |
| `SUPABASE_ANON_KEY` | Optional | Alias fallback if `NEXT_PUBLIC_SUPABASE_ANON_KEY` is not set |

### 3. Distribution, Outreach & SEO Automation (GitHub Secrets — Optional)

| Variable | Group | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram | Bot token for automated channel job posts |
| `TELEGRAM_CHANNEL_ID` | Telegram | Target Telegram channel ID |
| `EVOLUTION_API_URL` | WhatsApp | Base URL of your Evolution API instance |
| `EVOLUTION_API_KEY` | WhatsApp | Secret API key for Evolution API authentication |
| `WHATSAPP_GROUP_ID` | WhatsApp | Target WhatsApp group identifier |
| `OUTREACH_EMAIL` | Outreach | Sender email address for student outreach |
| `OUTREACH_APP_PASSWORD` | Outreach | App-specific SMTP password for sender account |
| `GSC_SERVICE_ACCOUNT_KEY` | SEO | Google Search Console service account JSON (stringified) |
| `YOUTUBE_CLIENT_SECRET_JSON` | Social | YouTube OAuth client secret JSON |
| `YOUTUBE_TOKEN_JSON` | Social | YouTube OAuth refresh token JSON |
| `META_ACCESS_TOKEN` | Social | Meta Graph API access token (Instagram/Facebook Reels) |
| `INSTAGRAM_ACCOUNT_ID` | Social | Instagram Business account ID |
| `FACEBOOK_PAGE_ID` | Social | Facebook Page ID |

### Sample `.env.local` Template

```env
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
ADMIN_ACCESS_KEY=your_strong_random_admin_key
```

---

## Local Development

### Prerequisites
- Node.js `20+` and `npm`
- Python `3.11+` *(only if running the decoupled scraper)*
- A Supabase project configured with [`SUPABASE_SETUP.md`](./SUPABASE_SETUP.md)

### 1. Run the Next.js Web App

```bash
git clone https://github.com/VinayJadhav163/freshersbridge.git
cd freshersbridge
npm install
# Create .env.local using the sample template above
npm run dev
```

Open `http://localhost:3000`.

### 2. Build & Verify

```bash
npm run lint
npm run build
```

### 3. Run the Python Scraper (Optional)

```bash
pip install -r scraper/requirements.txt
python scraper/main.py
```

See [`scraper/README.md`](./scraper/README.md) for scraper-specific setup and pipeline details.

---

## Automation Workflows

| Workflow | Schedule (UTC) | Purpose |
|---|---|---|
| `job_scraper.yml` | 3x daily (`02:35, 07:35, 13:35`) | Scrapes, verifies & publishes freshers jobs + broadcasts |
| `daily_student_outreach.yml` | Scheduled | Automated student outreach updates |
| `gsc_performance_sync.yml` | Weekly (Tue `04:22`) | Syncs Google Search Console analytics |
| `seo_keyword_miner.yml` | Weekly (Sun `02:14`) | Mines target freshers job keywords |
| `seo_rank_tracker.yml` | Weekly (Mon `03:24`) | Tracks search ranking changes |
| `daily_youtube_shorts.yml` | Manual / Pause-ready | Generates & publishes Shorts/Reels |
| `youtube_comment_responder.yml` | Manual / Pause-ready | Auto-replies to comments with job links |

---

## Deployment

- **Vercel (Primary):** See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for Vercel setup and custom domain DNS configuration for `freshersbridge.in`.
- **Cloudflare Workers (OpenNext):**
  ```bash
  npm run cf:build
  npm run cf:preview
  npm run cf:deploy
  ```

---

## Author

**Vinay Jadhav** — Full-Stack Software Developer & Data Automation  
[LinkedIn](https://www.linkedin.com/in/vinayjadhav163) · [GitHub](https://github.com/VinayJadhav163) · [Live Site](https://freshersbridge.in) · `jadhavvinay163@gmail.com`
