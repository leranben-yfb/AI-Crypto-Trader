# CI regression: Windows PowerShell 5.1 report file writing must not fail
# during large unittest captures or repeated progress/status lines.
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "validation_logging.ps1")
$path = Join-Path ([System.IO.Path]::GetTempPath()) ("elms_validation_" + [guid]::NewGuid().ToString("N") + ".txt")
try {
    $lines = 1000
    for ($i = 0; $i -lt $lines; $i++) {
        Write-ValidationLogText -Path $path -Text ("unit test " + $i + [Environment]::NewLine)
    }
    $summary = New-Object System.Text.StringBuilder
    [void]$summary.AppendLine("Ran 344 tests in 7.1s")
    [void]$summary.AppendLine("OK")
    Write-ValidationLogText -Path $path -Text $summary.ToString()
    $readback = [System.IO.File]::ReadAllLines($path, [System.Text.Encoding]::UTF8)
    if ($readback.Length -ne ($lines + 2)) {
        throw "Validation log lost some lines"
    }
    if ($readback[0] -ne "unit test 0" -or
        $readback[$lines] -ne "Ran 344 tests in 7.1s" -or
        $readback[$lines + 1] -ne "OK") {
        throw "Validation log content/order mismatch"
    }
    Write-Host "PASS: Windows PowerShell 5.1 validation logger writes and rereads $($readback.Length) lines."
}
finally {
    Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
}
