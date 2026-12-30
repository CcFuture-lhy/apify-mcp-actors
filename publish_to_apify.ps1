<#
.SYNOPSIS
    One-command publisher to deploy both Apify + MCP Actors to Apify Store.
.DESCRIPTION
    1. Checks Node/npx and Apify CLI (installs apify-cli if missing or runs via npx).
    2. Ensures you are logged into Apify (`apify login`).
    3. Validates `.actor/` configs and pushes both Actors (`apify push`).
    4. Prints the exact Apify Console Pay-Per-Event (PPE) monetization setup checklist.
#>
[CmdletBinding()]
param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Actors = @(
    @{
        Dir = "agent-web-readiness-auditor"
        Title = "Agentic Web & AI-Discovery Readiness Auditor (A2A, MCP, llms.txt & Security)"
        Events = @(
            'apify-actor-start  = $0.001 USD (flat run start)',
            'domain-audit       = $0.005 USD (per domain audited)',
            'artifact-bundle    = $0.010 USD (per generated llms.txt + agent.json bundle)'
        )
    },
    @{
        Dir = "biopharma-regulatory-intel"
        Title = "Biopharma Drug & Clinical Catalyst Intelligence (ClinicalTrials.gov v2 + openFDA)"
        Events = @(
            'apify-actor-start   = $0.002 USD (flat run start)',
            'drug-dossier        = $0.015 USD (per 4-source drug dossier)',
            'trial-catalyst-item = $0.003 USD (per clinical catalyst item in screen mode)'
        )
    }
)

Write-Host "=== Apify Store 60-Second Publisher ===" -ForegroundColor Cyan

# Step 1: Locate apify CLI
$apifyCmd = Get-Command apify -ErrorAction SilentlyContinue
if (-not $apifyCmd) {
    Write-Host "Apify CLI not found globally. Installing via npm install -g apify-cli..." -ForegroundColor Yellow
    if (-not $DryRun) {
        npm install -g apify-cli
    }
}

# Step 2: Check authentication
Write-Host "`n[1/3] Checking Apify authentication..." -ForegroundColor Cyan
if (-not $DryRun) {
    $infoOut = & apify info 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Not logged in yet. Launching 'apify login'..." -ForegroundColor Yellow
        apify login
        if ($LASTEXITCODE -ne 0) {
            throw "Apify login failed. Run 'apify login' manually and retry."
        }
    } else {
        Write-Host ($infoOut | Out-String).Trim() -ForegroundColor Green
    }
} else {
    Write-Host "[DryRun] Skipping 'apify login' check." -ForegroundColor DarkGray
}

# Step 3: Validate & push each Actor
Write-Host "`n[2/3] Validating and pushing Actors to Apify Cloud..." -ForegroundColor Cyan
foreach ($actor in $Actors) {
    $actorPath = Join-Path $RepoRoot $actor.Dir
    $actorJson = Join-Path $actorPath ".actor\actor.json"
    if (-not (Test-Path $actorJson)) {
        throw "Missing $actorJson"
    }
    Write-Host "`n--> Pushing $($actor.Dir) ($($actor.Title))" -ForegroundColor Green
    Push-Location $actorPath
    try {
        if ($DryRun) {
            Write-Host "    [DryRun] Would execute: apify push in $actorPath" -ForegroundColor DarkGray
        } else {
            apify push
            if ($LASTEXITCODE -ne 0) {
                throw "apify push failed for $($actor.Dir)"
            }
        }
    } finally {
        Pop-Location
    }
}

# Step 4: Monetization checklist
Write-Host "`n[3/3] Next Step: Enable Pay-Per-Event (PPE) Monetization in Apify Console (~30s)" -ForegroundColor Cyan
Write-Host "Open https://console.apify.com/actors -> Select each Actor -> Publication & Monetization:" -ForegroundColor White
foreach ($actor in $Actors) {
    Write-Host "`n  * $($actor.Dir):" -ForegroundColor Yellow
    Write-Host "    1. Publication tab -> Set visibility to 'Public' (Apify Store) + add categories (AI, Developer Tools / Finance & Healthcare)."
    Write-Host "    2. Monetization tab -> Choose 'Pay per event' and register events from .actor/pay_per_event.json:"
    foreach ($ev in $actor.Events) {
        Write-Host "       - $ev" -ForegroundColor Gray
    }
    Write-Host "    3. Payouts -> Connect PayPal, Wise, or Bank account under Account -> Payouts."
}
Write-Host "`nDone! Both Actors are ready to earn USD on Apify Store + Apify MCP Server." -ForegroundColor Green
