# Biopharma Drug & Clinical Catalyst Intelligence (`ClinicalTrials.gov v2` + `openFDA`)

One structured JSON dossier cross-correlating **four official U.S. federal regulatory & clinical APIs** in parallel — **zero API keys required, zero CAPTCHAs, zero brittle HTML scraping**, built for both **Apify Store Pay-Per-Event (PPE)** and **native MCP (Model Context Protocol)** agents.

## What It Cross-Correlates in One Call

Instead of forcing analysts or AI agents to stitch together four separate government APIs with different query grammars, this Actor fetches, normalizes, and scores:

1. **ClinicalTrials.gov API v2 (`/api/v2/studies`)** — Matching active/recruiting/completed studies, phase distribution, enrollment, lead sponsors, and **chronologically sorted upcoming primary completion catalysts**.
2. **openFDA Drugs@FDA (`/drug/drugsfda.json`)** — Official NDA/BLA application numbers, sponsor names, brand/generic mappings, dosage forms, marketing status, and original approval dates.
3. **openFDA Enforcement Reports (`/drug/enforcement.json`)** — Class I, Class II, and Class III recalls, ongoing vs. terminated status, recalling firm, voluntary/mandated classification, and recall reasons.
4. **openFDA FAERS Pharmacovigilance (`/drug/event.json` aggregation)** — Server-side aggregated top MedDRA adverse reaction terms + serious vs. non-serious report volume and serious ratio (no gigabyte XML downloads!).
5. **Deterministic Risk & Catalyst Assessment** — Produces `regulatory_maturity`, `clinical_momentum`, `safety_risk_level` (`low` / `moderate` / `elevated` / `high`), `risk_flags`, `nearest_catalyst`, and a token-efficient `executive_summary`.

## High-Value B2B Use Cases

- **Biotech Equity Research & Hedge Funds**: Track upcoming Phase 2/3 primary completion catalysts alongside live FDA recall and FAERS safety signals across entire drug watchlists.
- **Pharma Business Development & Competitive Intelligence**: Screen rival sponsor pipelines (`Eli Lilly`, `Novo Nordisk`, `Merck`, etc.) by therapeutic area on a weekly schedule.
- **Pharmacovigilance & Health-Tech AI Agents**: Ground Claude/Cursor/enterprise medical workflows in live, authoritative U.S. government data rather than static model weights.

## Pay-Per-Event (PPE) Pricing

| Event Name | Description | Suggested Price (USD) |
|---|---|---|
| `apify-actor-start` | Flat run initialization | `$0.002` |
| `drug-dossier` | Full 4-source cross-correlated dossier per drug | `$0.015` |
| `trial-catalyst-item` | Single clinical trial catalyst record in `catalyst_screen` mode | `$0.003` |

*Cost example:* Generating 20 full 4-source drug dossiers for an entire biotech coverage universe costs just **`$0.302`**.

## Example Input (`drug_dossier` mode)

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

## Example Input (`catalyst_screen` mode)

```json
{
  "mode": "catalyst_screen",
  "condition": "obesity",
  "sponsor": "Eli Lilly",
  "trialStatus": "RECRUITING",
  "maxTrialsPerDrug": 15
}
```

See [`sample_output.json`](./sample_output.json) for real live-verified output against `ClinicalTrials.gov v2` and `api.fda.gov`.

## Dual-Mode MCP Server (Claude Desktop / Cursor / Antigravity)

```json
{
  "mcpServers": {
    "biopharma-regulatory-intel": {
      "command": "python",
      "args": ["-m", "src.mcp_server"],
      "cwd": "/path/to/biopharma-regulatory-intel"
    }
  }
}
```

Exposed MCP tools:
- `get_drug_regulatory_dossier(drug_name, sponsor="", trial_status="RECRUITING", max_trials=10, max_recalls=5, top_reactions=10)`
- `screen_clinical_catalysts(condition="", intervention="", sponsor="", status="RECRUITING", max_results=15)`
- `search_fda_recalls(query, classification="", limit=10)`

## Local CLI Usage

```bash
python -m src --drugs semaglutide pembrolizumab --output sample_output.json
```

> **Compliance & Disclaimer**: Uses 100% public U.S. government APIs (`ClinicalTrials.gov API v2` and `openFDA`). FAERS reports are spontaneous adverse event reports and do not establish clinical causality. For informational and research workflows only.
