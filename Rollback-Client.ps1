[CmdletBinding()]
param(
    [ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+$')][string]$Version,
    [switch]$Restore
)
$ErrorActionPreference = 'Stop'
$cache = Join-Path $PSScriptRoot '.client-releases'
if (!(Test-Path -LiteralPath $cache -PathType Container)) { throw 'There are no installed updates.' }
if ((Get-Item -LiteralPath $cache -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked cache rejected.' }
if (!$Version) {
    $Version = Get-ChildItem -LiteralPath $cache -Directory | Where-Object {
        $_.Name -match '^[0-9]+\.[0-9]+\.[0-9]+$' -and
        (Test-Path -LiteralPath ($_.FullName + '.hold')) -eq [bool]$Restore
    } | Sort-Object { [Version]$_.Name } -Descending | Select-Object -ExpandProperty Name -First 1
}
if (!$Version -or !(Test-Path -LiteralPath (Join-Path $cache $Version) -PathType Container)) {
    throw 'No matching client release.'
}
$marker = Join-Path $cache ($Version + '.hold')
if ($Restore) {
    if (Test-Path -LiteralPath $marker -PathType Leaf) { Remove-Item -LiteralPath $marker }
    "Version $Version will be considered on the next launch."
} else {
    if (!(Test-Path -LiteralPath $marker)) { [IO.File]::Create($marker).Dispose() }
    "Version $Version will be skipped on the next launch."
}
