# ELMS Crypto Trader: single-command supervised local validation
# Only local PowerShell can reach this computer's Python venv and runtime SQLite.
# This script does not install a task, execute orders, or upload account data.
param(
    [ValidateRange(1, 5)][int]$Cycles = 2,
    [switch]$TestsOnly,
    [ValidateRange(1, 7)][int]$Days = 2,
    [string]$PaperEquity = "10000"
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $repo
$python = Join-Path $repo ".venv\Scripts\python.exe"
$branch = "feature/coinbase-readonly-foundation"
$runtime = Join-Path $repo "runtime"
$logs = Join-Path $runtime "validation"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd_HHmmss")
$fullLog = Join-Path $logs ("check_" + $stamp + ".txt")
$latest = Join-Path $runtime "validation_latest.txt"
$results = New-Object System.Collections.Generic.List[string]
. (Join-Path $PSScriptRoot "validation_logging.ps1")

function Log-Line([string]$message) {
    $line = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ") + " " + $message
    Write-Host $line
    Write-ValidationLogText -Path $fullLog -Text ($line + [Environment]::NewLine)
    $script:results.Add($line)
}

function Run-Checked([string]$label, [string]$executable, [string[]]$arguments) {
    Log-Line "START $label"
    # Capture Python unittest's stderr as well as ordinary stdout.
    # No arbitrary Python or shell expressions are accepted from the caller.
    # Windows PowerShell 5.1 can represent normal native stderr output
    # (for example Git's 'From https://...' fetch progress) as ErrorRecord.
    # With ErrorActionPreference=Stop, that becomes a terminating exception
    # even when git/pip/python eventually exits successfully. Only the native
    # process EXIT CODE determines success; its stderr remains in the log.
    $priorErrorAction = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $output = & $executable @arguments 2>&1
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $priorErrorAction
    }
    if ($null -ne $output) {
        # One buffered append per command rather than hundreds of Add-Content
        # writer opens; Windows PowerShell 5.1 can otherwise raise
        # "Stream was not readable" while collecting verbose unittest output.
        $buffer = New-Object System.Text.StringBuilder
        foreach ($item in $output) {
            $line = [string]$item
            [void]$buffer.AppendLine($line)
            if ($label -ne "unit_tests") { Write-Host $line }
        }
        if ($buffer.Length -gt 0) {
            Write-ValidationLogText -Path $fullLog -Text $buffer.ToString()
        }
    }
    if ($code -ne 0) {
        throw "$label failed with exit code $code. See $fullLog"
    }
    if ($label -eq "unit_tests") {
        $summary = @($output | ForEach-Object { [string]$_ } | Where-Object {
            $_ -match '^Ran \d+ tests? in ' -or $_ -eq "OK"
        })
        foreach ($line in $summary) { Write-Host $line }
    }
    Log-Line "PASS $label"
}

try {
    Log-Line "ELMS LOCAL VALIDATION (no broker orders)"
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Python venv missing; expected .venv\Scripts\python.exe."
    }
    # Never reset, stash, overwrite, switch branches or merge non-fast-forward.
    $current = (& git branch --show-current 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $current -ne $branch) {
        throw "Expected checkout on $branch; currently $current. Refusing to switch branches automatically."
    }
    Run-Checked "git_pull" "git" @("pull", "--ff-only", "origin", $branch)
    Run-Checked "unit_tests" $python @("-m", "unittest", "discover", "-s", "tests", "-v")
    if (-not $TestsOnly) {
        # The path remains PRIVATE and is passed only to the existing read-only SDK process.
        $key = Join-Path $HOME "Desktop\CBONE\cdp_api_key.json"
        if (-not (Test-Path -LiteralPath $key -PathType Leaf)) {
            throw "Local Coinbase read-only credential file not found at the expected path."
        }
        Run-Checked "bounded_read_only_research" $python @(
            "run_research_session.py", "--key-file", $key,
            "--interval-seconds", "60", "--max-cycles", [string]$Cycles,
            "--days", [string]$Days, "--equity", $PaperEquity, "--adaptive-shadow"
        )
        Run-Checked "offline_paper_health" $python @("run_paper_health.py")
        Run-Checked "offline_research_readiness" $python @("run_research_readiness.py")
        Run-Checked "offline_forward_paper_fill_audit" $python @("run_forward_paper_audit.py")
        Run-Checked "offline_last_paper_trades" $python @("run_paper_trade_review.py", "--last", "5", "--json")
    }
    Log-Line "SUCCESS. No real Coinbase orders; the full local report is $fullLog"
    Copy-Item -LiteralPath $fullLog -Destination $latest -Force
    Write-Host "Latest validation report: $latest"
    exit 0
}
catch {
    Log-Line ("HALTED " + $_.Exception.Message)
    Copy-Item -LiteralPath $fullLog -Destination $latest -Force
    Write-Host "Inspect saved report: $latest"
    exit 1
}
