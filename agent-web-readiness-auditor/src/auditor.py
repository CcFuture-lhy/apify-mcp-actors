"""Core 5-pillar Agentic Web & AI-Discovery Readiness Auditor."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

DEFAULT_USER_AGENT = (
    "AgentReadinessAuditor/1.0 (+https://github.com/CcFuture-lhy/apify-mcp-actors)"
)

AI_CRAWLERS: list[dict[str, str]] = [
    {"agent": "GPTBot", "vendor": "OpenAI", "role": "training"},
    {"agent": "OAI-SearchBot", "vendor": "OpenAI", "role": "search"},
    {"agent": "ChatGPT-User", "vendor": "OpenAI", "role": "user_fetch"},
    {"agent": "ClaudeBot", "vendor": "Anthropic", "role": "training"},
    {"agent": "Claude-Web", "vendor": "Anthropic", "role": "search"},
    {"agent": "anthropic-ai", "vendor": "Anthropic", "role": "training"},
    {"agent": "PerplexityBot", "vendor": "Perplexity", "role": "search"},
    {"agent": "Google-Extended", "vendor": "Google", "role": "training"},
    {"agent": "Googlebot", "vendor": "Google", "role": "search"},
    {"agent": "Applebot-Extended", "vendor": "Apple", "role": "training"},
    {"agent": "Meta-ExternalAgent", "vendor": "Meta", "role": "training"},
    {"agent": "Amazonbot", "vendor": "Amazon", "role": "search"},
    {"agent": "Bytespider", "vendor": "ByteDance", "role": "training"},
    {"agent": "CCBot", "vendor": "CommonCrawl", "role": "training"},
    {"agent": "DuckAssistBot", "vendor": "DuckDuckGo", "role": "search"},
    {"agent": "cohere-ai", "vendor": "Cohere", "role": "training"},
]

AGENT_DISCOVERY_ENDPOINTS: list[tuple[str, str, str]] = [
    ("a2a_agent_card", "/.well-known/agent.json", "json"),
    ("a2a_agent_card_v2", "/.well-known/agent-card.json", "json"),
    ("mcp_server_card", "/.well-known/mcp.json", "json"),
    ("mcp_well_known_card", "/.well-known/mcp/server-card.json", "json"),
    ("ai_plugin_manifest", "/.well-known/ai-plugin.json", "json"),
    ("security_txt", "/.well-known/security.txt", "text"),
]

SECURITY_HEADERS: dict[str, str] = {
    "strict-transport-security": "HSTS",
    "content-security-policy": "CSP",
    "x-content-type-options": "X-Content-Type-Options",
    "x-frame-options": "X-Frame-Options",
    "referrer-policy": "Referrer-Policy",
    "permissions-policy": "Permissions-Policy",
}

SPA_ROOT_MARKERS = (
    'id="root"',
    'id="app"',
    'id="__next"',
    'id="__nuxt"',
)


def normalize_target_url(raw_url: str) -> tuple[str, str]:
    """Normalize domain or URL into (origin_url, hostname). Raises ValueError for unsafe schemes."""
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("URL cannot be empty")
    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    if not parsed.hostname:
        raise ValueError(f"Invalid hostname in URL: {raw_url}")
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        raise ValueError(f"Refusing to audit local/private host: {host}")
    port_suffix = f":{parsed.port}" if parsed.port else ""
    origin = f"{parsed.scheme}://{host}{port_suffix}"
    return origin, host


class _HomepageHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser for title, meta, JSON-LD, feeds, nav links, and visible text."""

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title_parts: list[str] = []
        self.in_title = False
        self.in_script = False
        self.in_style = False
        self.in_jsonld = False
        self._jsonld_buf: list[str] = []
        self.jsonld_blocks: list[Any] = []
        self.meta_description = ""
        self.og_tags: dict[str, str] = {}
        self.canonical_url = ""
        self.feeds: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self._current_href: str | None = None
        self._current_link_text: list[str] = []
        self.visible_text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_l == "title":
            self.in_title = True
        elif tag_l == "style":
            self.in_style = True
        elif tag_l == "script":
            self.in_script = True
            if "ld+json" in attr_map.get("type", "").lower():
                self.in_jsonld = True
                self._jsonld_buf = []
        elif tag_l == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if name == "description" and content and not self.meta_description:
                self.meta_description = content
            if prop.startswith("og:") and content:
                self.og_tags[prop] = content
        elif tag_l == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "").strip()
            ltype = attr_map.get("type", "").lower()
            if "canonical" in rel and href and not self.canonical_url:
                self.canonical_url = urljoin(self.base_url, href)
            if "alternate" in rel and href and ("rss" in ltype or "atom" in ltype):
                self.feeds.append(
                    {
                        "type": ltype,
                        "title": attr_map.get("title", ""),
                        "url": urljoin(self.base_url, href),
                    }
                )
        elif tag_l == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._current_href = urljoin(self.base_url, href)
                self._current_link_text = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = False
        elif tag_l == "style":
            self.in_style = False
        elif tag_l == "script":
            if self.in_jsonld:
                raw = "".join(self._jsonld_buf).strip()
                if raw:
                    try:
                        self.jsonld_blocks.append(json.loads(raw))
                    except json.JSONDecodeError:
                        pass
            self.in_script = False
            self.in_jsonld = False
        elif tag_l == "a" and self._current_href:
            text = " ".join("".join(self._current_link_text).split()).strip()
            if text and len(self.links) < 40:
                self.links.append({"text": text[:80], "url": self._current_href})
            self._current_href = None
            self._current_link_text = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self.in_script or self.in_style:
            return
        stripped = data.strip()
        if stripped:
            self.visible_text_chunks.append(stripped)
        if self._current_href is not None:
            self._current_link_text.append(data)


