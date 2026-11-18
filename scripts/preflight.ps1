# preflight.ps1 — install and verify CloudForge toolchain
# Run from repo root: .\scripts\preflight.ps1

$ErrorActionPreference = "Continue"

# Required for D2 (Kubernetes + Helm)
$required = [ordered]@{
    "kind"    = "Kubernetes.kind"
    "kubectl" = "Kubernetes.kubectl"
    "helm"    = "Helm.Helm"
    "task"    = "Task.Task"
}

# Installed on the day they are used (D3, D4, D5)
$later = [ordered]@{
    "argocd"   = "Argoproj.ArgoCD"          # D3
    "trivy"    = "AquaSecurity.Trivy"       # D4
    "k6"       = "k6.k6"                    # D4
    "gitleaks" = "gitleaks.gitleaks"        # D4
    "tflint"   = "tflint.tflint"            # D5
    "checkov"  = "bridgecrew.checkov"       # D5
}

function Test-Tool {
    param([string]$Name)
    return $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Install-Tool {
    param([string]$Name, [string]$WingetId)
    Write-Host "  Installing $Name ($WingetId)..." -ForegroundColor Yellow
    $result = winget install --id $WingetId --accept-source-agreements --accept-package-agreements --silent 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  Install failed. Last line: $($result | Select-Object -Last 1)" -ForegroundColor Red
        return $false
    }
    return $true
}

Write-Host "`n=== CloudForge preflight ===`n" -ForegroundColor Cyan

$newlyInstalled = @()
$stillMissing = @()

Write-Host "Required (D2):" -ForegroundColor Cyan
foreach ($name in $required.Keys) {
    if (Test-Tool $name) {
        Write-Host "  [OK]      $name" -ForegroundColor Green
    } else {
        Write-Host "  [MISSING] $name" -ForegroundColor Yellow
        if (Install-Tool $name $required[$name]) {
            $newlyInstalled += $name
        } else {
            $stillMissing += $name
        }
    }
}

Write-Host "`nLater days:" -ForegroundColor Cyan
foreach ($name in $later.Keys) {
    if (Test-Tool $name) {
        Write-Host "  [OK]      $name" -ForegroundColor Green
    } else {
        Write-Host "  [LATER]   $name (install on the day it's used)" -ForegroundColor DarkGray
    }
}

Write-Host "`n=== Summary ===`n" -ForegroundColor Cyan

if ($stillMissing.Count -eq 0 -and $newlyInstalled.Count -eq 0) {
    Write-Host "All required tools present." -ForegroundColor Green
} elseif ($newlyInstalled.Count -gt 0) {
    Write-Host "Newly installed (reopen PowerShell so PATH updates):" -ForegroundColor Yellow
    $newlyInstalled | ForEach-Object { Write-Host "  - $_" }
} else {
    Write-Host "Still missing (check winget output above):" -ForegroundColor Red
    $stillMissing | ForEach-Object { Write-Host "  - $_" }
    exit 1
}

Write-Host "`nNext: kind create cluster --config kind/cluster.yaml`n" -ForegroundColor White