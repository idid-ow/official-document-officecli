param(
    [Parameter(Mandatory = $true)]
    [ValidateScript({ Test-Path -LiteralPath $_ -PathType Leaf })]
    [string]$File,

    [string]$Output,

    [ValidateRange(1, 10000)]
    [int]$Page = 0,

    [string]$OfficeCliBin
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonArgs = @('-m', 'src.officecli_export.visual', '--file', $File, '--page', "$Page")
if ($Output) {
    $pythonArgs += @('--output', $Output)
}
if ($OfficeCliBin) {
    $pythonArgs += @('--officecli-bin', $OfficeCliBin)
}

Push-Location $repoRoot
try {
    & python @pythonArgs
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $exitCode