def parse_robots_txt(robots_text: str) -> dict[str, Any]:
    """Parse robots.txt per RFC 9309 longest-match precedence for all 16 AI crawlers."""
    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    sitemaps: list[str] = []
    current_agents: list[str] = []
    current_rules: list[tuple[str, str]] = []
    seen_rule_in_group = False

    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, value = line.split(":", 1)
        field_l = field.strip().lower()
        val = value.strip()
        if field_l == "sitemap" and val:
            if val not in sitemaps:
                sitemaps.append(val)
        elif field_l == "user-agent":
            if seen_rule_in_group and current_agents:
                groups.append((current_agents, current_rules))
                current_agents = []
                current_rules = []
                seen_rule_in_group = False
            if val:
                current_agents.append(val.lower())
        elif field_l in ("allow", "disallow"):
            seen_rule_in_group = True
            current_rules.append((field_l, val))

    if current_agents:
        groups.append((current_agents, current_rules))

    def _eval_agent_root(agent_name: str) -> tuple[str, str]:
        agent_l = agent_name.lower()
        specific_rules: list[tuple[str, str]] = []
        wildcard_rules: list[tuple[str, str]] = []
        for agents, rules in groups:
            if agent_l in agents:
                specific_rules.extend(rules)
            elif "*" in agents:
                wildcard_rules.extend(rules)

        active_rules = specific_rules if specific_rules else wildcard_rules
        matched_via = "specific" if specific_rules else ("wildcard" if wildcard_rules else "none")
        if not active_rules:
            return "allowed", matched_via

        # Evaluate root path "/" using RFC 9309 longest-prefix match; Allow wins ties.
        best_len = -1
        best_decision = "allowed"
        for directive, path in active_rules:
            if directive == "disallow" and path == "":
                # Empty Disallow means allow all
                continue
            if path == "/" or path == "/*":
                match_len = len(path.rstrip("*"))
                if match_len > best_len or (match_len == best_len and directive == "allow"):
                    best_len = match_len
                    best_decision = "allowed" if directive == "allow" else "blocked"
        return best_decision, matched_via

    matrix: dict[str, dict[str, str]] = {}
    training_blocked = 0
    training_total = 0
    search_blocked = 0
    search_total = 0

    for bot in AI_CRAWLERS:
        status, matched_via = _eval_agent_root(bot["agent"])
        matrix[bot["agent"]] = {
            "vendor": bot["vendor"],
            "role": bot["role"],
            "status": status,
            "matched_via": matched_via,
        }
        if bot["role"] == "training":
            training_total += 1
            if status == "blocked":
                training_blocked += 1
        else:
            search_total += 1
            if status == "blocked":
                search_blocked += 1

    total_bots = len(AI_CRAWLERS)
    total_blocked = training_blocked + search_blocked
    if total_blocked == 0:
        policy_tier = "open_to_ai"
    elif total_blocked == total_bots:
        policy_tier = "blocked"
    elif training_blocked > 0 and search_blocked == 0:
        policy_tier = "search_only_no_training"
    else:
        policy_tier = "selective"

    return {
        "policy_tier": policy_tier,
        "allowed_bots_count": total_bots - total_blocked,
        "blocked_bots_count": total_blocked,
        "search_bots_allowed": search_total - search_blocked,
        "search_bots_total": search_total,
        "training_bots_allowed": training_total - training_blocked,
        "training_bots_total": training_total,
        "declared_sitemaps": sitemaps[:10],
        "crawler_matrix": matrix,
    }


