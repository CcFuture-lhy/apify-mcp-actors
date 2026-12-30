# B2B Website Email, Contact, Tech Stack & Lead Audit Scraper

Fast, low-memory (**256 MB**, zero headless browser) **website email extractor, contact scraper, tech stack detector, and redesign lead qualifier** built for **Clay, n8n, Make, web agencies, SDR teams, and AI Agents (Apify MCP Server)**.

## What It Extracts Per Website
- **Verified Contact Details**: Deduplicated business emails (`mailto:` + page scan, filtering image/placeholder noise), phone numbers, and clickable `tel:` link verification (flags unclickable or malformed/truncated phone links).
- **Social Profiles**: LinkedIn, Facebook, Instagram, X/Twitter, YouTube, TikTok.
- **Tech Stack Detection**: WordPress, Shopify, Wix, Squarespace, Webflow, GoDaddy Website Builder, React/Next.js, Cloudflare, GA4, GTM, Meta Pixel, HubSpot, Calendly, UserWay overlays.
- **Redesign Opportunity Score (`0–100`) & Sales Pitch Hooks**: Automatically detects missing HTTPS, missing mobile viewport meta, missing `<h1>`, bloated `>120`-char SEO `<title>` tags, missing online booking/lead `<form>`, stale copyright years (`<= 2024`), and outputs a prioritized `hot` / `warm` / `low` lead rating + specific `detected_issues` ready for personalized outreach.

## Pay-Per-Event Pricing (Predictable & High-Margin)
- **Actor start**: `$0.001`
- **Website enriched & audited**: `$0.004` (`$4.00 / 1,000` websites — platform compute included!)

## Dual-Mode MCP Server
Run directly as a zero-dependency stdio MCP server for Claude Desktop, Cursor, or Antigravity:
```bash
python -m src.mcp_server
```
Exposes `enrich_b2b_website` and `enrich_b2b_websites_batch`.
