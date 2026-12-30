"""Cross-correlated ClinicalTrials.gov v2 + openFDA regulatory & pharmacovigilance engine."""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import httpx

CT_BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
FDA_DRUGSFDA_URL = "https://api.fda.gov/drug/drugsfda.json"
FDA_ENFORCEMENT_URL = "https://api.fda.gov/drug/enforcement.json"
FDA_FAERS_URL = "https://api.fda.gov/drug/event.json"

DEFAULT_USER_AGENT = (
    "BiopharmaRegulatoryIntel/1.0 (+https://github.com/CcFuture-lhy/apify-mcp-actors)"
)


def _sanitize_fda_term(term: str) -> str:
    """Escape characters that break openFDA Lucene query syntax."""
    cleaned = re.sub(r'["\\+\-&|!(){}\[\]^~*?:;/]', " ", term).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def _parse_ct_study(study: dict[str, Any]) -> dict[str, Any]:
    ps = study.get("protocolSection") or {}
    ident = ps.get("identificationModule") or {}
    status = ps.get("statusModule") or {}
    design = ps.get("designModule") or {}
    conds = ps.get("conditionsModule") or {}
    arms = ps.get("armsInterventionsModule") or {}
    sponsors = ps.get("sponsorCollaboratorsModule") or {}

    interventions = [
        {
            "name": iv.get("name", ""),
            "type": iv.get("type", ""),
        }
        for iv in (arms.get("interventions") or [])[:6]
        if iv.get("name")
    ]
    nct_id = ident.get("nctId", "")
    primary_comp = (status.get("primaryCompletionDateStruct") or {}).get("date")
    comp_date = (status.get("completionDateStruct") or {}).get("date")
    start_date = (status.get("startDateStruct") or {}).get("date")
    phases = design.get("phases") or []
    enrollment_info = design.get("enrollmentInfo") or {}

    return {
        "nct_id": nct_id,
        "url": f"https://clinicaltrials.gov/study/{nct_id}" if nct_id else None,
        "brief_title": ident.get("briefTitle", ""),
        "overall_status": status.get("overallStatus", ""),
        "phases": phases,
        "study_type": design.get("studyType", ""),
        "enrollment": enrollment_info.get("count"),
        "lead_sponsor": (sponsors.get("leadSponsor") or {}).get("name", ""),
        "lead_sponsor_class": (sponsors.get("leadSponsor") or {}).get("class", ""),
        "conditions": (conds.get("conditions") or [])[:6],
        "interventions": interventions,
        "start_date": start_date,
        "primary_completion_date": primary_comp,
        "completion_date": comp_date,
        "last_update_post_date": (status.get("lastUpdatePostDateStruct") or {}).get("date"),
    }


async def _get_json_safe(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
) -> tuple[int | None, dict[str, Any] | None, str | None]:
    try:
        resp = await client.get(url, params=params)
        if resp.status_code == 404:
            # openFDA returns 404 when a valid search yields 0 matches
            return 404, None, None
        resp.raise_for_status()
        return resp.status_code, resp.json(), None
    except Exception as exc:
        return getattr(getattr(exc, "response", None), "status_code", None), None, f"{type(exc).__name__}: {exc}"


async def fetch_clinical_trials(
    client: httpx.AsyncClient,
    *,
    intervention: str = "",
    condition: str = "",
    sponsor: str = "",
    status: str = "RECRUITING",
    max_results: int = 10,
) -> dict[str, Any]:
    """Query ClinicalTrials.gov API v2 and return structured trial catalyst records."""
    params: dict[str, Any] = {
        "pageSize": max(1, min(int(max_results), 50)),
        "countTotal": "true",
        "sort": "LastUpdatePostDate:desc",
    }
    if intervention:
        params["query.intr"] = intervention
    if condition:
        params["query.cond"] = condition
    if sponsor:
        params["query.spons"] = sponsor
    if status and status.upper() != "ALL":
        params["filter.overallStatus"] = status.upper()

    code, data, err = await _get_json_safe(client, CT_BASE_URL, params)
    if err or not data:
        return {
            "source": "ClinicalTrials.gov API v2",
            "total_matching_studies": 0,
            "returned_count": 0,
            "phase_distribution": {},
            "upcoming_catalysts": [],
            "studies": [],
            "error": err,
            "http_status": code,
        }

    raw_studies = data.get("studies") or []
    parsed = [_parse_ct_study(s) for s in raw_studies]

    phase_counter: Counter[str] = Counter()
    for st in parsed:
        for ph in st["phases"] or ["NA"]:
            phase_counter[ph] += 1

    today_prefix = datetime.now(timezone.utc).strftime("%Y-%m")
    catalysts = [
        {
            "nct_id": st["nct_id"],
            "primary_completion_date": st["primary_completion_date"],
            "phases": st["phases"],
            "overall_status": st["overall_status"],
            "lead_sponsor": st["lead_sponsor"],
            "enrollment": st["enrollment"],
            "brief_title": st["brief_title"],
            "url": st["url"],
        }
        for st in parsed
        if st.get("primary_completion_date") and st["primary_completion_date"] >= today_prefix
    ]
    catalysts.sort(key=lambda x: x["primary_completion_date"])

    return {
        "source": "ClinicalTrials.gov API v2",
        "total_matching_studies": data.get("totalCount", len(parsed)),
        "returned_count": len(parsed),
        "phase_distribution": dict(phase_counter),
        "upcoming_catalysts": catalysts[:10],
        "studies": parsed,
        "error": None,
    }