def analyze_llms_txt(content: str, content_type: str) -> dict[str, Any]:
    """Validate an /llms.txt document against the llmstxt.org Markdown convention."""
    is_html_fallback = "<html" in content[:500].lower() or "<!doctype html" in content[:500].lower()
    if is_html_fallback:
        return {
            "present": False,
            "valid_spec": False,
            "reason": "Endpoint returned HTML fallback instead of Markdown/text.",
        }

    lines = [ln.rstrip() for ln in content.splitlines()]
    non_empty = [ln for ln in lines if ln.strip()]
    has_h1 = any(ln.startswith("# ") for ln in non_empty[:10])
    has_blockquote = any(ln.startswith("> ") for ln in non_empty[:25])
    h2_sections = [ln[3:].strip() for ln in non_empty if ln.startswith("## ")]
    md_links = re.findall(r"\[([^\]]+)\]\((https?://[^)]+|/[^)]+)\)", content)
    word_count = len(content.split())
    estimated_tokens = int(word_count * 1.33)
    valid_spec = has_h1 and (len(md_links) >= 1 or len(h2_sections) >= 1)

    return {
        "present": True,
        "valid_spec": valid_spec,
        "content_type": content_type,
        "has_h1_title": has_h1,
        "has_summary_blockquote": has_blockquote,
        "h2_sections_count": len(h2_sections),
        "h2_sections_sample": h2_sections[:8],
        "markdown_links_count": len(md_links),
        "byte_length": len(content.encode("utf-8")),
        "estimated_tokens": estimated_tokens,
    }


def _extract_jsonld_types(blocks: list[Any]) -> list[str]:
    types: set[str] = set()

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str):
                types.add(t)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str):
                        types.add(item)
            for val in node.values():
                _walk(val)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(blocks)
    return sorted(types)


def generate_starter_artifacts(
    origin: str,
    hostname: str,
    homepage_meta: dict[str, Any],
    sitemap_url: str | None,
) -> dict[str, Any]:
    """Synthesize ready-to-commit llms.txt and /.well-known/agent.json starter drafts."""
    site_title = homepage_meta.get("title") or hostname
    description = (
        homepage_meta.get("meta_description")
        or homepage_meta.get("og_description")
        or f"Official website and documentation for {hostname}."
    )
    sample_links = homepage_meta.get("sample_internal_links", [])[:12]

    llms_lines = [
        f"# {site_title}",
        "",
        f"> {description}",
        "",
        "## Core Pages",
        f"- [Homepage]({origin}/): Primary entry point for {hostname}",
    ]
    if sitemap_url:
        llms_lines.append(f"- [Sitemap]({sitemap_url}): XML index of public URLs")
    for lnk in sample_links:
        llms_lines.append(f"- [{lnk['text']}]({lnk['url']})")

    agent_card = {
        "name": site_title,
        "description": description,
        "url": origin,
        "version": "1.0.0",
        "documentationUrl": f"{origin}/llms.txt",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": False,
        },
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain", "application/json"],
        "skills": [
            {
                "id": "public-knowledge",
                "name": "Public Site Information",
                "description": f"Discover public pages, products, and documentation on {hostname}.",
                "tags": ["discovery", "documentation", "public"],
            }
        ],
    }
    return {
        "llms_txt_draft": "\n".join(llms_lines) + "\n",
        "a2a_agent_json_draft": agent_card,
    }


