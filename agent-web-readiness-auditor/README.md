# Agentic Web & AI-Discovery Readiness Auditor (A2A, MCP, `llms.txt` & Security)

Audit any public website in seconds for **2026–2027 AI-agent & Generative Search readiness** — zero headless browser required, zero CAPTCHAs, ultra-low memory (256 MB), built for **both Apify Store Pay-Per-Event (PPE)** and **native MCP (Model Context Protocol)** agents.

## Why This Actor?

Most GEO/SEO checkers only look at `robots.txt` or `llms.txt`. Modern autonomous agents (Claude, ChatGPT, Perplexity, Gemini, Cursor, and Google A2A ecosystems) rely on **five distinct discovery & trust layers**:

1. **Agent Protocol Discovery (25 pts)** — Checks `/.well-known/agent.json`, `/.well-known/agent-card.json` (Google A2A), `/.well-known/mcp.json`, `/.well-known/mcp/server-card.json`, `/.well-known/ai-plugin.json`, and `/.well-known/security.txt`.
2. **LLM Content & Markdown Readiness (25 pts)** — Validates `/llms.txt` & `/llms-full.txt` against the `llmstxt.org` structure (H1 title, blockquote summary, H2 sections, Markdown links, token estimate, HTML-404 false-positive filtering).
3. **16-Bot AI Crawler Policy Matrix (20 pts)** — Evaluates RFC 9309 `robots.txt` precedence across 16 major bots (`GPTBot`, `OAI-SearchBot`, `ChatGPT-User`, `ClaudeBot`, `Claude-Web`, `anthropic-ai`, `PerplexityBot`, `Google-Extended`, `Googlebot`, `Applebot-Extended`, `Meta-ExternalAgent`, `Amazonbot`, `Bytespider`, `CCBot`, `DuckAssistBot`, `cohere-ai`) and classifies the domain (`open_to_ai`, `search_only_no_training`, `selective`, `blocked`).
4. **Semantic Structure & Fetcher Signal (15 pts)** — Checks `sitemap.xml`, `Schema.org` JSON-LD types, OpenGraph & canonical tags, RSS/Atom feeds, and flags **JS-only SPA shells** that blind headless-free LLM web fetchers.
5. **Trust & HTTP Security Posture (15 pts)** — Verifies HTTPS enforcement + `HSTS`, `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`.

**Bonus Remediation Engine**: Set `generateArtifacts: true` to automatically generate ready-to-commit `/llms.txt` and `/.well-known/agent.json` starter files from each site's live metadata.

## High-Value B2B Use Cases

- **GEO / SEO & AI-Readiness Agencies**: Bulk-audit 50–500 prospect domains in Clay, n8n, or Make to spot missing `llms.txt` / A2A cards and deliver instant branded scorecards.
- **DevRel & SaaS Product Teams**: Monitor documentation sites in CI/CD so docs remain cleanly indexable by ChatGPT Search, Claude, and Perplexity.
- **AI Agent Marketplaces & Procurement**: Verify whether partner domains publish valid A2A Agent Cards or MCP discovery endpoints before integration.

## Pay-Per-Event (PPE) Pricing

| Event Name | Description | Suggested Price (USD) |
|---|---|---|
| `apify-actor-start` | Flat run initialization | `$0.001` |
| `domain-audit` | Full 5-pillar readiness audit per domain | `$0.005` |
| `artifact-bundle` | Auto-generated `llms.txt` + `agent.json` drafts per domain (optional) | `$0.010` |

*Cost example:* Auditing 100 prospect domains (without artifact generation) costs just **`$0.501`** — under half a penny per domain.

## Example Input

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

## Example Output (Abbreviated)

```json
{
  "domain": "docs.anthropic.com",
  "overall_score": 68,
  "grade": "C",
  "pillars": {
    "agent_protocols": { "score": 0, "max": 25 },
    "llm_content": { "score": 25, "max": 25 },
    "ai_crawler_policy": { "score": 20, "max": 20 },
    "semantic_structure": { "score": 11, "max": 15 },
    "security_posture": { "score": 12, "max": 15 }
  },
  "llms_txt": {
    "present": true,
    "valid_spec": true,
    "h2_sections_count": 3,
    "markdown_links_count": 142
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

## Dual-Mode MCP Server (Claude Desktop / Cursor / Antigravity)

Run directly as a zero-dependency stdio MCP server:

```json
{
  "mcpServers": {
    "agent-web-readiness-auditor": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/path/to/agent-web-readiness-auditor"
    }
  }
}
```

Exposed MCP tools:
- `audit_domain_agent_readiness(url, generate_artifacts=false, timeout_seconds=12)`
- `audit_domains_batch(urls, generate_artifacts=false, concurrency=5)`
- `check_ai_crawler_policy(url)`

## Local CLI Usage

```bash
python -m src --urls https://docs.anthropic.com https://stripe.com --output sample_output.json
```
