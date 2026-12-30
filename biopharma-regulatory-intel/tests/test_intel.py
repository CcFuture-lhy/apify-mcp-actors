"""Unit and MCP protocol tests for biopharma-regulatory-intel."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from src.intel import _sanitize_fda_term, build_drug_dossier, compute_risk_and_summary
from src.mcp_server import process_jsonrpc_message


def test_sanitize_fda_term_strips_lucene_special_chars() -> None:
    assert _sanitize_fda_term('ozempic "2mg" + (test)') == "ozempic 2mg test"


def test_build_drug_dossier_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        # Guard against double-encoding '+' into '%2B' in openFDA boolean operators
        assert "%2BOR%2B" not in url
        assert "%2BAND%2B" not in url
        if "clinicaltrials.gov" in url:
            return httpx.Response(
                200,
                json={
                    "totalCount": 42,
                    "studies": [
                        {
                            "protocolSection": {
                                "identificationModule": {
                                    "nctId": "NCT09999999",
                                    "briefTitle": "Phase 3 Study of Semaglutide",
                                },
                                "statusModule": {
                                    "overallStatus": "RECRUITING",
                                    "primaryCompletionDateStruct": {"date": "2028-06"},
                                    "completionDateStruct": {"date": "2028-12"},
                                },
                                "designModule": {
                                    "studyType": "INTERVENTIONAL",
                                    "phases": ["PHASE3"],
                                    "enrollmentInfo": {"count": 500},
                                },
                                "conditionsModule": {"conditions": ["Obesity"]},
                                "armsInterventionsModule": {
                                    "interventions": [{"name": "Semaglutide", "type": "DRUG"}]
                                },
                                "sponsorCollaboratorsModule": {
                                    "leadSponsor": {"name": "Novo Nordisk", "class": "INDUSTRY"}
                                },
                            }
                        }
                    ],
                },
            )
        if "drugsfda.json" in url:
            return httpx.Response(
                200,
                json={
                    "meta": {"results": {"total": 3}},
                    "results": [
                        {
                            "application_number": "NDA209637",
                            "sponsor_name": "NOVO NORDISK INC",
                            "openfda": {
                                "brand_name": ["OZEMPIC"],
                                "generic_name": ["SEMAGLUTIDE"],
                                "route": ["SUBCUTANEOUS"],
                            },
                            "products": [
                                {
                                    "brand_name": "OZEMPIC",
                                    "dosage_form": "SOLUTION",
                                    "marketing_status": "Prescription",
                                }
                            ],
                            "submissions": [
                                {"submission_type": "ORIG", "submission_status_date": "20171205"}
                            ],
                        }
                    ],
                },
            )
        if "enforcement.json" in url:
            return httpx.Response(
                200,
                json={
                    "meta": {"results": {"total": 1}},
                    "results": [
                        {
                            "recall_number": "D-0001-2026",
                            "classification": "Class II",
                            "status": "Ongoing",
                            "report_date": "20260115",
                            "recalling_firm": "Example Pharma",
                            "voluntary_mandated": "Voluntary: Firm initiated",
                            "reason_for_recall": "Labeling discrepancy",
                            "product_description": "Semaglutide injection",
                            "distribution_pattern": "Nationwide",
                        }
                    ],
                },
            )
        if "event.json" in url:
            if "count=serious" in url:
                return httpx.Response(
                    200,
                    json={"results": [{"term": 1, "count": 12000}, {"term": 2, "count": 8000}]},
                )
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"term": "NAUSEA", "count": 4500},
                        {"term": "VOMITING", "count": 2100},
                    ]
                },
            )
        return httpx.Response(404)

    async def _run() -> dict:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await build_drug_dossier("semaglutide", client=client)

    dossier = asyncio.run(_run())
    assert dossier["drug_name"] == "semaglutide"
    assert dossier["assessment"]["regulatory_maturity"] == "fda_approved"
    assert dossier["assessment"]["clinical_momentum"] == "moderate"
    assert dossier["assessment"]["safety_risk_level"] == "elevated"
    assert dossier["clinical_trials"]["total_matching_studies"] == 42
    assert dossier["clinical_trials"]["upcoming_catalysts"][0]["nct_id"] == "NCT09999999"
    assert dossier["fda_approvals"]["applications"][0]["application_number"] == "NDA209637"
    assert dossier["fda_recalls"]["class_counts"]["Class II"] == 1
    assert dossier["faers_pharmacovigilance"]["total_reports"] == 20000
    assert dossier["faers_pharmacovigilance"]["serious_ratio"] == 0.6


def test_mcp_jsonrpc_handshake_and_validation() -> None:
    init_resp = asyncio.run(
        process_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    )
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "biopharma-regulatory-intel"

    list_resp = asyncio.run(
        process_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    )
    assert list_resp is not None
    names = [t["name"] for t in list_resp["result"]["tools"]]
    assert set(names) == {
        "get_drug_regulatory_dossier",
        "screen_clinical_catalysts",
        "search_fda_recalls",
    }

    bad_call = asyncio.run(
        process_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_drug_regulatory_dossier", "arguments": {}},
            }
        )
    )
    assert bad_call is not None
    assert bad_call["result"]["isError"] is True
