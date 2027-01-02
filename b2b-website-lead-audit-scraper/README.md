# B2B Website Email, Contact, Tech Stack & Lead Audit Scraper

[![Apify Store](https://img.shields.io/badge/Apify%20Store-ccfuture--studio%2Fb2b--website--lead--audit--scraper-00C266?logo=apify)](https://apify.com/ccfuture-studio/b2b-website-lead-audit-scraper)
[![MCP Compatible](https://img.shields.io/badge/MCP-Claude%20%7C%20Cursor%20%7C%20Windsurf-6366F1)](#connect-via-mcp-claude-desktop-cursor-windsurf)

Fast, ultra-low-memory (`256 MB`, zero headless browser) **B2B website email extractor, contact scraper, tech stack detector, and website redesign lead qualifier** built for **Clay, n8n, Make, web agencies, outbound SDR teams, and AI Agents** — running natively as **both an Apify Store Actor** and a **zero-dependency stdio MCP Server**.

---

## The Problem: Raw Lead Lists Lack Verified Contacts & Personalization Hooks

Outbound agencies and AI SDR workflows often start with a raw list of company URLs (from Google Maps, directories, or CRM exports) and waste hours manually clicking `/contact` pages, filtering out junk emails (`icon@2x.png`, `example@domain.com`), checking what CMS or analytics stack the prospect uses, and figuring out *why* the business needs a redesign or SEO upgrade.

## The Solution: Contact Enrichment + Tech Stack + 0–100 Redesign Lead Score

In one fast, polite HTTP crawl (homepage + internal `/contact` and `/about` pages), this Actor & MCP Server extracts:

1. **Verified Contact Details** — Deduplicated public business emails (`mailto:` + page scan with automatic image/placeholder noise filtering), `primary_email` ranking, phone numbers, and **clickable `tel:` link verification** (flags unclickable or malformed phone links).
2. **Social Profiles** — LinkedIn, Facebook, Instagram, X/Twitter, YouTube, and TikTok URLs.
3. **Tech Stack Detection** — WordPress, Shopify, Wix, Squarespace, Webflow, GoDaddy Website Builder, React/Next.js, Cloudflare, Google Analytics 4, Google Tag Manager, Meta Pixel, HubSpot, Calendly, and UserWay overlays.
4. **Redesign Opportunity Score (`0–100`) & Sales Pitch Hooks** — Detects missing HTTPS, missing mobile viewport meta, missing `<h1>`, bloated `>120`-char keyword-stuffed `<title>` tags, missing online lead/booking `<form>`, stale footer copyright years (`<= 2024`), and outputs a prioritized `hot` / `warm` / `low` `lead_priority` plus exact `detected_issues` ready for personalized cold outreach.

---

## Connect via MCP (Claude Desktop, Cursor, Windsurf)

### Option A: Hosted Cloud MCP via Apify (`https://mcp.apify.com`) — Zero Local Install

Add this to **Claude Desktop**, **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`~/.codeium/windsurf/mcp_config.json`):

```json
{
  "mcpServers": {
    "apify-b2b-lead-audit": {
      "type": "http",
      "url": "https://mcp.apify.com/?tools=ccfuture-studio/b2b-website-lead-audit-scraper"
    }
  }
}
```

### Option B: Local Zero-Dependency Stdio MCP Server

```bash
git clone https://github.com/CcFuture-lhy/apify-mcp-actors.git
cd apify-mcp-actors/b2b-website-lead-audit-scraper
pip install -r requirements.txt
```

**Claude Desktop** (`claude_desktop_config.json`), **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`mcp_config.json`):

```json
{
  "mcpServers": {
    "b2b-website-lead-audit-scraper": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/b2b-website-lead-audit-scraper"
    }
  }
}
```

### Exposed MCP Tools

| Tool Name | Purpose | Key Parameters |
|---|---|---|
| `enrich_b2b_website` | Extract emails, phones, social links, tech stack, and redesign opportunity score for 1 company | `url`, `crawlContactPages=true`, `maxPagesPerSite=3` |
| `enrich_b2b_websites_batch` | Batch-enrich and qualify up to 20 company websites in one call | `urls`, `maxPagesPerSite=2` |

---

## High-Value B2B Use Cases

- **Web Design, SEO & CRO Agencies**: Feed local service business URLs (roofers, law firms, dentists, HVAC) to surface `hot` redesign leads with exact conversion flaws (`missing tel: links`, `2019 copyright`, `no mobile viewport`, `GoDaddy Builder`).
- **Clay / n8n / Make Enrichment Pipelines**: Enrich CRM domains with verified business emails, tech stacks, and dynamic first-line outreach hooks at `$4.00 / 1,000` websites.
- **AI SDR & Outbound Agents**: Let Claude or Cursor audit a prospect's live site in real time before drafting a hyper-relevant cold email.

---

## Pay-Per-Event (PPE) Pricing on Apify Store

| Event Name | Description | Suggested Price (USD) |
|---|---|---|
| `apify-actor-start` | Flat run initialization | `$0.001` |
| `website-enriched` | Per website crawled, enriched & scored (compute included) | `$0.004` |

*Cost example:* Enriching and scoring **1,000 B2B prospect websites** costs just **`$4.001`**.

---

## Sample Input & Output

### Example Input

```json
{
  "urls": [
    "https://proroofingboston.com",
    "https://restonlaw.com"
  ],
  "crawlContactPages": true,
  "maxPagesPerSite": 3,
  "timeoutSeconds": 12
}
```

### Example Output (from Live Run)

```json
{
  "input_url": "https://restonlaw.com",
  "final_url": "https://restonlaw.com/",
  "domain": "restonlaw.com",
  "http_status": 200,
  "pages_crawled": [
    "https://restonlaw.com/",
    "https://restonlaw.com/contact-us/",
    "https://restonlaw.com/about-us/"
  ],
  "primary_email": "info@restonlaw.com",
  "emails": [
    "info@restonlaw.com",
    "rpalbrecht@restonlaw.com",
    "jbonello@restonlaw.com"
  ],
  "phones": ["703 483-2810", "703-264-2226"],
  "social_links": {
    "linkedin": "https://www.linkedin.com/company/restonlaw",
    "facebook": "https://www.facebook.com/profile.php?id=100087233434953",
    "x_twitter": "https://twitter.com/RestonLawGroup"
  },
  "tech_stack": ["Cloudflare", "Google Analytics 4", "WordPress"],
  "forms_detected": 5,
  "has_mobile_viewport": true,
  "h1_count": 60,
  "copyright_year": 2026,
  "redesign_opportunity_score": 15,
  "lead_priority": "low",
  "detected_issues": [
    "Overly long keyword-stuffed <title> tag (3736 chars)"
  ],
  "audited_at": "2026-12-30T15:35:40.676302+00:00"
}
```

See [`sample_output.json`](./sample_output.json) for full live-verified dataset records.

## Local CLI & Tests

```bash
# Run CLI enrichment
python -m src https://proroofingboston.com https://restonlaw.com --out sample_output.json

# Run unit & MCP JSON-RPC tests
python -m unittest discover -s tests -v
```
