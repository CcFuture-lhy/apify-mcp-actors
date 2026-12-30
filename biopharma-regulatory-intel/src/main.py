"""Apify Actor + CLI entrypoint for Biopharma Drug & Clinical Catalyst Intelligence."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

import httpx

from .apify_runtime import ActorRuntime
from .intel import DEFAULT_USER_AGENT, build_drug_dossier, screen_clinical_catalysts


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
        mode = str(actor_input.get("mode") or "drug_dossier").strip().lower()
        sponsor = str(actor_input.get("sponsor") or "").strip()
        trial_status = str(actor_input.get("trialStatus") or "RECRUITING").strip()
        max_trials = int(actor_input.get("maxTrialsPerDrug", 10))
        max_recalls = int(actor_input.get("maxRecalls", 5))
        top_reactions = int(actor_input.get("topAdverseReactions", 10))
        api_key = str(actor_input.get("openFdaApiKey") or "").strip()

        await runtime.charge("apify-actor-start", count=1)

        results: list[dict[str, Any]] = []
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        ) as client:
            if mode == "catalyst_screen":
                condition = str(actor_input.get("condition") or "").strip()
                drugs = actor_input.get("drugNames") or []
                intervention = str(drugs[0]).strip() if isinstance(drugs, list) and drugs else ""
                runtime.log_info(
                    f"Running catalyst_screen | condition='{condition}' | sponsor='{sponsor}' | status={trial_status}"
                )
                screen = await screen_clinical_catalysts(
                    condition=condition,
                    intervention=intervention,
                    sponsor=sponsor,
                    status=trial_status,
                    max_results=max_trials,
                    client=client,
                )
                for study in screen["studies"]:
                    await runtime.push_data(study)
                    await runtime.charge("trial-catalyst-item", count=1)
                    results.append(study)
                summary = {
                    "mode": "catalyst_screen",
                    "total_matching_studies": screen["total_matching_studies"],
                    "returned_studies": len(results),
                    "upcoming_catalysts_count": len(screen["upcoming_catalysts"]),
                    "phase_distribution": screen["phase_distribution"],
                    "ppe_events_charged": runtime.charge_ledger,
                }
            else:
                drug_names = actor_input.get("drugNames") or []
                if isinstance(drug_names, str):
                    drug_names = [drug_names]
                drug_names = [str(d).strip() for d in drug_names if str(d).strip()][:50]
                if not drug_names:
                    raise ValueError(
                        "Input field 'drugNames' must contain at least one drug or compound name in drug_dossier mode."
                    )
                runtime.log_info(
                    f"Building 4-source regulatory dossiers for {len(drug_names)} drug(s)..."
                )
                for drug in drug_names:
                    dossier = await build_drug_dossier(
                        drug,
                        sponsor=sponsor,
                        trial_status=trial_status,
                        max_trials=max_trials,
                        max_recalls=max_recalls,
                        top_reactions=top_reactions,
                        api_key=api_key,
                        client=client,
                    )
                    await runtime.push_data(dossier)
                    await runtime.charge("drug-dossier", count=1)
                    results.append(dossier)

                summary = {
                    "mode": "drug_dossier",
                    "drugs_processed": len(results),
                    "fda_approved_count": sum(
                        1 for r in results if r["assessment"]["regulatory_maturity"] == "fda_approved"
                    ),
                    "elevated_or_high_risk_count": sum(
                        1 for r in results if r["assessment"]["safety_risk_level"] in ("elevated", "high")
                    ),
                    "ppe_events_charged": runtime.charge_ledger,
                }

        await runtime.set_value("SUMMARY", summary)
        runtime.log_info(f"Completed run ({mode}) with {len(results)} dataset item(s).")
        return results


def _parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Biopharma Drug & Clinical Catalyst Intelligence (Apify Actor / Local CLI)"
    )
    parser.add_argument("--input", help="Path to JSON input file or inline JSON string")
    parser.add_argument("--output", help="Path to write JSON output dataset")
    parser.add_argument("--drugs", nargs="+", help="Quick CLI override: drug names for drug_dossier mode")
    parser.add_argument("--condition", help="Quick CLI override: run catalyst_screen for a condition")
    parser.add_argument("--sponsor", default="", help="Optional sponsor filter")
    return parser.parse_args()


async def main() -> None:
    args = _parse_cli_args()
    local_input: dict[str, Any] | None = None
    if args.condition:
        local_input = {
            "mode": "catalyst_screen",
            "condition": args.condition,
            "sponsor": args.sponsor,
        }
    elif args.drugs:
        local_input = {
            "mode": "drug_dossier",
            "drugNames": args.drugs,
            "sponsor": args.sponsor,
        }
    elif args.input:
        p = Path(args.input)
        if p.exists():
            local_input = json.loads(p.read_text(encoding="utf-8"))
        else:
            local_input = json.loads(args.input)
    await run_actor(local_input=local_input, local_output_path=args.output)


if __name__ == "__main__":
    asyncio.run(main())
