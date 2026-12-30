"""Unit and MCP protocol tests for agent-web-readiness-auditor."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from src.auditor import (
    analyze_llms_txt,
    audit_domain,
    compute_score_and_remediations,
    normalize_target_url,
    parse_robots_txt,
)
from src.mcp_server import process_jsonrpc_message


def test_normalize_target_url_valid_and_blocks_private_hosts() -> None:
    origin, host = normalize_target_url("docs.anthropic.com/en/home")
    assert origin == "https://docs.anthropic.com"
    assert host == "docs.anthropic.com"

    with pytest.raises(ValueError):
        normalize_target_url("http://127.0.0.1:8080")
    with pytest.raises(ValueError):
        normalize_target_url("file:///etc/passwd")


def test_parse_robots_txt_distinguishes_training_vs_search_bots() -> None:
    sample = """
    User-agent: *
    Allow: /
    Sitemap: https://example.com/sitemap.xml

    User-agent: GPTBot
    Disallow: /

    User-agent: ClaudeBot
    Disallow: /

    User-agent: OAI-SearchBot
    Allow: /
    """
    parsed = parse_robots_txt(sample)
    assert parsed["policy_tier"] == "search_only_no_training"
    assert parsed["crawler_matrix"]["GPTBot"]["status"] == "blocked"
    assert parsed["crawler_matrix"]["ClaudeBot"]["status"] == "blocked"
    assert parsed["crawler_matrix"]["OAI-SearchBot"]["status"] == "allowed"
    assert parsed["crawler_matrix"]["PerplexityBot"]["status"] == "allowed"
    assert parsed["declared_sitemaps"] == ["https://example.com/sitemap.xml"]


def test_analyze_llms_txt_valid_and_html_fallback() -> None:
    valid_md = "# Example Docs\n\n> Fast API docs.\n\n## Guides\n- [Quickstart](https://example.com/qs)\n"
    res = analyze_llms_txt(valid_md, "text/markdown; charset=utf-8")
    assert res["present"] is True
    assert res["valid_spec"] is True
    assert res["h2_sections_count"] == 1
    assert res["markdown_links_count"] == 1

    html_res = analyze_llms_txt("<!DOCTYPE html><html><body>Not found</body></html>", "text/html")
    assert html_res["present"] is False
    assert html_res["valid_spec"] is False


def test_audit_domain_with_mock_transport_and_artifact_generation() -> None:
    html_doc = """<!doctype html>
    <html>
      <head>
        <title>Acme AI Platform</title>
        <meta name="description" content="Enterprise agent orchestration." />
        <meta property="og:title" content="Acme AI" />
        <meta property="og:description" content="Enterprise agent orchestration." />
        <link rel="canonical" href="https://acme.example/" />
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"Acme"}</script>
      </head>
      <body>
        <h1>Acme AI Platform</h1>
        <p>Server-rendered documentation and APIs for autonomous B2B workflows across enterprise teams and developers worldwide.</p>
        <p>Build reliable workflows with full observability, deterministic outputs, and clean schemas for modern AI assistants.</p>
        <a href="/docs">Documentation</a>
        <a href="/pricing">Pricing</a>
      </body>
    </html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        sec_headers = {
            "Strict-Transport-Security": "max-age=31536000",
            "Content-Security-Policy": "default-src 'self'",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
        }
        if path == "/":
            return httpx.Response(200, text=html_doc, headers={"Content-Type": "text/html", **sec_headers})
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\nSitemap: https://acme.example/sitemap.xml\n")
        if path == "/llms.txt":
            return httpx.Response(200, text="# Acme\n\n> Enterprise AI.\n\n## Docs\n- [API](https://acme.example/docs)\n")
        if path == "/.well-known/agent.json":
            return httpx.Response(200, json={"name": "Acme Agent", "version": "1.0"})
        if path == "/sitemap.xml":
            return httpx.Response(200, text='<?xml version="1.0"?><urlset></urlset>')
        return httpx.Response(404, text="Not Found")

    async def _run() -> dict:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await audit_domain("https://acme.example", generate_artifacts=True, client=client)

    report = asyncio.run(_run())
    assert report["reachable"] is True
    assert report["overall_score"] >= 75
    assert report["grade"] in ("A", "B")
    assert report["protocol_discovery"]["a2a_agent_card"]["present"] is True
    assert report["llms_txt"]["valid_spec"] is True
    assert report["semantic_structure"]["jsonld_types"] == ["Organization"]
    assert "# Acme AI Platform" in report["generated_artifacts"]["llms_txt_draft"]
    assert report["generated_artifacts"]["a2a_agent_json_draft"]["url"] == "https://acme.example"


def test_mcp_jsonrpc_initialize_and_tools_list() -> None:
    init_resp = asyncio.run(
        process_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    )
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "agent-web-readiness-auditor"

    list_resp = asyncio.run(
        process_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    )
    assert list_resp is not None
    tool_names = [t["name"] for t in list_resp["result"]["tools"]]
    assert "audit_domain_agent_readiness" in tool_names
    assert "audit_domains_batch" in tool_names
    assert "check_ai_crawler_policy" in tool_names

    err_resp = asyncio.run(
        process_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "audit_domain_agent_readiness", "arguments": {"url": "http://127.0.0.1"}},
            }
        )
    )
    assert err_resp is not None
    assert err_resp["result"]["isError"] is True