async def fetch_fda_approvals(
    client: httpx.AsyncClient,
    drug_name: str,
    *,
    limit: int = 5,
    api_key: str = "",
) -> dict[str, Any]:
    """Query openFDA Drugs@FDA for official NDA/BLA approvals, sponsors, and products."""
    term = _sanitize_fda_term(drug_name)
    search = f'openfda.generic_name:"{term}" OR openfda.brand_name:"{term}" OR products.active_ingredients.name:"{term}"'
    params: dict[str, Any] = {"search": search, "limit": max(1, min(limit, 20))}
    if api_key:
        params["api_key"] = api_key

    code, data, err = await _get_json_safe(client, FDA_DRUGSFDA_URL, params)
    if code == 404 or not data:
        return {
            "source": "openFDA Drugs@FDA",
            "total_applications": 0,
            "applications": [],
            "error": err,
        }

    total = ((data.get("meta") or {}).get("results") or {}).get("total", 0)
    apps: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        openfda = item.get("openfda") or {}
        products = item.get("products") or []
        submissions = item.get("submissions") or []
        orig_dates = [
            s.get("submission_status_date")
            for s in submissions
            if s.get("submission_type") == "ORIG" and s.get("submission_status_date")
        ]
        apps.append(
            {
                "application_number": item.get("application_number", ""),
                "sponsor_name": item.get("sponsor_name", ""),
                "brand_names": (openfda.get("brand_name") or [])[:5],
                "generic_names": (openfda.get("generic_name") or [])[:5],
                "routes": (openfda.get("route") or [])[:4],
                "original_approval_date": min(orig_dates) if orig_dates else None,
                "product_count": len(products),
                "sample_products": [
                    {
                        "brand_name": p.get("brand_name", ""),
                        "dosage_form": p.get("dosage_form", ""),
                        "marketing_status": p.get("marketing_status", ""),
                    }
                    for p in products[:3]
                ],
            }
        )

    return {
        "source": "openFDA Drugs@FDA",
        "total_applications": total,
        "applications": apps,
        "error": None,
    }


async def fetch_fda_recalls(
    client: httpx.AsyncClient,
    query: str,
    *,
    classification: str = "",
    limit: int = 5,
    api_key: str = "",
) -> dict[str, Any]:
    """Query openFDA Drug Enforcement Reports for Class I/II/III recalls."""
    term = _sanitize_fda_term(query)
    search_parts = [f'(product_description:"{term}" OR openfda.generic_name:"{term}" OR openfda.brand_name:"{term}" OR recalling_firm:"{term}")']
    if classification:
        cls_clean = _sanitize_fda_term(classification)
        search_parts.append(f'classification:"{cls_clean}"')
    params: dict[str, Any] = {
        "search": " AND ".join(search_parts),
        "limit": max(1, min(limit, 25)),
        "sort": "report_date:desc",
    }
    if api_key:
        params["api_key"] = api_key

    code, data, err = await _get_json_safe(client, FDA_ENFORCEMENT_URL, params)
    if code == 404 or not data:
        return {
            "source": "openFDA Drug Enforcement",
            "total_recalls": 0,
            "class_counts": {"Class I": 0, "Class II": 0, "Class III": 0},
            "recalls": [],
            "error": err,
        }

    total = ((data.get("meta") or {}).get("results") or {}).get("total", 0)
    class_counts = {"Class I": 0, "Class II": 0, "Class III": 0}
    recalls: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        cls = item.get("classification", "")
        if cls in class_counts:
            class_counts[cls] += 1
        recalls.append(
            {
                "recall_number": item.get("recall_number", ""),
                "classification": cls,
                "status": item.get("status", ""),
                "report_date": item.get("report_date", ""),
                "recalling_firm": item.get("recalling_firm", ""),
                "voluntary_mandated": item.get("voluntary_mandated", ""),
                "reason_for_recall": (item.get("reason_for_recall") or "")[:320],
                "product_description": (item.get("product_description") or "")[:240],
                "distribution_pattern": (item.get("distribution_pattern") or "")[:160],
            }
        )

    return {
        "source": "openFDA Drug Enforcement",
        "total_recalls": total,
        "class_counts": class_counts,
        "recalls": recalls,
        "error": None,
    }


