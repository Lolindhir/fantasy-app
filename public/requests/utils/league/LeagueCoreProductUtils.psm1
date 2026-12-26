# Consumer adapter for the Shared Derived league-core family (Issue #2058, ADR-121).
# It reads no canonical or provider file: tools/league_core.py joins the persisted products league-core, league-rosters and league-teams.

function Get-LeagueCoreProduct {
    param(
        [Parameter(Mandatory = $true)][string]$CanonicalLeagueID,
        [Parameter(Mandatory = $true)][int]$Season,
        [Parameter(Mandatory = $true)][string]$RepoRoot
    )

    $toolPath = Join-Path $RepoRoot "tools/league_core.py"
    if (-not (Test-Path $toolPath)) {
        throw "League core tool missing at '$toolPath'."
    }

    $python = $null
    foreach ($name in @("python3", "python")) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($command) { $python = $command.Source; break }
    }
    if (-not $python) { throw "Python is required for the shared league core product." }

    $output = & $python $toolPath current --league $CanonicalLeagueID --season $Season --repo-root $RepoRoot 2>&1
    $exitCode = $LASTEXITCODE
    $outputText = (@($output) | ForEach-Object { [string]$_ }) -join [Environment]::NewLine
    if ($exitCode -ne 0) {
        throw "Shared league core product failed with exit code $exitCode. $outputText"
    }

    try {
        $product = $outputText | ConvertFrom-Json
        # ConvertFrom-Json unrolls a one-element bracket array into a bare object; League.json needs arrays (the legacy modules returned arrays).
        if ($null -ne $product.Playoffs) {
            foreach ($bracketName in @("WinnersBracket", "LosersBracket")) {
                if ($product.Playoffs.PSObject.Properties[$bracketName]) {
                    $product.Playoffs.$bracketName = @($product.Playoffs.$bracketName)
                }
            }
        }
        return $product
    }
    catch {
        throw "Shared league core product returned invalid JSON. $outputText"
    }
}

Export-ModuleMember -Function Get-LeagueCoreProduct
