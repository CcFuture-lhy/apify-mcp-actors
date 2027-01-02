# Agentic Web & AI-Discovery Readiness Auditor (`A2A`, `MCP`, `llms.txt` & `robots.txt`)

[![Apify Store](https://img.shields.io/badge/Apify%20Store-ccfuture--studio%2Fagent--web--readiness--auditor-00C266?logo=apify)](https://apify.com/ccfuture-studio/agent-web-readiness-auditor)
[![MCP Compatible](https://img.shields.io/badge/MCP-Claude%20%7C%20Cursor%20%7C%20Windsurf-6366F1)](#connect-via-mcp-claude-desktop-cursor-windsurf)

Audit any public website in seconds for **AI-agent & Generative Engine Optimization (GEO) readiness** — zero headless browser required, zero CAPTCHAs, ultra-low memory (`256 MB`), running natively as **both an Apify Store Actor** and a **zero-dependency stdio MCP Server**.

---

## The Problem: Why Traditional SEO Audits Miss AI Agents

Legacy SEO crawlers check meta tags and page speed, leaving teams blind to how autonomous agents (`Claude`, `ChatGPT`, `Perplexity`, `Gemini`, `Cursor`, and Google A2A ecosystems) actually discover, parse, and trust a domain:

- Missing `/.well-known/agent.json` or `/.well-known/mcp.json` prevents automated agent discovery.
- Missing or malformed `/llms.txt` forces LLM fetchers to parse noisy HTML instead of curated Markdown.
- Misconfigured `/robots.txt` rules accidentally block search bots (`OAI-SearchBot`, `PerplexityBot`, `Claude-Web`) while trying to limit training crawlers (`GPTBot`, `ClaudeBot`, `Google-Extended`).
- Client-rendered JS-only SPA shells return blank content to headless-free LLM web fetchers.

## The Solution: 5-Pillar Agentic Readiness Score (`0–100`) + Starter Artifacts

This Actor and MCP Server audits five distinct discovery and trust layers in a single lightweight HTTP pass:

1. **Agent Protocol Discovery (`25 pts`)** — Checks `/.well-known/agent.json`, `/.well-known/agent-card.json` (Google A2A), `/.well-known/mcp.json`, `/.well-known/mcp/server-card.json`, `/.well-known/ai-plugin.json`, and `/.well-known/security.txt`.
2. **LLM Content & Markdown Readiness (`25 pts`)** — Validates `/llms.txt` & `/llms-full.txt` against `llmstxt.org` structure (H1 title, blockquote summary, H2 sections, Markdown links, estimated token count, and HTML-404 false-positive filtering).
3. **16-Bot AI Crawler Policy Matrix (`20 pts`)** — Evaluates RFC 9309 `robots.txt` precedence across 16 major bots (`GPTBot`, `OAI-SearchBot`, `ChatGPT-User`, `ClaudeBot`, `Claude-Web`, `anthropic-ai`, `PerplexityBot`, `Google-Extended`, `Googlebot`, `Applebot-Extended`, `Meta-ExternalAgent`, `Amazonbot`, `Bytespider`, `CCBot`, `DuckAssistBot`, `cohere-ai`) and classifies the domain (`open_to_ai`, `search_only_no_training`, `selective`, `blocked`).
4. **Semantic Structure & Fetcher Signal (`15 pts`)** — Checks `sitemap.xml`, `Schema.org` JSON-LD types, OpenGraph & canonical tags, RSS/Atom feeds, and flags **JS-only SPA shells**.
5. **Trust & HTTP Security Posture (`15 pts`)** — Verifies HTTPS enforcement + `HSTS`, `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`.

**Automated Remediation Engine**: Enable `generateArtifacts: true` to synthesize ready-to-commit `/llms.txt` and `/.well-known/agent.json` starter files directly from each site's live metadata.

---

## Connect via MCP (Claude Desktop, Cursor, Windsurf)

### Option A: Hosted Cloud MCP via Apify (`https://mcp.apify.com`) — Zero Local Install

Add this to **Claude Desktop**, **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`~/.codeium/windsurf/mcp_config.json`):

```json
{
  "mcpServers": {
    "apify-agent-web-readiness": {
      "type": "http",
      "url": "https://mcp.apify.com/?tools=ccfuture-studio/agent-web-readiness-auditor"
    }
  }
}
```

> Apify's hosted MCP server handles OAuth sign-in automatically in Claude Desktop, Cursor, and Windsurf (or accepts `Authorization: Bearer <APIFY_TOKEN>`).

### Option B: Local Zero-Dependency Stdio MCP Server

```bash
git clone https://github.com/CcFuture-lhy/apify-mcp-actors.git
cd apify-mcp-actors/agent-web-readiness-auditor
pip install -r requirements.txt
```

**Claude Desktop** (`claude_desktop_config.json`), **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`mcp_config.json`):

```json
{
  "mcpServers": {
    "agent-web-readiness-auditor": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/agent-web-readiness-auditor"
    }
  }
}
```

### Exposed MCP Tools

| Tool Name | Purpose | Key Parameters |
|---|---|---|
| `audit_domain_agent_readiness` | Full 5-pillar readiness audit + optional starter `llms.txt` & `agent.json` | `url`, `generate_artifacts=false`, `timeout_seconds=12` |
| `audit_domains_batch` | Concurrent benchmark audit of up to 25 domains | `urls`, `generate_artifacts=false`, `concurrency=5` |
| `check_ai_crawler_policy` | Fast 16-bot `/robots.txt` AI policy matrix + `llms.txt` check | `url` |

---

## High-Value B2B Use Cases

- **GEO / SEO & AI-Readiness Agencies**: Bulk-audit 50–500 prospect domains in Clay, n8n, or Make to spot missing `llms.txt` / A2A cards and deliver instant branded scorecards.
- **DevRel & SaaS Product Teams**: Monitor documentation sites in CI/CD so docs remain cleanly indexable by ChatGPT Search, Claude, and Perplexity.
- **AI Agent Marketplaces & Procurement**: Verify whether partner domains publish valid A2A Agent Cards or MCP discovery endpoints before integration.

---

## Pay-Per-Event (PPE) Pricing on Apify Store

| Event Name | Description | Suggested Price (USD) |
|---|---|---|
| `apify-actor-start` | Flat run initialization | `$0.001` |
| `domain-audit` | Full 5-pillar readiness audit per domain | `$0.005` |
| `artifact-bundle` | Auto-generated `llms.txt` + `agent.json` drafts per domain (optional) | `$0.010` |

*Cost example:* Auditing 100 prospect domains (without artifact generation) costs just **`$0.501`**.

---

## Sample Input & Output

### Example Input

```json
{
  "urls": [
    "https://docs.anthropic.com",
    "https://stripe.com",
    "https://apify.com"
  ],
  "generateArtifacts": true,
  "concurrency": 5,
  "timeoutSeconds": 12
}
```

### Example Output (Abbreviated from Live Run)

```json
{
  "domain": "apify.com",
  "origin": "https://apify.com",
  "audited_at": "2026-12-30T09:56:01.054701+00:00",
  "reachable": true,
  "http_status": 200,
  "overall_score": 80,
  "grade": "B",
  "pillars": {
    "agent_protocols": { "score": 14, "max": 25 },
    "llm_content": { "score": 20, "max": 25 },
    "ai_crawler_policy": { "score": 20, "max": 20 },
    "semantic_structure": { "score": 15, "max": 15 },
    "security_posture": { "score": 11, "max": 15 }
  },
  "protocol_discovery": {
    "a2a_agent_card": { "present": false, "status_code": 404 },
    "mcp_server_card": { "present": true, "status_code": 200 },
    "security_txt": { "present": true, "status_code": 200 }
  },
  "llms_txt": {
    "present": true,
    "valid_spec": true,
    "h2_sections_count": 9,
    "markdown_links_count": 75,
    "estimated_tokens": 3153
  },
  "ai_crawler_policy": {
    "policy_tier": "open_to_ai",
    "allowed_bots_count": 16,
    "blocked_bots_count": 0
  },
  "remediations": [
    {
      "priority": "high",
      "pillar": "agent_protocols",
      "action": "Publish a Google A2A Agent Card at /.well-known/agent.json so autonomous agents can discover your capabilities."
    }
  ]
}
```

See [`sample_output.json`](./sample_output.json) for a full live-verified dataset.

## Local CLI & Tests

```bash
# Run CLI audit
python -m src --urls https://docs.anthropic.com https://stripe.com --output sample_output.json

# Run unit & MCP JSON-RPC tests
python -m pytest tests -v
```