async def fetch_faers_signals(
    client: httpx.AsyncClient,
    drug_name: str,
    *,
    top_n: int = 10,
    api_key: str = "",
) -> dict[str, Any]:
    """Query openFDA FAERS adverse event counts and top MedDRA reactions via server-side aggregation."""
    term = _sanitize_fda_term(drug_name)
    search_expr = (
        f'patient.drug.openfda.generic_name:"{term}"'
        f' OR patient.drug.openfda.brand_name:"{term}"'
        f' OR patient.drug.medicinalproduct:"{term}"'
    )

    base_params: dict[str, Any] = {"search": search_expr}
    if api_key:
        base_params["api_key"] = api_key

    # Parallel calls: (1) top reactions count, (2) total & serious report count
    p_react = {**base_params, "count": "patient.reaction.reactionmeddrapt.exact", "limit": max(1, min(top_n, 25))}
    p_serious = {**base_params, "count": "serious"}

    (c_r, d_r, e_r), (c_s, d_s, e_s) = await asyncio.gather(
        _get_json_safe(client, FDA_FAERS_URL, p_react),
        _get_json_safe(client, FDA_FAERS_URL, p_serious),
    )

    if (c_r == 404 or not d_r) and (c_s == 404 or not d_s):
        return {
            "source": "openFDA FAERS",
            "total_reports": 0,
            "serious_reports": 0,
            "non_serious_reports": 0,
            "serious_ratio": 0.0,
            "top_adverse_reactions": [],
            "error": e_r or e_s,
        }

    serious_reports = 0
    non_serious_reports = 0
    if d_s and d_s.get("results"):
        for bucket in d_s["results"]:
            if str(bucket.get("term")) == "1":
                serious_reports = int(bucket.get("count", 0))
            elif str(bucket.get("term")) == "2":
                non_serious_reports = int(bucket.get("count", 0))

    total_reports = serious_reports + non_serious_reports
    serious_ratio = round(serious_reports / total_reports, 3) if total_reports > 0 else 0.0
    top_reactions = [
        {"reaction": r.get("term", ""), "report_count": int(r.get("count", 0))}
        for r in (d_r.get("results") or [] if d_r else [])[:top_n]
    ]

    return {
        "source": "openFDA FAERS",
        "total_reports": total_reports,
        "serious_reports": serious_reports,
        "non_serious_reports": non_serious_reports,
        "serious_ratio": serious_ratio,
        "top_adverse_reactions": top_reactions,
        "error": None,
    }


