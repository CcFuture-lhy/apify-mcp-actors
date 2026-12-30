"""Zero-dependency MCP stdio JSON-RPC 2.0 server for Biopharma Drug & Clinical Catalyst Intelligence.

Run with:
    python -m src.mcp_server
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

import httpx

from . import __version__
from .intel import (
    DEFAULT_USER_AGENT,
    build_drug_dossier,
    fetch_fda_recalls,
    screen_clinical_catalysts,
)

SERVER_INFO = {
    "name": "biopharma-regulatory-intel",
    "version": __version__,
}

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_drug_regulatory_dossier",
        "description": (
            "Generate a cross-correlated 4-source regulatory & safety dossier for a drug or compound: "
            "ClinicalTrials.gov v2 active studies & upcoming primary completion catalysts, openFDA Drugs@FDA "
            "approvals, Class I/II/III enforcement recalls, and FAERS pharmacovigilance adverse event signals."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "drug_name": {
                    "type": "string",
                    "description": "Generic or brand drug name (e.g., 'semaglutide', 'pembrolizumab', 'ozempic').",
                },
                "sponsor": {
                    "type": "string",
                    "description": "Optional sponsor filter for clinical trials.",
                    "default": "",
                },
                "trial_status": {
                    "type": "string",
                    "description": "ClinicalTrials.gov status filter (RECRUITING, ACTIVE_NOT_RECRUITING, COMPLETED, ALL).",
                    "default": "RECRUITING",
                },
                "max_trials": {
                    "type": "integer",
                    "default": 10,
                },
                "max_recalls": {
                    "type": "integer",
                    "default": 5,
                },
                "top_reactions": {
                    "type": "integer",
                    "default": 10,
                },
            },
            "required": ["drug_name"],
        },
    },
    {
        "name": "screen_clinical_catalysts",
        "description": (
            "Screen ClinicalTrials.gov API v2 by therapeutic condition, intervention, and/or sponsor to "
            "identify active clinical trials, phase distribution, and chronologically ranked upcoming primary completion catalysts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "condition": {
                    "type": "string",
                    "description": "Disease or therapeutic area (e.g., 'obesity', 'non-small cell lung cancer').",
                    "default": "",
                },
                "intervention": {
                    "type": "string",
                    "description": "Drug or intervention keyword.",
                    "default": "",
                },
                "sponsor": {
                    "type": "string",
                    "description": "Sponsor organization (e.g., 'Eli Lilly', 'Novo Nordisk').",
                    "default": "",
                },
                "status": {
                    "type": "string",
                    "default": "RECRUITING",
                },
                "max_results": {
                    "type": "integer",
                    "default": 15,
                },
            },
        },
    },
    {
        "name": "search_fda_recalls",
        "description": (
            "Search official openFDA Drug Enforcement Reports for Class I, II, or III drug recalls by "
            "drug name, active ingredient, or recalling firm."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Drug name, active ingredient, or recalling firm.",
                },
                "classification": {
                    "type": "string",
                    "description": "Optional FDA recall class filter: 'Class I', 'Class II', or 'Class III'.",
                    "default": "",
                },
                "limit": {
                    "type": "integer",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    },
]


async def handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "get_drug_regulatory_dossier":
        drug_name = str(arguments.get("drug_name", "")).strip()
        if not drug_name:
            raise ValueError("Missing required argument: drug_name")
        return await build_drug_dossier(
            drug_name,
            sponsor=str(arguments.get("sponsor", "")),
            trial_status=str(arguments.get("trial_status", "RECRUITING")),
            max_trials=int(arguments.get("max_trials", 10)),
            max_recalls=int(arguments.get("max_recalls", 5)),
            top_reactions=int(arguments.get("top_reactions", 10)),
        )

    if name == "screen_clinical_catalysts":
        return await screen_clinical_catalysts(
            condition=str(arguments.get("condition", "")),
            intervention=str(arguments.get("intervention", "")),
            sponsor=str(arguments.get("sponsor", "")),
            status=str(arguments.get("status", "RECRUITING")),
            max_results=int(arguments.get("max_results", 15)),
        )

    if name == "search_fda_recalls":
        query = str(arguments.get("query", "")).strip()
        if not query:
            raise ValueError("Missing required argument: query")
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
        ) as client:
            return await fetch_fda_recalls(
                client,
                query,
                classification=str(arguments.get("classification", "")),
                limit=int(arguments.get("limit", 10)),
            )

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


if __name__ == "__main__":
    asyncio.run(serve_stdio())
