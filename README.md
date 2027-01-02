# Apify MCP Actors — Dual-Mode Apify Cloud Actors & Stdio MCP Servers

[![Apify MCP Actors CI](https://github.com/CcFuture-lhy/apify-mcp-actors/actions/workflows/ci.yml/badge.svg)](https://github.com/CcFuture-lhy/apify-mcp-actors/actions/workflows/ci.yml)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-ccfuture-lhy-apify-mcp-actors-65ea2252/badge.svg)](https://www.tensorblock.co/mcp/servers/github-ccfuture-lhy-apify-mcp-actors-65ea2252)


Three production-ready, zero-CAPTCHA, 100%-public-data **dual-mode Apify Actors + lightweight Python (`httpx` + stdlib) stdio MCP Servers** (all 8 tools unified in root [`mcp_server.py`](./mcp_server.py) and [`Dockerfile`](./Dockerfile)) for AI agents (`Claude Desktop`, `Cursor`, `Windsurf`), Clay/n8n/Make workflows, and B2B developer pipelines.

| Actor / MCP Server | Apify Store | Public Data Sources (Zero API Key) | Exposed MCP Tools | Suggested PPE Pricing |
|---|---|---|---|---|
| [`agent-web-readiness-auditor`](./agent-web-readiness-auditor) | [Run on Apify](https://apify.com/ccfuture-studio/agent-web-readiness-auditor) | Live domain root, `/.well-known/agent.json`, `/.well-known/mcp.json`, `/llms.txt`, `/robots.txt` (16 AI bots), `sitemap.xml`, JSON-LD, HTTP security headers | `audit_domain_agent_readiness`, `audit_domains_batch`, `check_ai_crawler_policy` | `$0.005` / domain audit + `$0.010` / starter artifacts |
| [`biopharma-regulatory-intel`](./biopharma-regulatory-intel) | [Run on Apify](https://apify.com/ccfuture-studio/biopharma-regulatory-intel) | `ClinicalTrials.gov API v2`, `openFDA Drugs@FDA`, `openFDA Enforcement (Recalls)`, `openFDA FAERS` | `get_drug_regulatory_dossier`, `screen_clinical_catalysts`, `search_fda_recalls` | `$0.015` / 4-source drug dossier; `$0.003` / catalyst item |
| [`b2b-website-lead-audit-scraper`](./b2b-website-lead-audit-scraper) | [Run on Apify](https://apify.com/ccfuture-studio/b2b-website-lead-audit-scraper) | Public company homepages + `/contact` & `/about` pages (emails, phones, `tel:` checks, socials, tech stack, redesign score) | `enrich_b2b_website`, `enrich_b2b_websites_batch` | `$0.004` / website enriched & scored |

---

## Why Dual-Mode (Hosted Apify MCP + Local Stdio MCP)?

- **Zero-Setup Cloud MCP (`https://mcp.apify.com`)**: Connect all three tools to **Claude Desktop**, **Cursor**, or **Windsurf** in 10 seconds with no Python environment or local runtime needed.
- **Lightweight Local Stdio MCP (`python mcp_server.py` or `python -m src.mcp_server`)**: Run directly from this open-source repo over JSON-RPC 2.0 stdio with only `httpx` + Python standard library.
- **Ultra-Low Memory & Resilient**: Zero headless browser, `256 MB` minimum memory, SSRF-protected async `httpx` requests, and Apify Dataset Schema v1 (`dataset_schema.json`) views for clean tabular Console output.

---

## Quick Connect: Hosted MCP (`mcp.apify.com`) for Claude Desktop, Cursor & Windsurf

Connect all three Actors at once via Apify's official Streamable HTTP MCP server:

```json
{
  "mcpServers": {
    "apify-ccfuture-tools": {
      "type": "http",
      "url": "https://mcp.apify.com/?tools=ccfuture-studio/agent-web-readiness-auditor,ccfuture-studio/biopharma-regulatory-intel,ccfuture-studio/b2b-website-lead-audit-scraper"
    }
  }
}
```

## Quick Connect: Local Stdio MCP (Unified All-8-Tools Entrypoint)

Run all 8 tools at once from the repo root (or via `docker build -t apify-mcp-actors . && docker run -i apify-mcp-actors`):

```json
{
  "mcpServers": {
    "apify-mcp-actors": {
      "command": "python",
      "args": ["/absolute/path/to/apify-mcp-actors/mcp_server.py"]
    }
  }
}
```

Or run any individual sub-server standalone:

```json
{
  "mcpServers": {
    "agent-web-readiness-auditor": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/agent-web-readiness-auditor"
    },
    "biopharma-regulatory-intel": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/biopharma-regulatory-intel"
    },
    "b2b-website-lead-audit-scraper": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/b2b-website-lead-audit-scraper"
    }
  }
}
```

---

## Local Verification & Test Suite

Each Actor ships with mocked HTTP transport + MCP JSON-RPC 2.0 protocol tests:

```powershell
# 1. Agent Web Readiness Auditor
Push-Location agent-web-readiness-auditor; python -m pytest tests -v; Pop-Location

# 2. Biopharma Regulatory Intelligence
Push-Location biopharma-regulatory-intel; python -m pytest tests -v; Pop-Location

# 3. B2B Website Lead Audit Scraper
Push-Location b2b-website-lead-audit-scraper; python -m unittest discover -s tests -v; Pop-Location
```

## Deploy to Apify Store

```powershell
.\publish_to_apify.ps1
```

## License

MIT — see [`LICENSE`](./LICENSE).
