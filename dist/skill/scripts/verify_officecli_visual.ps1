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

if (-not $OfficeCliBin) {
    $command = Get-Command officecli -ErrorAction SilentlyContinue
    if ($command) {
        $OfficeCliBin = $command.Source
    } elseif ($env:LOCALAPPDATA) {
        $candidate = Join-Path $env:LOCALAPPDATA 'OfficeCLI\officecli.exe'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            $OfficeCliBin = $candidate
        }
    }
}
if (-not $OfficeCliBin -or -not (Test-Path -LiteralPath $OfficeCliBin -PathType Leaf)) {
    throw 'OfficeCLI was not found. Specify it with -OfficeCliBin.'
}

if (-not $Output) {
    $stem = [IO.Path]::GetFileNameWithoutExtension($File)
    $Output = Join-Path ([IO.Path]::GetTempPath()) "$stem-contact-sheet.png"
}

$screenshotArgs = @('view', $File, 'screenshot', '--render', 'native', '-o', $Output)
if ($Page -gt 0) {
    $screenshotArgs += @('--page', $Page, '--screenshot-width', '2400', '--screenshot-height', '1800')
} else {
    $screenshotArgs += @('--grid', 'auto')
}

& $OfficeCliBin @screenshotArgs
if ($LASTEXITCODE -eq 0) {
    Write-Output "[OK] visual_backend=word output=$Output"
    exit 0
}

$html = [IO.Path]::ChangeExtension($Output, '.html')
& $OfficeCliBin view $File html -o $html
if ($LASTEXITCODE -eq 0) {
    Write-Error "visual_backend=html: generated $html, but native Word pagination was not verified."
} else {
    Write-Error 'visual_backend=not_visual_verified: native screenshot and HTML diagnostics both failed.'
}
exit 3
