import asyncio
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mcp_server  # noqa: E402


class TestUnifiedMCPServer(unittest.TestCase):
    def test_initialize_and_tools_list(self):
        init_resp = asyncio.run(
            mcp_server.process_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        )
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "apify-mcp-actors")

        list_resp = asyncio.run(
            mcp_server.process_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        )
        names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertEqual(len(names), 8)
        for expected in (
            "audit_domain_agent_readiness",
            "audit_domains_batch",
            "check_ai_crawler_policy",
            "get_drug_regulatory_dossier",
            "screen_clinical_catalysts",
            "search_fda_recalls",
            "enrich_b2b_website",
            "enrich_b2b_websites_batch",
        ):
            self.assertIn(expected, names)

    def test_unknown_tool_returns_method_not_found(self):
        resp = asyncio.run(
            mcp_server.process_jsonrpc_message(
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}}
            )
        )
        self.assertIn("error", resp)
        self.assertEqual(resp["error"]["code"], -32601)

    def test_stdio_subprocess_roundtrip(self):
        payload = (
            json.dumps({"jsonrpc": "2.0", "id": 10, "method": "initialize", "params": {}}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 11, "method": "tools/list"}) + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 12, "method": "ping"}) + "\n"
        )
        proc = subprocess.run(
            [sys.executable, str(ROOT / "mcp_server.py")],
            input=payload,
            text=True,
            capture_output=True,
            timeout=15,
            check=True,
        )
        lines = [json.loads(l) for l in proc.stdout.strip().splitlines() if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["id"], 10)
        self.assertEqual(len(lines[1]["result"]["tools"]), 8)
        self.assertEqual(lines[2]["result"], {})


if __name__ == "__main__":
    unittest.main()
