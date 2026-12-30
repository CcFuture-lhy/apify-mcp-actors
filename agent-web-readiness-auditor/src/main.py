"""Apify Actor + CLI entrypoint for Agentic Web & AI-Discovery Readiness Auditor."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from .apify_runtime import ActorRuntime
from .auditor import DEFAULT_USER_AGENT, audit_domains_batch


async def run_actor(
    local_input: dict[str, Any] | None = None,
    local_output_path: str | None = None,
    use_apify: bool | None = None,
) -> list[dict[str, Any]]:
    async with ActorRuntime(
        local_input=local_input,
        local_output_path=local_output_path,
        use_apify=use_apify,
    ) as runtime:
        actor_input = await runtime.get_input()
        urls = actor_input.get("urls") or []
        if isinstance(urls, str):
            urls = [urls]
        urls = [str(u).strip() for u in urls if str(u).strip()][:500]
        if not urls:
            raise ValueError("Input field 'urls' must contain at least one public domain or URL.")

        generate_artifacts = bool(actor_input.get("generateArtifacts", True))
        concurrency = int(actor_input.get("concurrency", 5))
        timeout_seconds = float(actor_input.get("timeoutSeconds", 12.0))
        user_agent = str(actor_input.get("userAgent") or DEFAULT_USER_AGENT)

        await runtime.charge("apify-actor-start", count=1)
        runtime.log_info(
            f"Auditing {len(urls)} domain(s) | generateArtifacts={generate_artifacts} | concurrency={concurrency}"
        )

        results = await audit_domains_batch(
            urls,
            generate_artifacts=generate_artifacts,
            concurrency=concurrency,
            timeout_seconds=timeout_seconds,
            user_agent=user_agent,
        )

        for record in results:
            await runtime.push_data(record)
            await runtime.charge("domain-audit", count=1)
            if generate_artifacts and "generated_artifacts" in record:
                await runtime.charge("artifact-bundle", count=1)

        scores = [r["overall_score"] for r in results if isinstance(r.get("overall_score"), (int, float))]
        summary = {
            "total_domains": len(results),
            "reachable_domains": sum(1 for r in results if r.get("reachable")),
            "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "with_llms_txt": sum(1 for r in results if r.get("llms_txt", {}).get("present")),
            "with_a2a_agent_card": sum(
                1
                for r in results
                if r.get("protocol_discovery", {}).get("a2a_agent_card", {}).get("present")
                or r.get("protocol_discovery", {}).get("a2a_agent_card_v2", {}).get("present")
            ),
            "with_mcp_card": sum(
                1
                for r in results
                if r.get("protocol_discovery", {}).get("mcp_server_card", {}).get("present")
                or r.get("protocol_discovery", {}).get("mcp_well_known_card", {}).get("present")
            ),
            "ppe_events_charged": runtime.charge_ledger,
        }
        await runtime.set_value("SUMMARY", summary)
        runtime.log_info(
            f"Completed {len(results)} audit(s). Avg score: {summary['average_score']}/100."
        )
        return results


def _parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Agentic Web & AI-Discovery Readiness Auditor (Apify Actor / Local CLI)"
    )
    parser.add_argument("--input", help="Path to JSON input file or inline JSON string")
    parser.add_argument("--output", help="Path to write JSON output dataset")
    parser.add_argument("--urls", nargs="+", help="Quick CLI override: space-separated URLs")
    parser.add_argument("--no-artifacts", action="store_true", help="Skip starter llms.txt & agent.json generation")
    return parser.parse_args()


async def main() -> None:
    args = _parse_cli_args()
    local_input: dict[str, Any] | None = None
    if args.urls:
        local_input = {"urls": args.urls, "generateArtifacts": not args.no_artifacts}
    elif args.input:
        p = Path(args.input)
        if p.exists():
            local_input = json.loads(p.read_text(encoding="utf-8"))
        else:
            local_input = json.loads(args.input)
    await run_actor(local_input=local_input, local_output_path=args.output)


if __name__ == "__main__":
    asyncio.run(main())