def compute_risk_and_summary(
    drug_name: str,
    trials: dict[str, Any],
    approvals: dict[str, Any],
    recalls: dict[str, Any],
    faers: dict[str, Any],
) -> dict[str, Any]:
    """Derive deterministic risk flags, regulatory maturity, clinical momentum, and LLM-ready summary."""
    risk_flags: list[str] = []
    risk_points = 0

    class_1 = recalls.get("class_counts", {}).get("Class I", 0)
    class_2 = recalls.get("class_counts", {}).get("Class II", 0)
    total_recalls = recalls.get("total_recalls", 0)
    serious_reports = faers.get("serious_reports", 0)
    serious_ratio = faers.get("serious_ratio", 0.0)

    if class_1 > 0:
        risk_points += 3
        risk_flags.append(f"{class_1} Class I (highest severity) FDA recall(s) detected in sample.")
    if class_2 > 0 or total_recalls >= 3:
        risk_points += 1
        risk_flags.append(f"{total_recalls} total FDA enforcement recall record(s) matched.")
    if serious_reports >= 10_000:
        risk_points += 2
        risk_flags.append(
            f"High FAERS serious report volume ({serious_reports:,} serious reports; {serious_ratio:.0%} of matched reports)."
        )
    elif serious_reports >= 1_000 and serious_ratio >= 0.65:
        risk_points += 1
        risk_flags.append(
            f"Elevated serious adverse event ratio ({serious_ratio:.0%} across {faers.get('total_reports', 0):,} FAERS reports)."
        )

    if risk_points >= 4:
        safety_risk_level = "high"
    elif risk_points >= 2:
        safety_risk_level = "elevated"
    elif risk_points == 1:
        safety_risk_level = "moderate"
    else:
        safety_risk_level = "low"

    is_approved = approvals.get("total_applications", 0) > 0
    active_trials_total = trials.get("total_matching_studies", 0)
    nearest_catalyst = (
        trials["upcoming_catalysts"][0] if trials.get("upcoming_catalysts") else None
    )

    if is_approved:
        regulatory_maturity = "fda_approved"
    elif active_trials_total > 0:
        regulatory_maturity = "clinical_stage"
    else:
        regulatory_maturity = "unmatched_or_preclinical"

    if active_trials_total >= 50:
        clinical_momentum = "high"
    elif active_trials_total >= 10:
        clinical_momentum = "moderate"
    elif active_trials_total > 0:
        clinical_momentum = "early"
    else:
        clinical_momentum = "none_found"

    top_reaction_names = [r["reaction"] for r in faers.get("top_adverse_reactions", [])[:3]]
    summary_parts = [
        f"{drug_name}: regulatory_maturity={regulatory_maturity} ({approvals.get('total_applications', 0)} Drugs@FDA apps),",
        f"{active_trials_total} matching ClinicalTrials.gov studies (momentum={clinical_momentum}),",
        f"{total_recalls} FDA recall(s),",
        f"{faers.get('total_reports', 0):,} FAERS reports ({serious_ratio:.0%} serious).",
    ]
    if nearest_catalyst:
        summary_parts.append(
            f"Nearest primary completion catalyst: {nearest_catalyst['nct_id']} ({nearest_catalyst['primary_completion_date']})."
        )
    if top_reaction_names:
        summary_parts.append(f"Top FAERS reactions: {', '.join(top_reaction_names)}.")

    return {
        "regulatory_maturity": regulatory_maturity,
        "clinical_momentum": clinical_momentum,
        "safety_risk_level": safety_risk_level,
        "risk_flags": risk_flags,
        "nearest_catalyst": nearest_catalyst,
        "executive_summary": " ".join(summary_parts),
    }


async def build_drug_dossier(
    drug_name: str,
    *,
    sponsor: str = "",
    trial_status: str = "RECRUITING",
    max_trials: int = 10,
    max_recalls: int = 5,
    top_reactions: int = 10,
    api_key: str = "",
    timeout_seconds: float = 20.0,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Build a 4-source regulatory, clinical catalyst, and pharmacovigilance dossier for 1 drug."""
    cleaned = drug_name.strip()
    if not cleaned:
        raise ValueError("drug_name cannot be empty")

    generated_at = datetime.now(timezone.utc).isoformat()
    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )

    try:
        trials, approvals, recalls, faers = await asyncio.gather(
            fetch_clinical_trials(
                client,
                intervention=cleaned,
                sponsor=sponsor,
                status=trial_status,
                max_results=max_trials,
            ),
            fetch_fda_approvals(client, cleaned, limit=5, api_key=api_key),
            fetch_fda_recalls(client, cleaned, limit=max_recalls, api_key=api_key),
            fetch_faers_signals(client, cleaned, top_n=top_reactions, api_key=api_key),
        )

        assessment = compute_risk_and_summary(cleaned, trials, approvals, recalls, faers)

        return {
            "drug_name": cleaned,
            "generated_at": generated_at,
            "assessment": assessment,
            "clinical_trials": trials,
            "fda_approvals": approvals,
            "fda_recalls": recalls,
            "faers_pharmacovigilance": faers,
        }
    finally:
        if owns_client:
            await client.aclose()


async def screen_clinical_catalysts(
    *,
    condition: str = "",
    intervention: str = "",
    sponsor: str = "",
    status: str = "RECRUITING",
    max_results: int = 15,
    timeout_seconds: float = 20.0,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Screen ClinicalTrials.gov v2 studies by condition/intervention/sponsor and rank upcoming catalysts."""
    if not any([condition.strip(), intervention.strip(), sponsor.strip()]):
        raise ValueError("Provide at least one filter: condition, intervention, or sponsor.")

    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json"},
            follow_redirects=True,
        )
    try:
        result = await fetch_clinical_trials(
            client,
            intervention=intervention.strip(),
            condition=condition.strip(),
            sponsor=sponsor.strip(),
            status=status,
            max_results=max_results,
        )
        result["query"] = {
            "condition": condition.strip(),
            "intervention": intervention.strip(),
            "sponsor": sponsor.strip(),
            "status": status,
        }
        result["generated_at"] = datetime.now(timezone.utc).isoformat()
        return result
    finally:
        if owns_client:
            await client.aclose()
