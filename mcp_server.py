"""Unified Stdio MCP Server exposing all 8 tools across CC Future Studio's
Agentic Web Readiness Auditor, Biopharma Regulatory Intel, and B2B Website Lead Audit suites.

Run locally:
    python mcp_server.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {
    "name": "apify-mcp-actors",
    "version": "1.1.0",
}


def _load_subpackage_module(subdir: str, alias: str):
    pkg_dir = ROOT / subdir / "src"
    if not pkg_dir.is_dir():
        raise RuntimeError(f"Missing subpackage directory: {pkg_dir}")

    pkg_name = f"_mcp_{alias}"
    if pkg_name not in sys.modules:
        init_spec = importlib.util.spec_from_file_location(
            pkg_name,
            pkg_dir / "__init__.py",
            submodule_search_locations=[str(pkg_dir)],
        )
        assert init_spec and init_spec.loader
        pkg_mod = importlib.util.module_from_spec(init_spec)
        sys.modules[pkg_name] = pkg_mod
        init_spec.loader.exec_module(pkg_mod)

    mod_name = f"{pkg_name}.mcp_server"
    if mod_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(mod_name, pkg_dir / "mcp_server.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[mod_name]


_AGENT_MOD = _load_subpackage_module("agent-web-readiness-auditor", "agent")
_BIO_MOD = _load_subpackage_module("biopharma-regulatory-intel", "bio")
_B2B_MOD = _load_subpackage_module("b2b-website-lead-audit-scraper", "b2b")

TOOLS: list[dict[str, Any]] = [
    *_AGENT_MOD.TOOLS,
    *_BIO_MOD.TOOLS,
    *_B2B_MOD.TOOLS,
]

_AGENT_TOOL_NAMES = {t["name"] for t in _AGENT_MOD.TOOLS}
_BIO_TOOL_NAMES = {t["name"] for t in _BIO_MOD.TOOLS}
_B2B_TOOL_NAMES = {t["name"] for t in _B2B_MOD.TOOLS}


async def dispatch_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name in _AGENT_TOOL_NAMES:
        return await _AGENT_MOD.handle_tool_call(name, arguments)
    if name in _BIO_TOOL_NAMES:
        return await _BIO_MOD.handle_tool_call(name, arguments)
    if name in _B2B_TOOL_NAMES:
        resp = await _B2B_MOD.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        if not resp or "error" in resp:
            raise RuntimeError((resp or {}).get("error", {}).get("message", "Tool error"))
        res = resp["result"]
        if res.get("isError"):
            raise RuntimeError(res["content"][0]["text"])
        return json.loads(res["content"][0]["text"])
    raise KeyError(f"Unknown tool: {name}")


async def process_jsonrpc_message(message: dict[str, Any]) -> dict[str, Any] | None:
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
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            payload = await dispatch_tool(tool_name, arguments)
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
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}})
                + "\n"
            )
            sys.stdout.flush()
            continue

        resp = await process_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(serve_stdio())
