# ELMS validation report logging. PowerShell 5.1-compatible, UTF-8 text.
# Avoid Add-Content/Get-Content writer state and file-stream sharing errors.
function Write-ValidationLogText {
    param(
        [Parameter(Mandatory=$true)][string]$Path,
        [Parameter(Mandatory=$true)][AllowEmptyString()][string]$Text
    )
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::AppendAllText($Path, $Text, $utf8)
}
