"""Apify Cloud + Local CLI entrypoint for B2B Website Contact & Lead Audit Scraper."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from .apify_runtime import ActorRuntime
from .enricher import enrich_and_audit_website


async def run_actor(local_input: dict[str, Any] | None = None, local_output_path: str | None = None) -> list[dict[str, Any]]:
    async with ActorRuntime(local_input=local_input, local_output_path=local_output_path) as rt:
        inp = await rt.get_input()
        urls = inp.get("urls") or ["https://proroofingboston.com"]
        crawl_contact = bool(inp.get("crawlContactPages", True))
        max_pages = max(1, min(5, int(inp.get("maxPagesPerSite", 3))))
        timeout_sec = max(3, min(30, int(inp.get("timeoutSeconds", 12))))

        await rt.charge("apify-actor-start", 1)
        results: list[dict[str, Any]] = []
        for raw in urls:
            try:
                rec = await enrich_and_audit_website(
                    raw,
                    crawl_contact_pages=crawl_contact,
                    max_pages_per_site=max_pages,
                    timeout_seconds=timeout_sec,
                )
            except Exception as exc:
                rec = {"input_url": raw, "error": str(exc), "lead_priority": "error"}
            await rt.push_data(rec)
            await rt.charge("website-enriched", 1)
            results.append(rec)
            rt.log_info(f"Audited {raw} -> emails={len(rec.get('emails', []))} score={rec.get('redesign_opportunity_score', '-')}")

        await rt.set_value("SUMMARY", {
            "total_urls": len(urls),
            "emails_found_sites": sum(1 for r in results if r.get("primary_email")),
            "hot_redesign_leads": sum(1 for r in results if r.get("lead_priority") == "hot"),
        })
        return results


def cli() -> None:
    args = sys.argv[1:]
    if args:
        out_path = None
        urls: list[str] = []
        i = 0
        while i < len(args):
            if args[i] == "--out" and i + 1 < len(args):
                out_path = args[i + 1]
                i += 2
            else:
                urls.append(args[i])
                i += 1
        res = asyncio.run(run_actor(local_input={"urls": urls}, local_output_path=out_path))
        if not out_path:
            print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        asyncio.run(run_actor())


if __name__ == "__main__":
    cli()
