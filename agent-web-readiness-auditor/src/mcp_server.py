"""Zero-dependency MCP stdio JSON-RPC 2.0 server for Agentic Web & AI-Discovery Readiness Auditor.

Run with:
    python -m src.mcp_server
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from . import __version__
from .auditor import audit_domain, audit_domains_batch

SERVER_INFO = {
    "name": "agent-web-readiness-auditor",
    "version": __version__,
}

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "audit_domain_agent_readiness",
        "description": (
            "Run a complete 5-pillar Agentic Web & AI-Discovery readiness audit on a public website "
            "(Google A2A agent.json, MCP discovery cards, llms.txt/llms-full.txt, 16 AI crawler rules, "
            "Schema.org JSON-LD, SPA fetcher risk, HTTP security headers, and optional starter llms.txt + agent.json)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Public domain or URL to audit (e.g. https://docs.anthropic.com).",
                },
                "generate_artifacts": {
                    "type": "boolean",
                    "description": "Include ready-to-deploy starter llms.txt and /.well-known/agent.json drafts.",
                    "default": False,
                },
                "timeout_seconds": {
                    "type": "number",
                    "description": "HTTP timeout in seconds (3-30).",
                    "default": 12,
                },
            },
            "required": ["url"],
        },
    },
    {
        "name": "audit_domains_batch",
        "description": (
            "Audit up to 25 public websites concurrently and return a benchmarked array of "
            "Agentic Web Readiness scores, grades, protocol gaps, and remediation tasks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "urls": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of up to 25 public domains or URLs.",
                },
                "generate_artifacts": {
                    "type": "boolean",
                    "default": False,
                },
                "concurrency": {
                    "type": "integer",
                    "default": 5,
                },
            },
            "required": ["urls"],
        },
    },
    {
        "name": "check_ai_crawler_policy",
        "description": (
            "Inspect a domain's /robots.txt across 16 major AI training and search bots "
            "(GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, etc.) and classify its AI policy."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Public domain or URL to check.",
                }
            },
            "required": ["url"],
        },
    },
]


async def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "audit_domain_agent_readiness":
        url = str(arguments.get("url", "")).strip()
        if not url:
            raise ValueError("Missing required argument: url")
        result = await audit_domain(
            url,
            generate_artifacts=bool(arguments.get("generate_artifacts", False)),
            timeout_seconds=float(arguments.get("timeout_seconds", 12)),
        )
        return result

    if name == "audit_domains_batch":
        urls = arguments.get("urls") or []
        if not isinstance(urls, list) or not urls:
            raise ValueError("Argument 'urls' must be a non-empty list of URLs.")
        results = await audit_domains_batch(
            [str(u) for u in urls[:25]],
            generate_artifacts=bool(arguments.get("generate_artifacts", False)),
            concurrency=int(arguments.get("concurrency", 5)),
        )
        return {"count": len(results), "results": results}

    if name == "check_ai_crawler_policy":
        url = str(arguments.get("url", "")).strip()
        if not url:
            raise ValueError("Missing required argument: url")
        full = await audit_domain(url, generate_artifacts=False)
        return {
            "domain": full["domain"],
            "ai_crawler_policy": full["ai_crawler_policy"],
            "llms_txt_present": full["llms_txt"]["present"],
        }

    raise KeyError(f"Unknown tool: {name}")


async def process_jsonrpc_message(message: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single MCP JSON-RPC 2.0 request and return the response dict (or None for notifications)."""
    req_id = message.get("id")
    method = message.get("method", "")
    params = message.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS},
        }

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            payload = await handle_tool_call(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, indent=2, ensure_ascii=False),
                        }
                    ],
                    "structuredContent": payload,
                    "isError": False,
                },
            }
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": str(exc)},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


async def serve_stdio() -> None:
    """Line-delimited JSON-RPC 2.0 MCP server loop over stdin/stdout."""
    loop = asyncio.get_running_loop()
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = await process_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    await asyncio.sleep(0)
    _ = loop


if __name__ == "__main__":
    asyncio.run(serve_stdio())
