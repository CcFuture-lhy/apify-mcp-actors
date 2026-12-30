# Apify Store & MCP Monetizable Developer Tools ("AI Selling to AI")

Two production-ready, zero-CAPTCHA, 100%-public-data **dual-mode Apify Actors + stdio MCP Servers** targeting high-willingness-to-pay 2026–2027 B2B and AI-agent developer workflows.

| Actor / MCP Server | Data Sources (100% Public, Zero API Key) | Target B2B Buyers | Suggested PPE Pricing |
|---|---|---|---|
| [`agent-web-readiness-auditor`](./agent-web-readiness-auditor) | Live domain root, `/.well-known/agent.json`, `/.well-known/mcp.json`, `/llms.txt`, `/robots.txt` (16 AI bots), `sitemap.xml`, HTML/JSON-LD, HTTP security headers | GEO/SEO agencies, SaaS DevRel teams, AI lead-gen workflows (Clay/n8n/Make) | `$0.005` / domain audit + `$0.010` / starter artifact bundle |
| [`biopharma-regulatory-intel`](./biopharma-regulatory-intel) | `ClinicalTrials.gov API v2`, `openFDA Drugs@FDA`, `openFDA Enforcement (Recalls)`, `openFDA FAERS` | Biotech equity research, pharma BD, pharmacovigilance & health-tech AI agents | `$0.015` / 4-source drug dossier; `$0.003` / catalyst screen item |

## Architecture Highlights

- **Dual-Mode Execution**: Every package runs natively on **Apify Cloud** (`apify/actor-python:3.12` + `Actor.charge()` Pay-Per-Event billing) **AND** locally as a **zero-dependency stdio JSON-RPC 2.0 MCP Server** for Claude Desktop, Cursor, Windsurf, and Antigravity.
- **Ultra-High Gross Margin**: Zero headless browser, 256 MB minimum memory, async `httpx` concurrency — compute cost is fractions of a tenth of a cent per event.
- **Compliant & Resilient**: Uses public standards (`robots.txt`, `llms.txt`, `.well-known/*`) and official U.S. federal JSON APIs (`clinicaltrials.gov`, `api.fda.gov`). Zero CAPTCHA bypassing, zero anti-bot fragility.

## 60-Second Publish to Apify Store

```powershell
.\publish_to_apify.ps1
```

The script verifies `apify-cli`, logs into your Apify account (if not already authenticated), pushes both Actors to your Apify account, and prints the exact Apify Console **Monetization (Pay-Per-Event)** checklist to go live in USD.

## Quick Local Verification

```powershell
# Run all automated tests
python -m pytest agent-web-readiness-auditor/tests biopharma-regulatory-intel/tests -v

# Run live CLI demos
python -m src --urls https://docs.anthropic.com https://stripe.com --output sample_output.json  # inside agent-web-readiness-auditor
python -m src --drugs semaglutide pembrolizumab --output sample_output.json                     # inside biopharma-regulatory-intel
```
