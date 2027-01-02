# Biopharma Drug & Clinical Catalyst Intelligence (`ClinicalTrials.gov v2` + `openFDA`)

[![Apify Store](https://img.shields.io/badge/Apify%20Store-ccfuture--studio%2Fbiopharma--regulatory--intel-00C266?logo=apify)](https://apify.com/ccfuture-studio/biopharma-regulatory-intel)
[![MCP Compatible](https://img.shields.io/badge/MCP-Claude%20%7C%20Cursor%20%7C%20Windsurf-6366F1)](#connect-via-mcp-claude-desktop-cursor-windsurf)

Cross-correlate **four official U.S. federal clinical & regulatory APIs** into one deterministic, AI-ready JSON dossier — **zero API keys required, zero CAPTCHAs, zero brittle HTML scraping**, built as **both an Apify Store Actor** and a **zero-dependency stdio MCP Server**.

---

## The Problem: Fragmented Federal Pharma Data Slows Analysts & AI Agents

Biotech analysts, pharma BD teams, and healthcare AI agents have to stitch together four separate government endpoints with incompatible query grammars (ClinicalTrials.gov v2 REST filters, openFDA Lucene syntax, and FAERS server-side aggregations) just to answer a single due-diligence question: *"Is this drug FDA-approved, when is its next Phase 2/3 readout, and are there active recalls or serious safety signals?"*

## The Solution: 4-Source Parallel Cross-Correlation in One Tool Call

In one parallel async pass (`256 MB` memory, no headless browser), this Actor & MCP Server fetches, normalizes, and scores:

1. **ClinicalTrials.gov API v2 (`/api/v2/studies`)** — Matching recruiting/active/completed studies, phase distribution, enrollment, lead sponsors, and **chronologically sorted upcoming primary completion catalysts**.
2. **openFDA Drugs@FDA (`/drug/drugsfda.json`)** — Official NDA/BLA/ANDA application numbers, sponsor names, brand/generic mappings, dosage forms, marketing status, and original approval dates.
3. **openFDA Enforcement Reports (`/drug/enforcement.json`)** — Class I, Class II, and Class III drug recalls, ongoing vs. terminated status, recalling firm, voluntary/mandated classification, and recall reasons.
4. **openFDA FAERS Pharmacovigilance (`/drug/event.json` aggregation)** — Server-side aggregated top MedDRA adverse reaction terms + serious vs. non-serious report volume and serious ratio (no gigabyte XML downloads).
5. **Deterministic Risk & Catalyst Assessment** — Produces `regulatory_maturity`, `clinical_momentum`, `safety_risk_level` (`low` / `moderate` / `elevated` / `high`), `risk_flags`, `nearest_catalyst`, and a token-efficient `executive_summary`.

---

## Connect via MCP (Claude Desktop, Cursor, Windsurf)

### Option A: Hosted Cloud MCP via Apify (`https://mcp.apify.com`) — Zero Local Install

Add this to **Claude Desktop**, **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`~/.codeium/windsurf/mcp_config.json`):

```json
{
  "mcpServers": {
    "apify-biopharma-intel": {
      "type": "http",
      "url": "https://mcp.apify.com/?tools=ccfuture-studio/biopharma-regulatory-intel"
    }
  }
}
```

### Option B: Local Zero-Dependency Stdio MCP Server

```bash
git clone https://github.com/CcFuture-lhy/apify-mcp-actors.git
cd apify-mcp-actors/biopharma-regulatory-intel
pip install -r requirements.txt
```

**Claude Desktop** (`claude_desktop_config.json`), **Cursor** (`.cursor/mcp.json`), or **Windsurf** (`mcp_config.json`):

```json
{
  "mcpServers": {
    "biopharma-regulatory-intel": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/absolute/path/to/apify-mcp-actors/biopharma-regulatory-intel"
    }
  }
}
```

### Exposed MCP Tools

| Tool Name | Purpose | Key Parameters |
|---|---|---|
| `get_drug_regulatory_dossier` | Full 4-source dossier (trials + Drugs@FDA + recalls + FAERS) | `drug_name`, `sponsor=""`, `trial_status="RECRUITING"`, `max_trials=10` |
| `screen_clinical_catalysts` | Screen ClinicalTrials.gov v2 by condition, drug, or sponsor | `condition=""`, `intervention=""`, `sponsor=""`, `status="RECRUITING"`, `max_results=15` |
| `search_fda_recalls` | Query openFDA Drug Enforcement Reports by drug or firm | `query`, `classification=""`, `limit=10` |

---

## High-Value B2B Use Cases

- **Biotech Equity Research & Hedge Funds**: Track upcoming Phase 2/3 primary completion catalysts alongside live FDA recall and FAERS safety signals across entire drug watchlists.
- **Pharma Business Development & Competitive Intelligence**: Screen rival sponsor pipelines (`Eli Lilly`, `Novo Nordisk`, `Merck`, `Pfizer`) by therapeutic area on a weekly schedule.
- **Pharmacovigilance & Health-Tech AI Agents**: Ground Claude, Cursor, and enterprise medical research workflows in live U.S. federal data rather than stale model weights.

---

## Pay-Per-Event (PPE) Pricing on Apify Store

| Event Name | Description | Suggested Price (USD) |
|---|---|---|
| `apify-actor-start` | Flat run initialization | `$0.002` |
| `drug-dossier` | Full 4-source cross-correlated dossier per drug | `$0.015` |
| `trial-catalyst-item` | Single clinical trial catalyst record in `catalyst_screen` mode | `$0.003` |

*Cost example:* Generating 20 full 4-source drug dossiers for an entire biotech coverage universe costs just **`$0.302`**.

---

## Sample Input & Output

### Example Input (`drug_dossier` mode)

```json
{
  "mode": "drug_dossier",
  "drugNames": ["semaglutide", "pembrolizumab"],
  "trialStatus": "RECRUITING",
  "maxTrialsPerDrug": 10,
  "maxRecalls": 5,
  "topAdverseReactions": 10
}
```

### Example Input (`catalyst_screen` mode)

```json
{
  "mode": "catalyst_screen",
  "condition": "obesity",
  "sponsor": "Eli Lilly",
  "trialStatus": "RECRUITING",
  "maxTrialsPerDrug": 15
}
```

### Example Output (Abbreviated from Live Run)

```json
{
  "drug_name": "semaglutide",
  "generated_at": "2026-12-30T09:56:51.594445+00:00",
  "assessment": {
    "regulatory_maturity": "fda_approved",
    "clinical_momentum": "high",
    "safety_risk_level": "elevated",
    "risk_flags": [
      "60 total FDA enforcement recall record(s) matched.",
      "Elevated serious adverse event ratio (76% across 8,259 FAERS reports)."
    ],
    "nearest_catalyst": {
      "nct_id": "NCT07668388",
      "primary_completion_date": "2027-10-04",
      "phases": ["PHASE2"],
      "lead_sponsor": "Novo Nordisk A/S",
      "enrollment": 300
    },
    "executive_summary": "semaglutide: regulatory_maturity=fda_approved (7 Drugs@FDA apps), 193 matching ClinicalTrials.gov studies (momentum=high), 60 FDA recall(s), 8,259 FAERS reports (76% serious). Nearest primary completion catalyst: NCT07668388 (2027-10-04). Top FAERS reactions: NAUSEA, VOMITING, DIARRHOEA."
  },
  "clinical_trials": {
    "total_matching_studies": 193,
    "phase_distribution": { "PHASE3": 5, "PHASE2": 3, "NA": 1, "PHASE4": 1 }
  },
  "fda_approvals": { "total_applications": 7 },
  "fda_recalls": { "total_recalls": 60 },
  "faers_pharmacovigilance": {
    "total_reports": 8259,
    "serious_reports": 6257,
    "serious_ratio": 0.758,
    "top_adverse_reactions": [
      { "reaction": "NAUSEA", "report_count": 1159 },
      { "reaction": "VOMITING", "report_count": 1019 },
      { "reaction": "DIARRHOEA", "report_count": 688 }
    ]
  }
}
```

See [`sample_output.json`](./sample_output.json) for full live-verified dossiers against `ClinicalTrials.gov v2` and `api.fda.gov`.

## Local CLI & Tests

```bash
# Run CLI dossier build
python -m src --drugs semaglutide pembrolizumab --output sample_output.json

# Run unit & MCP JSON-RPC tests
python -m pytest tests -v
```

> **Compliance & Disclaimer**: Uses 100% public U.S. government APIs (`ClinicalTrials.gov API v2` and `openFDA`). FAERS reports are spontaneous adverse event reports and do not establish clinical causality. For informational and research workflows only.
