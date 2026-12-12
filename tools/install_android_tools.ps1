[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$StateRoot,
    [string]$SdkRoot,
    [switch]$PrivateOnly
)

$ErrorActionPreference = 'Stop'

function Test-AndroidSdk([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Container)) { return $false }
    return (Test-Path -LiteralPath (Join-Path $Path 'emulator\emulator.exe') -PathType Leaf) -and
        (Test-Path -LiteralPath (Join-Path $Path 'platform-tools\adb.exe') -PathType Leaf)
}

if ($SdkRoot) {
    if (-not (Test-AndroidSdk $SdkRoot)) {
        throw "Android Emulator and Platform Tools are required in the requested SDK directory: $SdkRoot"
    }
    return (Resolve-Path -LiteralPath $SdkRoot).ProviderPath
}

$state = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($StateRoot)
$privateSdk = Join-Path $state 'sdk'
$defaultSdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
$installation = Split-Path -Parent $PSScriptRoot
if ((Split-Path (Split-Path $installation -Parent) -Leaf) -eq '.client-releases' -and
    (Split-Path $installation -Leaf) -match '^[0-9]+\.[0-9]+\.[0-9]+$') {
    $installation = Split-Path (Split-Path $installation -Parent) -Parent
}
$siblingSdk = Join-Path (Split-Path $installation -Parent) 'fitness-challenge\.tools\android-build\sdk'
$candidates = if ($PrivateOnly) { @($privateSdk) } else { @($privateSdk, $env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, $defaultSdk, $siblingSdk) }
foreach ($candidate in $candidates) {
    if (Test-AndroidSdk $candidate) { return (Resolve-Path -LiteralPath $candidate).ProviderPath }
}

# Windows x64 stable archives pinned from Google's SDK repository metadata.
# https://dl.google.com/android/repository/repository2-3.xml
$packages = @(
    @{
        Directory = 'emulator'
        Executable = 'emulator.exe'
        Archive = 'emulator-windows_x64-16970787.zip'
        Size = 456613348
        Sha1 = '7599293267e61ce67423f87848ff8219da09258b'
    },
    @{
        Directory = 'platform-tools'
        Executable = 'adb.exe'
        Archive = 'platform-tools_r37.0.3-win.zip'
        Size = 8188601
        Sha1 = '7fea85bc18d0480bc81d3603952d666f49496e5a'
    }
)

$curl = (Get-Command curl.exe -CommandType Application).Source
$tar = (Get-Command tar.exe -CommandType Application).Source
New-Item -ItemType Directory -Path $privateSdk -Force | Out-Null
$privateSdk = (Resolve-Path -LiteralPath $privateSdk).ProviderPath
$sdkPrefix = $privateSdk.TrimEnd('\') + '\'

foreach ($package in $packages) {
    $destination = Join-Path $privateSdk $package.Directory
    $executable = Join-Path $destination $package.Executable
    if (Test-Path -LiteralPath $executable -PathType Leaf) { continue }
    if (Test-Path -LiteralPath $destination) {
        throw "The private Android SDK contains an incomplete package: $destination"
    }

    $stage = Join-Path $privateSdk ('.install-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    $stage = (Resolve-Path -LiteralPath $stage).ProviderPath
    if (-not $stage.StartsWith($sdkPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Unexpected Android tools staging directory: $stage"
    }

    try {
        $archive = Join-Path $stage $package.Archive
        Write-Host "Downloading official Android $($package.Directory) tools..."
        & $curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' `
            --retry 2 --retry-delay 1 --connect-timeout 15 --max-time 600 --output $archive `
            "https://dl.google.com/android/repository/$($package.Archive)"
        if ($LASTEXITCODE -ne 0 -or (Get-Item -LiteralPath $archive).Length -ne $package.Size -or
            (Get-FileHash -LiteralPath $archive -Algorithm SHA1).Hash -ne $package.Sha1) {
            throw "Official Android package failed verification: $($package.Archive)"
        }

        & $tar -xf $archive -C $stage
        $source = Join-Path $stage $package.Directory
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $source $package.Executable) -PathType Leaf)) {
            throw "Could not extract the official Android package: $($package.Archive)"
        }

        $source = (Resolve-Path -LiteralPath $source).ProviderPath
        $destination = [IO.Path]::GetFullPath($destination)
        if (-not $source.StartsWith($stage.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -or
            -not $destination.StartsWith($sdkPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Android tool package paths were outside the private SDK.'
        }
        try {
            [IO.Directory]::Move($source, $destination)
        } catch [IO.IOException] {
            if (-not (Test-Path -LiteralPath $executable -PathType Leaf)) { throw }
        }
    } finally {
        $resolvedStage = (Resolve-Path -LiteralPath $stage).ProviderPath
        if ($resolvedStage -eq $stage -and $resolvedStage.StartsWith($sdkPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $resolvedStage -Recurse -Force
        }
    }
}

if (-not (Test-AndroidSdk $privateSdk)) { throw "Android tools are incomplete: $privateSdk" }
return $privateSdk
