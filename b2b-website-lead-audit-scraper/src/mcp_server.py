"""Zero-dependency Stdio MCP Server for B2B Website Contact, Tech Stack & Lead Audit Scraper."""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from .enricher import enrich_and_audit_website

TOOLS = [
    {
        "name": "enrich_b2b_website",
        "description": "Extract verified public emails, phones, social profiles, CMS/analytics tech stack, SEO/UX flaws, and a 0-100 Redesign Opportunity Score from a company website.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Company website URL or domain"},
                "crawlContactPages": {"type": "boolean", "default": True},
                "maxPagesPerSite": {"type": "integer", "default": 3, "minimum": 1, "maximum": 5},
            },
            "required": ["url"],
        },
    },
    {
        "name": "enrich_b2b_websites_batch",
        "description": "Batch-enrich and score up to 20 company websites for sales outreach, Clay/n8n enrichment, or agency redesign prospecting.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "urls": {"type": "array", "items": {"type": "string"}},
                "maxPagesPerSite": {"type": "integer", "default": 2, "minimum": 1, "maximum": 5},
            },
            "required": ["urls"],
        },
    },
]


async def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    rid = req.get("id")
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "b2b-website-lead-audit-scraper", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {}) or {}
        try:
            if name == "enrich_b2b_website":
                data = await enrich_and_audit_website(
                    args["url"],
                    crawl_contact_pages=bool(args.get("crawlContactPages", True)),
                    max_pages_per_site=int(args.get("maxPagesPerSite", 3)),
                )
            elif name == "enrich_b2b_websites_batch":
                urls = list(args.get("urls", []))[:20]
                data = [
                    await enrich_and_audit_website(u, max_pages_per_site=int(args.get("maxPagesPerSite", 2)))
                    for u in urls
                ]
            else:
                return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(data, indent=2, ensure_ascii=False)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
            }
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        resp = asyncio.run(handle_request(req))
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