def compute_score_and_remediations(
    protocol_discovery: dict[str, Any],
    llms_txt: dict[str, Any],
    llms_full_present: bool,
    robots: dict[str, Any],
    semantic: dict[str, Any],
    security: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Compute weighted 0-100 score across 5 pillars + prioritized remediation tasks."""
    remediations: list[dict[str, str]] = []

    # 1. Agent Protocol Discovery (25 pts)
    proto_score = 0
    has_a2a = (
        protocol_discovery["a2a_agent_card"]["present"]
        or protocol_discovery["a2a_agent_card_v2"]["present"]
    )
    has_mcp = (
        protocol_discovery["mcp_server_card"]["present"]
        or protocol_discovery["mcp_well_known_card"]["present"]
    )
    has_plugin = protocol_discovery["ai_plugin_manifest"]["present"]
    has_sec_txt = protocol_discovery["security_txt"]["present"]
    if has_a2a:
        proto_score += 11
    else:
        remediations.append(
            {
                "priority": "high",
                "pillar": "agent_protocols",
                "action": "Publish a Google A2A Agent Card at /.well-known/agent.json so autonomous agents can discover your capabilities.",
            }
        )
    if has_mcp:
        proto_score += 10
    else:
        remediations.append(
            {
                "priority": "medium",
                "pillar": "agent_protocols",
                "action": "Publish an MCP discovery card at /.well-known/mcp.json (or /.well-known/mcp/server-card.json) for IDE and agent clients.",
            }
        )
    if has_sec_txt:
        proto_score += 4
    elif has_plugin:
        proto_score += 2
    else:
        remediations.append(
            {
                "priority": "low",
                "pillar": "agent_protocols",
                "action": "Add /.well-known/security.txt (RFC 9116) to strengthen domain trust signals.",
            }
        )

    # 2. LLM Content & Markdown Readiness (25 pts)
    llm_score = 0
    if llms_txt.get("present"):
        llm_score += 12
        if llms_txt.get("valid_spec"):
            llm_score += 8
        else:
            remediations.append(
                {
                    "priority": "medium",
                    "pillar": "llm_content",
                    "action": "Format /llms.txt with an H1 title, blockquote summary, and H2 Markdown link sections per llmstxt.org.",
                }
            )
    else:
        remediations.append(
            {
                "priority": "high",
                "pillar": "llm_content",
                "action": "Publish /llms.txt at the domain root so ChatGPT, Claude, Perplexity, and coding agents index your key pages cleanly.",
            }
        )
    if llms_full_present:
        llm_score += 5
    else:
        remediations.append(
            {
                "priority": "low",
                "pillar": "llm_content",
                "action": "Add /llms-full.txt for single-fetch documentation ingestion by RAG pipelines.",
            }
        )

    # 3. AI Crawler Policy (20 pts)
    crawler_score = 0
    if robots.get("robots_txt_present"):
        crawler_score += 4
        search_ratio = (
            robots["search_bots_allowed"] / max(robots["search_bots_total"], 1)
        )
        crawler_score += round(search_ratio * 12)
        if robots["policy_tier"] in ("open_to_ai", "search_only_no_training"):
            crawler_score += 4
        elif robots["policy_tier"] == "selective":
            crawler_score += 2
        if robots["search_bots_allowed"] < robots["search_bots_total"]:
            remediations.append(
                {
                    "priority": "high",
                    "pillar": "ai_crawler_policy",
                    "action": "Allow AI search/answer crawlers (OAI-SearchBot, PerplexityBot, Claude-Web, Googlebot) in robots.txt while optionally restricting training bots separately.",
                }
            )
    else:
        crawler_score = 12  # implicitly open, but lacks explicit guidance/sitemap
        remediations.append(
            {
                "priority": "medium",
                "pillar": "ai_crawler_policy",
                "action": "Create /robots.txt with explicit Sitemap directives and clear AI crawler policies.",
            }
        )

    # 4. Semantic Structure & Fetcher Signal (15 pts)
    sem_score = 0
    if semantic.get("sitemap_present"):
        sem_score += 4
    else:
        remediations.append(
            {
                "priority": "medium",
                "pillar": "semantic_structure",
                "action": "Expose an XML sitemap at /sitemap.xml and link it in /robots.txt.",
            }
        )
    if semantic.get("jsonld_types"):
        sem_score += 4
    else:
        remediations.append(
            {
                "priority": "medium",
                "pillar": "semantic_structure",
                "action": "Embed Schema.org JSON-LD (Organization, SoftwareApplication, FAQPage, or Product) in your HTML <head>.",
            }
        )
    if semantic.get("has_canonical") and semantic.get("og_tags_count", 0) >= 2:
        sem_score += 3
    if not semantic.get("js_only_spa_risk"):
        sem_score += 4
    else:
        remediations.append(
            {
                "priority": "high",
                "pillar": "semantic_structure",
                "action": "Enable SSR/prerendering for key landing pages — current HTML looks like a JS-only SPA shell that breaks lightweight AI web fetchers.",
            }
        )

    # 5. Trust & HTTP Security Posture (15 pts)
    sec_score = 0
    if security.get("https_enforced"):
        sec_score += 3
    present_headers = security.get("present_headers", [])
    sec_score += min(12, len(present_headers) * 2)
    missing_critical = [
        h for h in ("HSTS", "CSP", "X-Content-Type-Options") if h not in present_headers
    ]
    if missing_critical:
        remediations.append(
            {
                "priority": "low",
                "pillar": "security_posture",
                "action": f"Add recommended HTTP security headers: {', '.join(missing_critical)}.",
            }
        )

    total = min(100, proto_score + llm_score + crawler_score + sem_score + sec_score)
    if total >= 85:
        grade = "A"
    elif total >= 70:
        grade = "B"
    elif total >= 55:
        grade = "C"
    elif total >= 40:
        grade = "D"
    else:
        grade = "F"

    scores = {
        "overall_score": total,
        "grade": grade,
        "pillars": {
            "agent_protocols": {"score": proto_score, "max": 25},
            "llm_content": {"score": llm_score, "max": 25},
            "ai_crawler_policy": {"score": crawler_score, "max": 20},
            "semantic_structure": {"score": sem_score, "max": 15},
            "security_posture": {"score": sec_score, "max": 15},
        },
    }
    return scores, remediations


async def _safe_get(
    client: httpx.AsyncClient,
    url: str,
    max_bytes: int = 350_000,
) -> dict[str, Any]:
    try:
        resp = await client.get(url, follow_redirects=True)
        body = resp.text[:max_bytes] if resp.text else ""
        return {
            "ok": True,
            "status_code": resp.status_code,
            "final_url": str(resp.url),
            "headers": {k.lower(): v for k, v in resp.headers.items()},
            "content_type": resp.headers.get("content-type", ""),
            "text": body,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status_code": None,
            "final_url": url,
            "headers": {},
            "content_type": "",
            "text": "",
            "error": f"{type(exc).__name__}: {exc}",
        }


async def audit_domain(
    raw_url: str,
    *,
    generate_artifacts: bool = True,
    timeout_seconds: float = 12.0,
    user_agent: str = DEFAULT_USER_AGENT,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Run a complete 5-pillar Agentic Web & AI-Discovery audit for a single domain."""
    audited_at = datetime.now(timezone.utc).isoformat()
    origin, hostname = normalize_target_url(raw_url)

    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            headers={"User-Agent": user_agent, "Accept": "*/*"},
            follow_redirects=True,
        )

    try:
        # Fetch homepage, robots.txt, llms.txt, llms-full.txt, sitemap.xml, and 6 well-known files concurrently
        urls_to_fetch: dict[str, str] = {
            "homepage": f"{origin}/",
            "robots": f"{origin}/robots.txt",
            "llms_txt": f"{origin}/llms.txt",
            "llms_full": f"{origin}/llms-full.txt",
            "sitemap": f"{origin}/sitemap.xml",
        }
        for key, path, _ in AGENT_DISCOVERY_ENDPOINTS:
            urls_to_fetch[key] = f"{origin}{path}"

        keys = list(urls_to_fetch.keys())
        responses = await asyncio.gather(*(_safe_get(client, urls_to_fetch[k]) for k in keys))
        fetched = dict(zip(keys, responses))

        # 1. Protocol discovery
        protocol_discovery: dict[str, Any] = {}
        for key, path, expected_kind in AGENT_DISCOVERY_ENDPOINTS:
            r = fetched[key]
            present = False
            parsed_preview: Any = None
            if r["ok"] and r["status_code"] == 200 and r["text"].strip():
                if expected_kind == "json":
                    try:
                        parsed = json.loads(r["text"])
                        if isinstance(parsed, dict):
                            present = True
                            parsed_preview = {
                                k: parsed[k]
                                for k in list(parsed.keys())[:6]
                                if isinstance(parsed[k], (str, bool, int, float))
                            }
                    except json.JSONDecodeError:
                        present = False
                else:
                    lower_snip = r["text"][:400].lower()
                    if "<html" not in lower_snip and ("contact:" in lower_snip or "expires:" in lower_snip):
                        present = True
                        parsed_preview = r["text"].splitlines()[:4]

            protocol_discovery[key] = {
                "url": f"{origin}{path}",
                "status_code": r["status_code"],
                "present": present,
                "preview": parsed_preview,
            }

        # 2. llms.txt & llms-full.txt
        r_llms = fetched["llms_txt"]
        if r_llms["ok"] and r_llms["status_code"] == 200 and r_llms["text"].strip():
            llms_info = analyze_llms_txt(r_llms["text"], r_llms["content_type"])
        else:
            llms_info = {
                "present": False,
                "valid_spec": False,
                "status_code": r_llms["status_code"],
            }
        llms_info["url"] = f"{origin}/llms.txt"

        r_llms_full = fetched["llms_full"]
        llms_full_present = (
            r_llms_full["ok"]
            and r_llms_full["status_code"] == 200
            and bool(r_llms_full["text"].strip())
            and "<html" not in r_llms_full["text"][:500].lower()
        )
        llms_full_info = {
            "url": f"{origin}/llms-full.txt",
            "present": llms_full_present,
            "status_code": r_llms_full["status_code"],
            "byte_length": len(r_llms_full["text"].encode("utf-8")) if llms_full_present else 0,
        }

        # 3. robots.txt & 16 AI bots
        r_robots = fetched["robots"]
        robots_present = (
            r_robots["ok"]
            and r_robots["status_code"] == 200
            and "<html" not in r_robots["text"][:400].lower()
            and ("user-agent" in r_robots["text"].lower() or "sitemap" in r_robots["text"].lower())
        )
        if robots_present:
            robots_parsed = parse_robots_txt(r_robots["text"])
            robots_info = {"robots_txt_present": True, "url": f"{origin}/robots.txt", **robots_parsed}
        else:
            robots_info = {
                "robots_txt_present": False,
                "url": f"{origin}/robots.txt",
                "policy_tier": "no_robots_txt",
                "allowed_bots_count": len(AI_CRAWLERS),
                "blocked_bots_count": 0,
                "search_bots_allowed": sum(1 for b in AI_CRAWLERS if b["role"] != "training"),
                "search_bots_total": sum(1 for b in AI_CRAWLERS if b["role"] != "training"),
                "training_bots_allowed": sum(1 for b in AI_CRAWLERS if b["role"] == "training"),
                "training_bots_total": sum(1 for b in AI_CRAWLERS if b["role"] == "training"),
                "declared_sitemaps": [],
                "crawler_matrix": {
                    b["agent"]: {
                        "vendor": b["vendor"],
                        "role": b["role"],
                        "status": "allowed",
                        "matched_via": "none",
                    }
                    for b in AI_CRAWLERS
                },
            }

        # 4. Homepage semantic & SPA signal + sitemap
        r_home = fetched["homepage"]
        r_sitemap = fetched["sitemap"]
        sitemap_present = (
            r_sitemap["ok"]
            and r_sitemap["status_code"] == 200
            and ("<urlset" in r_sitemap["text"][:1000].lower() or "<sitemapindex" in r_sitemap["text"][:1000].lower())
        )
        declared_sitemaps = robots_info.get("declared_sitemaps", [])
        effective_sitemap_url = (
            f"{origin}/sitemap.xml"
            if sitemap_present
            else (declared_sitemaps[0] if declared_sitemaps else None)
        )

        parser = _HomepageHTMLParser(r_home["final_url"])
        if r_home["ok"] and r_home["text"]:
            parser.feed(r_home["text"])
        title = " ".join("".join(parser.title_parts).split()).strip()
        visible_text = " ".join(parser.visible_text_chunks)
        visible_words = len(visible_text.split())
        html_bytes = len(r_home["text"].encode("utf-8"))
        has_spa_marker = any(marker in r_home["text"].lower() for marker in SPA_ROOT_MARKERS)
        js_only_spa_risk = bool(r_home["ok"] and html_bytes > 500 and visible_words < 45 and has_spa_marker)
        jsonld_types = _extract_jsonld_types(parser.jsonld_blocks)

        internal_links = [
            lnk for lnk in parser.links if urlparse(lnk["url"]).hostname == hostname
        ]
        seen_urls: set[str] = set()
        dedup_internal: list[dict[str, str]] = []
        for lnk in internal_links:
            if lnk["url"] not in seen_urls:
                seen_urls.add(lnk["url"])
                dedup_internal.append(lnk)

        homepage_meta = {
            "status_code": r_home["status_code"],
            "final_url": r_home["final_url"],
            "title": title,
            "meta_description": parser.meta_description,
            "og_description": parser.og_tags.get("og:description", ""),
            "sample_internal_links": dedup_internal[:15],
        }
        semantic_info = {
            "sitemap_present": bool(sitemap_present or declared_sitemaps),
            "sitemap_url": effective_sitemap_url,
            "jsonld_count": len(parser.jsonld_blocks),
            "jsonld_types": jsonld_types,
            "has_canonical": bool(parser.canonical_url),
            "canonical_url": parser.canonical_url or None,
            "og_tags_count": len(parser.og_tags),
            "rss_atom_feeds": parser.feeds[:5],
            "visible_word_count": visible_words,
            "html_bytes": html_bytes,
            "js_only_spa_risk": js_only_spa_risk,
        }

        # 5. Security headers & HTTPS
        final_scheme = urlparse(r_home["final_url"]).scheme
        home_headers = r_home["headers"]
        present_headers: list[str] = []
        missing_headers: list[str] = []
        for hdr_key, label in SECURITY_HEADERS.items():
            if hdr_key in home_headers:
                present_headers.append(label)
            else:
                missing_headers.append(label)
        security_info = {
            "https_enforced": final_scheme == "https",
            "present_headers": present_headers,
            "missing_headers": missing_headers,
            "server_header": home_headers.get("server"),
        }

        scores, remediations = compute_score_and_remediations(
            protocol_discovery=protocol_discovery,
            llms_txt=llms_info,
            llms_full_present=llms_full_present,
            robots=robots_info,
            semantic=semantic_info,
            security=security_info,
        )

        record: dict[str, Any] = {
            "domain": hostname,
            "origin": origin,
            "audited_at": audited_at,
            "reachable": bool(r_home["ok"] and r_home["status_code"] is not None),
            "http_status": r_home["status_code"],
            "overall_score": scores["overall_score"],
            "grade": scores["grade"],
            "pillars": scores["pillars"],
            "protocol_discovery": protocol_discovery,
            "llms_txt": llms_info,
            "llms_full_txt": llms_full_info,
            "ai_crawler_policy": robots_info,
            "semantic_structure": semantic_info,
            "security_posture": security_info,
            "homepage": {
                "title": title,
                "meta_description": parser.meta_description,
                "final_url": r_home["final_url"],
            },
            "remediations": remediations,
        }

        if generate_artifacts:
            record["generated_artifacts"] = generate_starter_artifacts(
                origin=origin,
                hostname=hostname,
                homepage_meta=homepage_meta,
                sitemap_url=effective_sitemap_url,
            )

        return record
    finally:
        if owns_client:
            await client.aclose()


async def audit_domains_batch(
    urls: list[str],
    *,
    generate_artifacts: bool = True,
    concurrency: int = 5,
    timeout_seconds: float = 12.0,
    user_agent: str = DEFAULT_USER_AGENT,
) -> list[dict[str, Any]]:
    """Audit multiple domains concurrently with polite concurrency limiting."""
    sem = asyncio.Semaphore(max(1, min(concurrency, 15)))
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_seconds),
        headers={"User-Agent": user_agent, "Accept": "*/*"},
        follow_redirects=True,
    ) as client:

        async def _worker(u: str) -> dict[str, Any]:
            async with sem:
                try:
                    return await audit_domain(
                        u,
                        generate_artifacts=generate_artifacts,
                        timeout_seconds=timeout_seconds,
                        user_agent=user_agent,
                        client=client,
                    )
                except Exception as exc:
                    return {
                        "domain": u,
                        "reachable": False,
                        "overall_score": 0,
                        "grade": "F",
                        "error": f"{type(exc).__name__}: {exc}",
                    }

        return list(await asyncio.gather(*(_worker(u) for u in urls)))
