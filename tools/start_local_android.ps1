param(
    [string]$ApkPath,
    [string]$SdkRoot,
    [string]$StateRoot = (Join-Path $env:LOCALAPPDATA 'TolograLocal\device'),
    [string]$SharedStateRoot,
    [ValidatePattern('\A[0-9a-fA-F]{32}\z')][string]$GuestSlot,
    [ValidatePattern('\A[0-9a-fA-F]{32}\z')][string]$RemoteDeviceId,
    [switch]$LocalPlayerTwo,
    [string]$CaPath,
    [string]$TitleAssetsRoot,
    [string]$GameAssetsRoot,
    [string]$RecoveredAssetsRoot,
    [ValidateRange(1, 65535)][int]$HostPort = 18443,
    [ValidateRange(5554, 5682)][int]$EmulatorPort = 5562,
    [switch]$Headless,
    [ValidateSet('Auto','Hardware','Software','FullHD')][string]$GraphicsMode = 'Auto',
    [ValidateRange(1024, 65535)][int]$BrowserControlPort,
    [switch]$HideAndroidKeyboard,
    [switch]$NoLaunch,
    [switch]$Offline,
    [string]$ProgressPython,
    [switch]$SkipTutorial,
    [switch]$SkipGameplay,
    [switch]$UnlockQuests,
    [switch]$FixOfflineTutorial,
    [switch]$ReuseOfflineCatalog,
    [switch]$FixConnectedResults,
    [switch]$DesktopShop,
    [switch]$BaseSuit,
    [switch]$AnimateHomeCharacter,
    [switch]$OfflineFreeShotCamera,
    [switch]$OfflinePanShotCamera,
    [switch]$IncludeTrainingEvents,
    [switch]$FixConnectedRegistrationDate,
    [switch]$English,
    [switch]$Stop,
    [ValidateRange(1, 2147483647)][int]$ExpectedEmulatorPid
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local_menu_assets.ps1')
if ($ExpectedEmulatorPid -and -not $Stop) { throw 'ExpectedEmulatorPid requires Stop.' }
if ($BrowserControlPort -and (-not $Headless -or $Stop -or $NoLaunch -or
    $BrowserControlPort -in @($HostPort, $EmulatorPort, ($EmulatorPort + 1)))) {
    throw 'Window control requires a separate port and a headless client.'
}
if ($FixOfflineTutorial -and -not $Offline) { throw 'The tutorial start fix targets the verified Offline client.' }
if (($SkipTutorial -or $SkipGameplay -or $UnlockQuests) -and
    (-not $FixOfflineTutorial -or $Stop -or $NoLaunch -or -not $ProgressPython)) {
    throw 'Progress shortcuts require the managed Offline launcher.'
}
if ($ReuseOfflineCatalog -and (-not $Offline -or $Stop)) { throw 'The catalog cache requires a managed Offline launch.' }
if (($FixConnectedResults -or $FixConnectedRegistrationDate) -and $Offline) { throw 'The connected fixes target the verified original client.' }
if ($AnimateHomeCharacter -and ($Stop -or -not ($FixConnectedResults -or $FixOfflineTutorial))) {
    throw 'AnimateHomeCharacter requires the managed gameplay library.'
}
if ($IncludeTrainingEvents -and ($Stop -or -not $FixOfflineTutorial)) {
    throw 'IncludeTrainingEvents requires the managed Offline gameplay library.'
}
if ($OfflineFreeShotCamera -and ($Stop -or $NoLaunch -or -not $Offline -or -not $FixOfflineTutorial)) {
    throw 'OfflineFreeShotCamera requires a managed Offline launch.'
}
if ($OfflinePanShotCamera -and ($Stop -or $NoLaunch -or -not $Offline -or -not $FixOfflineTutorial)) {
    throw 'OfflinePanShotCamera requires a managed Offline launch.'
}
if ($Offline) {
    if (-not $PSBoundParameters.ContainsKey('StateRoot') -or -not $StateRoot -or
        -not $PSBoundParameters.ContainsKey('EmulatorPort')) {
        throw 'Offline mode requires an explicit private StateRoot and EmulatorPort.'
    }
    if ($CaPath -or $TitleAssetsRoot -or $GameAssetsRoot -or $RecoveredAssetsRoot) {
        throw 'Offline mode reads its verified resources from the shared game data.'
    }
}
$state = [IO.Path]::GetFullPath($StateRoot)
$localState = Split-Path -Parent $state
$offlineLanguageMarker = Join-Path $state 'english-assets.flag'
$nativeLanguageMarker = Join-Path $state 'native-english.flag'
$offlineCatalogMarker = Join-Path $state 'offline-catalog-english.flag'
$imageCache = Join-Path $state 'images'
if (($GuestSlot -or $RemoteDeviceId -or $LocalPlayerTwo) -ne [bool]$SharedStateRoot -or ($Offline -and $SharedStateRoot) -or
    ($GuestSlot -and ($RemoteDeviceId -or $LocalPlayerTwo))) {
    throw 'Choose one isolated connected device and supply its shared state root.'
}
if ($SharedStateRoot) {
    $localState = Resolve-MenuImportDirectory $SharedStateRoot -AllowMissing
    $deviceFolder = if ($LocalPlayerTwo) { 'player-two-device' } else { 'device' }
    if ($RemoteDeviceId) {
        $RemoteDeviceId = $RemoteDeviceId.ToLowerInvariant()
        $expectedDevice = Join-Path $localState "remote\$RemoteDeviceId\$deviceFolder"
    } elseif ($GuestSlot) {
        $GuestSlot = $GuestSlot.ToLowerInvariant()
        $expectedDevice = Join-Path $localState "guests\$GuestSlot\device"
    } else {
        $expectedDevice = Join-Path $localState $deviceFolder
    }
    if ((Resolve-MenuImportDirectory $state -AllowMissing) -ne $expectedDevice) {
        throw 'The state directory does not belong to the selected device.'
    }
    $imageCache = Resolve-MenuImportDirectory (Join-Path $localState 'device\images') -AllowMissing
}
$avdName = if ($Offline) {
    'GravureRevivalOffline28'
} elseif ($RemoteDeviceId) {
    "GravureRemote-$RemoteDeviceId" + $(if ($LocalPlayerTwo) { '-PlayerTwo' } else { '' })
} elseif ($GuestSlot) {
    "GravureLocal-$GuestSlot"
} elseif ($LocalPlayerTwo) {
    'GravureLocalPlayerTwo'
} else { 'GravureLocal' }
$avdHome = Join-Path $state 'avd'
$otherAvdNames = if ($Offline) { @('GravureLocal', 'GravureLocalPlayerTwo') } else { @('GravureRevivalOffline', 'GravureRevivalOffline28') }
if ($LocalPlayerTwo) {
    $otherAvdNames += if ($RemoteDeviceId) { "GravureRemote-$RemoteDeviceId" } else { 'GravureLocal' }
}
foreach ($otherAvdName in $otherAvdNames) {
    if ((Test-Path -LiteralPath (Join-Path $avdHome "$otherAvdName.ini")) -or
        (Test-Path -LiteralPath (Join-Path $avdHome "$otherAvdName.avd"))) {
        throw "Choose a separate state directory for $avdName. The existing state belongs to $otherAvdName."
    }
}
$serial = "emulator-$EmulatorPort"
$package = 'jp.furyu.tologra'
$menuPaths = @('menu/cycmn_data.lzs', 'menu/cyhome_data.lzs')
$titlePaths = @('co/co01.lzs', 'co/co_motion.lzs', 'ch/ch02.lzs', 'bg/bg02.lzs')
$loginAsset = 'login/login.lzs'
$optionalTitlePaths = @($loginAsset)
$stockLoginHash = 'a12ca4e2cc7d7be01fafa69c9dbea626930e3818e99f31ab9b8ae0ce66a4e316'
# These are the exact bytes produced by prepare_local_data.py from its pinned inputs.
$generatedFallbackHashes = @{
    'bg/bg02.lzs'       = 'dca9b54c0730d375a865db4ffb6788a9644b13885fad860691ddb714d5ff2f0e'
    'ch/ch02.lzs'       = '7c2c5500763bbd4f83efe697433ea5d9ddefcc4f169b88b39fdcd170211da545'
    'co/co01.lzs'       = 'a6f0ddd3326a669fd2a894f1be598dc80f6618b64b4e814651eae9b74a49da2f'
    'co/co_motion.lzs'  = '6e1c697647c21ad276751894f69a9830005ec384d3d4f8aa9c6e02e4141e8e92'
    'login/login.lzs'   = '7a3239a39de3433dfced771a5778ab30f94323ca6fb003d3c1b7b730a38133b9'
}
# Revival's embedded Java service uses java.util.Base64, which Android 6 lacks.
$apiLevel = if ($Offline) { 28 } else { 23 }
$imageRevision = if ($Offline) { '04' } else { '10' }
$imageDirectory = Join-Path $imageCache "android-$apiLevel-r$imageRevision\x86"
$installation = Split-Path -Parent $PSScriptRoot
if ((Split-Path (Split-Path $installation -Parent) -Leaf) -eq '.client-releases' -and
    (Split-Path $installation -Leaf) -match '^[0-9]+\.[0-9]+\.[0-9]+$') {
    $installation = Split-Path (Split-Path $installation -Parent) -Parent
}
$portableRuntime = Join-Path $installation 'runtime'
$portable = Test-Path -LiteralPath (Join-Path $portableRuntime 'portable.txt') -PathType Leaf
$utf8 = [Text.UTF8Encoding]::new($false)

if ($EmulatorPort % 2 -ne 0) { throw 'EmulatorPort must be even. The emulator also uses the next port.' }

$sdkCandidates = if ($SdkRoot) {
    $SdkRoot
} else {
    $env:ANDROID_HOME
    $env:ANDROID_SDK_ROOT
    Join-Path $env:LOCALAPPDATA 'Android\Sdk'
}
$sdk = $sdkCandidates | Where-Object {
    $_ -and (Test-Path -LiteralPath (Join-Path $_ 'emulator\emulator.exe') -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $_ 'platform-tools\adb.exe') -PathType Leaf)
} | Select-Object -First 1
if (-not $sdk) { throw 'Install Android Emulator and Platform Tools in an Android SDK, or pass its path with -SdkRoot.' }
$sdk = (Resolve-Path -LiteralPath $sdk).ProviderPath
$adb = Join-Path $sdk 'platform-tools\adb.exe'
$emulator = Join-Path $sdk 'emulator\emulator.exe'

function Invoke-DeviceAdb {
    param([switch]$RetryClosed)

    $ErrorActionPreference = 'Continue'
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $output = @(& $adb -s $serial @args 2>&1)
        $status = $LASTEXITCODE
        # A daemon handshake failure means no command was dispatched. A closed
        # device connection can also lose an acknowledgement after dispatch.
        $handshakeFailed = $output -match 'could not read ok from ADB Server|cannot connect to daemon|ADB server didn.t ACK'
        $closed = $RetryClosed -and ($output -match '^\s*error:\s+closed\s*$')
        if ($status -ne 0 -and $attempt -lt 3 -and ($handshakeFailed -or $closed)) {
            Write-Host "Retrying the ADB connection for $serial."
            Start-Sleep -Milliseconds (600 * $attempt)
            continue
        }
        foreach ($line in $output) {
            if ($line -is [Management.Automation.ErrorRecord]) { [Console]::Error.WriteLine($line.Exception.Message) }
            else { $line }
        }
        if ($status -ne 0) { throw "ADB command failed on $serial ($status): $($args[0])" }
        return
    }
}

function Invoke-TimedAdb([string]$Command, [int]$TimeoutMilliseconds) {
    $startInfo = [Diagnostics.ProcessStartInfo]::new($adb, "-s $serial $Command")
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $elapsed = [Diagnostics.Stopwatch]::StartNew()
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $output = $process.StandardOutput.ReadToEndAsync()
        $errorOutput = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutMilliseconds)) {
            if (-not $process.HasExited) { $process.Kill() }
            throw "ADB timed out on $serial ($Command)."
        }
        $remaining = [Math]::Max(0, $TimeoutMilliseconds - [int]$elapsed.ElapsedMilliseconds)
        if (-not [Threading.Tasks.Task]::WaitAll(@($output, $errorOutput), $remaining)) {
            throw "ADB did not finish returning output on $serial ($Command)."
        }
        if ($process.ExitCode -ne 0) {
            throw "ADB failed on $serial ($Command): $($errorOutput.Result.Trim())"
        }
        return $output.Result
    } finally {
        $process.Dispose()
    }
}

function Get-ManagedEmulator {
    # Verify the private image directory and isolation flags before changing the guest.
    $imageArg = [regex]::Escape($imageDirectory)
    Get-CimInstance Win32_Process -Filter "Name LIKE 'qemu-system-i386%' OR Name LIKE 'qemu-system-x86%'" | Where-Object {
        $_.CommandLine -match "(?:^|\s)-avd $avdName(?:\s|$)" -and
        $_.CommandLine -match "(?:^|\s)-port $EmulatorPort(?:\s|$)" -and
        $_.CommandLine -match "(?:^|\s)-sysdir `"?$imageArg`"?(?:\s|$)" -and
        $_.CommandLine -match '(?:^|\s)-network-user-mode-options restrict=on(?:\s|$)' -and
        ([bool]($_.CommandLine -match '(?:^|\s)-writable-system(?:\s|$)') -eq (-not $Offline))
    } | Select-Object -First 1
}

function Throw-EmulatorStartupExit {
    $diagnostic = foreach ($name in 'emulator.stderr.log', 'emulator.stdout.log') {
        $log = Join-Path $state $name
        if (Test-Path -LiteralPath $log -PathType Leaf) { Get-Content -LiteralPath $log -Tail 40 -ErrorAction SilentlyContinue }
    }
    if ($diagnostic -match 'requires (?:hardware|CPU) acceleration|CPU acceleration status:.*(?:not installed|not available|not enabled|not usable)') {
        [Console]::Error.WriteLine('GRAVURE_ANDROID_START=acceleration')
        throw 'Android requires hardware acceleration. Check virtualization and Windows Hypervisor Platform.'
    }
    [Console]::Error.WriteLine('GRAVURE_ANDROID_START=exited')
    throw "Android exited before booting. See the emulator logs in $state."
}

function Start-ManagedAdbRoot {
    # "adb root" restarts adbd. The client can time out even after Android
    # accepted the request, or the ADB server can lose this emulator's transport.
    $managed = Get-ManagedEmulator
    if (-not $managed) { throw 'The connected device is not the managed isolated AVD.' }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $requests = 0
    $lastError = ''
    do {
        if ((Get-ManagedEmulator).ProcessId -ne $managed.ProcessId) { Throw-EmulatorStartupExit }
        $name = (Invoke-TimedAdb 'emu avd name' 3000) -split '[\r\n]+'
        if ($name -cnotcontains $avdName) { throw 'The connected device is not the managed isolated AVD.' }
        try {
            $uid = (Invoke-TimedAdb 'shell id -u' 2500).Trim()
        } catch {
            $lastError = $_.Exception.Message
            # Register just this AVD, retaining emulator-N as the serial. Never
            # restart the shared ADB server or reconnect other attached devices.
            if (Get-NetTCPConnection -State Listen -LocalAddress '127.0.0.1' -LocalPort ($EmulatorPort + 1) `
                    -OwningProcess $managed.ProcessId -ErrorAction SilentlyContinue) {
                try { $null = Invoke-TimedAdb "connect emu:$EmulatorPort,$($EmulatorPort + 1)" 2500 }
                catch { $lastError = $_.Exception.Message }
            }
            Start-Sleep -Milliseconds 500
            continue
        }
        if ($uid -ceq '0') { return }
        if ($uid -cne '2000' -or $requests -ge 3) { break }
        $requests++
        try {
            $lastError = (Invoke-TimedAdb 'root' 8000).Trim()
            if ($lastError -match 'cannot run as root') { break }
        } catch {
            $lastError = $_.Exception.Message
            Write-Host "Waiting for Android to reconnect on $serial..."
        }
        Start-Sleep -Milliseconds 500
    } while ($timer.Elapsed.TotalSeconds -lt 45)
    throw "Android did not confirm root access on $serial. $lastError"
}

function Get-AppAssetSources([string]$Root, [string[]]$Required, [string[]]$Optional) {
    if ($Root -notmatch '^[A-Za-z]:[\\/]') { throw 'The asset root must be an absolute path on a local drive.' }
    $directory = Get-Item -LiteralPath $Root
    if (-not $directory.PSIsContainer) { throw 'The asset root must be a directory.' }
    for ($ancestor = $directory; $ancestor; $ancestor = $ancestor.Parent) {
        if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "App assets cannot be imported through a link: $($ancestor.FullName)"
        }
    }

    foreach ($relative in ($Required + $Optional)) {
        $path = Join-Path $directory.FullName $relative
        if ($relative -in $Optional -and -not (Test-Path -LiteralPath $path)) { continue }
        $asset = Get-Item -LiteralPath $path
        if ($asset.PSIsContainer -or $asset.Length -eq 0 -or
            (($asset.Attributes -bor $asset.Directory.Attributes) -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Expected a nonempty regular app asset: $relative"
        }
        if ($relative -in $menuPaths) { Assert-MenuArchive $asset }
        [PSCustomObject]@{
            RelativePath = $relative
            Path = $asset.FullName
            Hash = (Get-FileHash -LiteralPath $asset.FullName -Algorithm SHA256).Hash
            ReplaceHashes = @()
            VerifyExisting = $false
        }
    }
}

function Set-EnglishMenuAssets($Sources) {
    # Compose last, so the active shop, costume and banner variants survive.
    # The v80 cache (including first-run packs) and its fingerprint stay intact.
    $index = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'english-menu-patches.json') -Raw | ConvertFrom-Json
    $missing = @()
    foreach ($source in $Sources) {
        $relative = $source.RelativePath
        $entry = $index.PSObject.Properties[$relative]
        if (-not $entry -or -not $source.ReplaceHashes.Count) { continue }
        $variants = $entry.Value.PSObject.Properties
        # Also recognize these copies when switching back to Japanese, even
        # if the local menu cache is gone. Never whitelist an unknown archive.
        $source.ReplaceHashes += @($variants.Value)
        if (-not $English -or -not $source.Hash) { continue }
        $expected = $variants[$source.Hash].Value
        if (-not $expected) { continue }
        if ($expected -cnotmatch '^[0-9a-f]{64}$') { throw 'Invalid English menu digest.' }
        $root = Join-Path $localState "localization\english-menu\v1\$($expected.Substring(0, 16))"
        $source.ReplaceHashes = @($source.ReplaceHashes + $source.Hash | Where-Object { $_ -ne $expected })
        if ([IO.File]::Exists((Join-Path $root $relative))) {
            # A damaged derived file can be recreated from the pinned input.
            try { $cached = Get-AppAssetSources $root -Required @($relative) -Optional @() }
            catch { $cached = $null }
            if ($cached -and $cached.Hash -eq $expected) {
                $source.Path = $cached.Path
                $source.Hash = $cached.Hash
                continue
            }
        }
        $missing += [PSCustomObject]@{ Source = $source; Root = $root; Expected = $expected }
    }
    if (-not $missing.Count) { return }
    $python = if ($ProgressPython) { $ProgressPython } else { Join-Path $localState 'python\Scripts\python.exe' }
    $inputs = @($missing | ForEach-Object { $_.Source.Path })
    & $python -B (Join-Path $PSScriptRoot 'menu_locale_overlay.py') --state-root $localState @inputs
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the English menu.' }
    foreach ($item in $missing) {
        $source = $item.Source
        $cached = Get-AppAssetSources $item.Root -Required @($source.RelativePath) -Optional @()
        if ($cached.Hash -ne $item.Expected) { throw "Invalid English menu archive: $($source.RelativePath)" }
        $source.Path = $cached.Path
        $source.Hash = $cached.Hash
    }
}

function Get-RecoveredAssetSources([string]$Root) {
    $rootPath = Resolve-MenuImportDirectory $Root
    $rootDirectory = [IO.DirectoryInfo]::new($rootPath)
    if ([IO.DriveInfo]::new($rootDirectory.Root.Name).DriveType -eq [IO.DriveType]::Network) {
        throw 'The recovered assets directory must be on a local drive.'
    }

    $prefix = $rootDirectory.FullName.TrimEnd('\') + '\'
    $directories = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $names = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $directories.Push($rootDirectory)
    while ($directories.Count) {
        $directory = $directories.Pop()
        $null = Get-MenuImportAttributes $directory.FullName
        foreach ($item in $directory.EnumerateFileSystemInfos()) {
            $relative = $item.FullName.Substring($prefix.Length).Replace('\', '/')
            if ($item.Name -cnotmatch '\A[A-Za-z0-9._-]+\z' -or $item.Name.EndsWith('.') -or
                $item.Name -match '\A(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|\z)' -or -not $names.Add($relative)) {
                throw "Invalid or duplicate recovered asset path: $relative"
            }
            $attributes = Get-MenuImportAttributes $item.FullName
            if ($null -eq $attributes -or ($attributes -band [IO.FileAttributes]::Device)) {
                throw "Expected a regular recovered asset file or directory: $relative"
            }
            if ($attributes -band [IO.FileAttributes]::Directory) {
                $directories.Push($item)
                continue
            }
            if ($relative -cin $menuPaths) { Assert-MenuArchive $item }
            # Most recovered files are write-once. Compute their SHA-256 if
            # Android needs an upload, not for every untouched file on disk.
            $replaceable = $relative -cin ($titlePaths + $optionalTitlePaths)
            $hash = if ($replaceable -or $relative -cin @('menu/cygacha_data.lzs', 'menu/cycmn_data.lzs')) {
                (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
            }
            [PSCustomObject]@{
                RelativePath = $relative
                Path = $item.FullName
                Hash = $hash
                ReplaceHashes = @(if ($replaceable) { $generatedFallbackHashes[$relative] })
                VerifyExisting = $false
            }
        }
    }
}

function Invoke-AppAssetPathChecks([string[]]$Paths, [string]$Command, [string[]]$AllowedStates,
    [string]$ErrorPrefix, [switch]$RetryClosed, [switch]$AllowHashes, [switch]$AllowIdentities) {
    # Keep shell requests under the legacy ADB transport's 4 KiB payload limit.
    $pathBudget = 3500 - $Command.Length
    for ($first = 0; $first -lt $Paths.Count;) {
        $tokens = [Text.StringBuilder]::new()
        $count = 0
        while ($first + $count -lt $Paths.Count) {
            $path = $Paths[$first + $count]
            if ($path -cnotmatch '\A[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*\z' -or
                $path -match '(?:\A|/)\.{1,2}(?:/|\z)') {
                throw "Invalid Android asset path $path"
            }
            if ($tokens.Length + $path.Length + 1 -gt $pathBudget) { break }
            [void]$tokens.Append(' ').Append($path)
            $count++
        }
        if (-not $count) { throw "Android asset path is too long for a probe $($Paths[$first])" }

        # Legacy ADB shell output can include blank records around its CR/LF markers.
        $states = @(Invoke-DeviceAdb -RetryClosed:$RetryClosed shell ($Command.Replace('{paths}', $tokens.ToString())) |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
        for ($index = 0; $index -lt $count; $index++) {
            if ($index -ge $states.Count -or ($states[$index] -cnotin $AllowedStates -and
                    -not ($AllowHashes -and $states[$index] -cmatch '\A[0-9a-f]{64}\z') -and
                    -not ($AllowIdentities -and $states[$index] -cmatch '\A[0-9a-fA-F]+h?:\d+:\d+:[0-9 .:+-]+:[0-9 .:+-]+\z'))) {
                throw "$ErrorPrefix$($Paths[$first + $index])"
            }
            $states[$index]
        }
        if ($states.Count -ne $count) { throw 'Unexpected output from the Android asset path checks.' }
        $first += $count
    }
}

function Get-ArchiveIdentities([string]$Directory, [string[]]$Paths) {
    $result = @{}
    if ($Paths.Count) {
        # Android 6 has stat but no sha256sum. Batch the same identity fields
        # used for the APK receipt, including nanosecond modification/change times.
        $command = "cd $Directory && stat -c '%D:%i:%s:%y:%z' {paths}"
        $rows = @(Invoke-AppAssetPathChecks $Paths $command @() 'Unable to identify Android archive: ' -RetryClosed -AllowIdentities)
        for ($i = 0; $i -lt $Paths.Count; $i++) { $result[$Paths[$i]] = $rows[$i] }
    }
    return $result
}

function Save-ArchiveReceipts([string]$Receipt, [string[]]$Records) {
    $temporary = $Receipt + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::WriteAllLines($temporary, $Records, $utf8)
        if ([IO.File]::Exists($Receipt)) { [IO.File]::Replace($temporary, $Receipt, [NullString]::Value) }
        else { [IO.File]::Move($temporary, $Receipt) }
    } finally {
        [IO.File]::Delete($temporary)
    }
}

function New-DeviceReadbackPath {
    $deviceRoot = Resolve-MenuImportDirectory $state
    $temporary = Join-Path $deviceRoot ('.adb-readback-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    [IO.File]::Open($temporary, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None).Dispose()
    $temporary
}

function Get-InstalledGameApk {
    $paths = @(Invoke-DeviceAdb shell "pm path $package || true" |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if (-not $paths.Count) { return }
    $apkPathPattern = '^package:(/data/app/' + [regex]::Escape($package) + '-[A-Za-z0-9._+=-]+/base\.apk)$'
    if ($paths.Count -ne 1 -or -not ($paths[0] -cmatch $apkPathPattern)) {
        throw 'Android reported an unexpected path for the managed game APK.'
    }
    $path = $Matches[1]
    $directory = $path.Substring(0, $path.LastIndexOf('/'))
    $details = @(Invoke-DeviceAdb shell "if [ -f $path ] && [ ! -L $path ] && [ ! -L $directory ]; then stat -c '%D:%i:%s:%y:%z' $path; fi" |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($details.Count -ne 1 -or $details[0] -cnotmatch '^[0-9A-Fa-f]+h?:\d+:\d+:.+:.+$') {
        throw 'Could not identify the installed game APK.'
    }
    [PSCustomObject]@{ Path = $path; Identity = $details[0] }
}

function Confirm-InstalledGameApk($Installed) {
    $readback = New-DeviceReadbackPath
    try {
        Invoke-DeviceAdb pull $Installed.Path $readback | Out-Null
        $verified = (Get-FileHash -LiteralPath $readback).Hash -eq $apkHash
        $current = Get-InstalledGameApk
        $verified -and $current.Path -ceq $Installed.Path -and $current.Identity -ceq $Installed.Identity
    } finally {
        [IO.File]::Delete($readback)
    }
}

function Install-ManagedGameApk([string]$StagedApk) {
    $receipt = Join-Path $state '.verified-apk.txt'
    $installed = Get-InstalledGameApk
    if ($installed -and [IO.File]::Exists($receipt)) {
        $saved = [IO.File]::ReadAllLines($receipt)
        if ($saved.Length -eq 3 -and $saved[0] -ceq $apkHash -and
            $saved[1] -ceq $installed.Path -and $saved[2] -ceq $installed.Identity) {
            Write-Host 'Reused the verified game APK.'
            return
        }
    }

    if (-not $installed -or -not (Confirm-InstalledGameApk $installed)) {
        if (-not (Test-Path -LiteralPath $StagedApk -PathType Leaf) -or (Get-FileHash -LiteralPath $StagedApk).Hash -ne $apkHash) {
            Copy-Item -LiteralPath $ApkPath -Destination $StagedApk
        }
        $result = @(Invoke-DeviceAdb install -r $StagedApk)
        $result | Write-Host
        if ($result -notcontains 'Success') { throw 'Android did not install the verified game APK.' }
        $installed = Get-InstalledGameApk
        if (-not $installed -or -not (Confirm-InstalledGameApk $installed)) {
            throw 'The installed game APK failed verification.'
        }
    } else {
        Write-Host 'Reused the verified game APK.'
    }

    # Android 6 lacks SHA-256. Only reuse the receipt while the guest file identity is unchanged.
    $temporary = $receipt + '.' + [Guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [IO.File]::WriteAllLines($temporary, @($apkHash, $installed.Path, $installed.Identity), $utf8)
        if ([IO.File]::Exists($receipt)) { [IO.File]::Replace($temporary, $receipt, [NullString]::Value) }
        else { [IO.File]::Move($temporary, $receipt) }
    } finally {
        [IO.File]::Delete($temporary)
    }
}

function Send-MissingAssetBatch($Sources, [string]$Assets, [string]$Owner) {
    # A single directory transfer works even on Android 6 (no sha256sum).
    # Use short numeric staging names so no local path becomes a shell command.
    $deviceRoot = Resolve-MenuImportDirectory $state
    $name = '.app-batch-' + [Guid]::NewGuid().ToString('N')
    $local = Join-Path $deviceRoot $name
    $send = Join-Path $local 'send'
    $readback = Join-Path $local 'readback'
    $guest = "$Assets/$name"
    $created = $false
    try {
        try {
            [void][IO.Directory]::CreateDirectory($send)
            $paths = for ($i = 0; $i -lt $Sources.Count; $i++) {
                $source = $Sources[$i]
                if (-not $source.Hash) {
                    $source.Hash = (Get-FileHash -LiteralPath $source.Path -Algorithm SHA256).Hash
                }
                $copy = Join-Path $send $i
                [IO.File]::Copy($source.Path, $copy)
                [IO.File]::SetAttributes($copy, [IO.FileAttributes]::Normal)
                "$i/$($source.RelativePath)"
            }
            # Keep the stage on the destination filesystem for no-clobber hard
            # links, with root-only access until every readback has passed.
            $created = (Invoke-DeviceAdb shell "umask 077; mkdir $guest && echo staged") -contains 'staged'
            if (-not $created) { throw 'Could not reserve a private Android staging directory.' }
            Invoke-DeviceAdb push $send "$guest/files" | Out-Null
            Invoke-DeviceAdb pull "$guest/files" $readback | Out-Null
            $null = Resolve-MenuImportDirectory $readback
            for ($i = 0; $i -lt $Sources.Count; $i++) {
                $file = Join-Path $readback $i
                $null = Get-MenuImportAttributes $file
                if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Sources[$i].Hash) {
                    throw "Android batch hash mismatch: $($Sources[$i].RelativePath)"
                }
            }
            $permissions = "chown $Owner $guest/files/* && chmod 0640 $guest/files/* && echo ready"
            if ((Invoke-DeviceAdb shell $permissions) -notcontains 'ready') {
                throw 'Could not set Android asset permissions in bulk.'
            }
        } catch {
            # Nothing has been published yet. Older ADB builds, short reads or
            # limited host space can still use the verified one-file transfer.
            Write-Warning "Retrying game files individually. $($_.Exception.Message)"
            return $false
        }

        # A conflicting destination or a lost publication acknowledgement must
        # stop this run. A subsequent launch probes the final paths afresh.
        $publish = 'for p in {paths}; do s={guest}/files/${p%%/*}; d={assets}/${p#*/}; if [ -f $s ] && [ ! -L $s ] && [ ! -L $d ] && [ ! -e $d ] && ln $s $d; then echo imported; else echo invalid; break; fi; done'
        $publish = $publish.Replace('{guest}', $guest).Replace('{assets}', $Assets)
        Invoke-AppAssetPathChecks $paths $publish @('imported') 'Could not install Android asset: ' | Out-Null
        Write-Host "Imported app asset batch ($($Sources.Count) files)."
        return $true
    } finally {
        try {
            if ($created) {
                Invoke-DeviceAdb -RetryClosed shell "rm -f $guest/files/*; rmdir $guest/files $guest" | Out-Null
            }
        } finally {
            if ([IO.Directory]::Exists($local) -and (Resolve-MenuImportDirectory $local) -ceq (Join-Path $deviceRoot $name)) {
                [IO.Directory]::Delete($local, $true)
            }
        }
    }
}

function Copy-AppAssets($Sources) {
    $uidLines = @(Invoke-DeviceAdb -RetryClosed shell dumpsys package $package | Select-String '^\s+userId=(\d+)(?:\s|$)')
    if ($uidLines.Count -ne 1) { throw 'Could not resolve the installed app UID.' }
    $uid = $uidLines[0].Matches[0].Groups[1].Value
    $owner = "${uid}:$uid"
    $appData = "/data/data/$package"
    $assetDirectory = 'dl/res/assets'
    $assets = "$appData/$assetDirectory"
    $status = Invoke-DeviceAdb -RetryClosed shell "if [ -d $appData ] && [ ! -L $appData ]; then echo ready; fi"
    if ($status -notcontains 'ready') { throw 'The installed app data directory is unavailable.' }

    $directories = [Collections.Generic.List[string]]::new()
    $directories.AddRange([string[]]@('dl', 'dl/res', $assetDirectory))
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($source in $Sources) {
        $segments = $source.RelativePath.Split('/')
        $directory = $assetDirectory
        for ($index = 0; $index -lt $segments.Length - 1; $index++) {
            $directory += '/' + $segments[$index]
            if ($seen.Add($directory)) { $directories.Add($directory) }
        }
    }
    # Check parents before their children and stop the guest loop on a bad directory.
    $prepareDirectories = 'for p in {paths}; do d={appData}/$p; if [ -L $d ]; then echo invalid; break; elif [ -d $d ]; then echo ready; elif mkdir $d && chown {owner} $d && chmod 0750 $d; then echo ready; else echo invalid; break; fi; done'
    $prepareDirectories = $prepareDirectories.Replace('{appData}', $appData).Replace('{owner}', $owner)
    Invoke-AppAssetPathChecks $directories.ToArray() $prepareDirectories @('ready') "Could not prepare a regular Android asset directory: $appData/" | Out-Null

    $relativePaths = @($Sources | Select-Object -ExpandProperty RelativePath)
    $checkFiles = 'for p in {paths}; do f={assets}/$p; if [ -L $f ]; then echo unexpected; break; elif [ -f $f ]; then echo exists; elif [ -e $f ]; then echo unexpected; break; else echo missing; fi; done'
    $checkFiles = $checkFiles.Replace('{assets}', $assets)
    if ($Offline) {
        # API 28 can verify all unchanged archives and previews in one shell
        # request. Android 6 still needs the pull-and-hash path below.
        $checkFiles = $checkFiles.Replace('echo exists', 's=$(sha256sum $f) || break; echo ${s%% *}')
    }
    $fileStates = @(Invoke-AppAssetPathChecks $relativePaths $checkFiles @('exists', 'missing') "Unexpected Android app asset type: $assets/" -RetryClosed -AllowHashes:$Offline)

    $identities = @{}
    $reusable = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $verified = [Collections.Generic.List[string]]::new()
    $checked = [Collections.Generic.List[string]]::new()
    if (-not $Offline) {
        $receipt = Join-Path $state '.verified-archives.txt'
        $attrs = Get-MenuImportAttributes $receipt
        if ($null -ne $attrs -and [IO.FileInfo]::new($receipt).Length -lt 1048576) {
            foreach ($record in [IO.File]::ReadAllLines($receipt)) { [void]$reusable.Add($record) }
        }
        $existing = @(for ($i = 0; $i -lt $Sources.Count; $i++) {
            if ($fileStates[$i] -ceq 'exists' -and $Sources[$i].ReplaceHashes.Count) { $relativePaths[$i] }
        })
        $identities = Get-ArchiveIdentities $assets $existing
    }
    # Only new files can share a transfer. Existing archives still require
    # individual migration and fallback comparisons. Bound temporary storage.
    $missing = @(for ($i = 0; $i -lt $Sources.Count; $i++) {
        if ($fileStates[$i] -ceq 'missing') { $i }
    })
    for ($first = 0; $first + 8 -le $missing.Count; $first += 128) {
        $last = [Math]::Min($first + 127, $missing.Count - 1)
        $indices = $missing[$first..$last]
        if (-not (Send-MissingAssetBatch $Sources[$indices] $assets $owner)) { break }
        foreach ($i in $indices) { $fileStates[$i] = $Sources[$i].Hash }
    }
    $readback = (New-DeviceReadbackPath)
    try {
        for ($index = 0; $index -lt $relativePaths.Count; $index++) {
            $source = $Sources[$index]
            $destination = "$assets/$($source.RelativePath)"
            $canReplace = $false
            if ($source.Hash -and $fileStates[$index] -eq $source.Hash) { continue }
            if ($fileStates[$index] -cne 'missing') {
                if ($source.ReplaceHashes.Count) {
                    $relative = $source.RelativePath
                    $record = "$relative|$($source.Hash)|$($identities[$relative])"
                    if (-not $Offline -and $reusable.Contains($record)) {
                        $verified.Add($record)
                        continue
                    }
                    Invoke-DeviceAdb -RetryClosed pull $destination $readback
                    $currentHash = (Get-FileHash -LiteralPath $readback -Algorithm SHA256).Hash
                    if (-not $Offline -and $currentHash -eq $source.Hash) {
                        $verified.Add($record)
                        $checked.Add($relative)
                        continue
                    }
                    $canReplace = $currentHash -ne $source.Hash -and $currentHash -in $source.ReplaceHashes
                    if (-not $canReplace -and $currentHash -ne $source.Hash) {
                        # Only migrations need to read prior translations. On a
                        # normal launch these releases can span several GiB.
                        foreach ($priorRoot in $previousTranslationRoots[$source.RelativePath]) {
                            if (-not [IO.File]::Exists((Join-Path $priorRoot $source.RelativePath))) { continue }
                            $prior = Get-AppAssetSources $priorRoot -Required @($source.RelativePath) -Optional @()
                            if ($prior.Hash -eq $currentHash) {
                                $canReplace = $true
                                break
                            }
                        }
                    }
                    if ($source.VerifyExisting -and -not $canReplace -and $currentHash -ne $source.Hash) {
                        throw "Unexpected existing language archive: $($source.RelativePath)."
                    }
                }
                if (-not $canReplace) {
                    continue
                }
            }
            # Verify a staged upload before creating or replacing the destination.
            $stagedAsset = "$assets/.app-asset-$([Guid]::NewGuid().ToString('N'))"
            $stagedFallback = $null
            try {
                if ($canReplace) {
                    # Android 6 has cmp but no SHA-256 utility. Compare against verified fallback bytes in the guest.
                    $stagedFallback = "$assets/.app-asset-$([Guid]::NewGuid().ToString('N'))"
                    Invoke-DeviceAdb -RetryClosed push $readback $stagedFallback
                    Invoke-DeviceAdb -RetryClosed pull $stagedFallback $readback
                    if ((Get-FileHash -LiteralPath $readback -Algorithm SHA256).Hash -ne $currentHash) {
                        throw "Android fallback asset hash mismatch: $($source.RelativePath)"
                    }
                }
                if (-not $source.Hash) {
                    $source.Hash = (Get-FileHash -LiteralPath $source.Path -Algorithm SHA256).Hash
                }
                Invoke-DeviceAdb -RetryClosed push $source.Path $stagedAsset
                Invoke-DeviceAdb -RetryClosed pull $stagedAsset $readback
                if ((Get-FileHash -LiteralPath $readback -Algorithm SHA256).Hash -ne $source.Hash) {
                    throw "Android app asset hash mismatch: $($source.RelativePath)"
                }
                $status = Invoke-DeviceAdb -RetryClosed shell "chown $owner $stagedAsset && chmod 0640 $stagedAsset && echo ready"
                if ($status -notcontains 'ready') { throw "Could not prepare app asset $($source.RelativePath)." }
                if ($canReplace) {
                    $replaceCommand = "if [ ! -L $destination ] && [ -f $destination ] && cmp $stagedFallback $destination >/dev/null 2>&1; then mv -f $stagedAsset $destination && echo replaced; fi"
                    if ((Invoke-DeviceAdb shell $replaceCommand) -contains 'replaced') {
                        Write-Host "Updated app asset $($source.RelativePath)."
                    } else {
                        Write-Host "Preserved existing app asset $($source.RelativePath)."
                    }
                    continue
                }
                # A hard link publishes the complete file without overwriting an existing asset.
                $publishCommand = "if [ ! -L $destination ] && [ ! -e $destination ]; then ln $stagedAsset $destination && echo imported; fi"
                $status = Invoke-DeviceAdb shell $publishCommand
                if ($status -notcontains 'imported') { throw "Could not install app asset $($source.RelativePath)." }
                Write-Host "Imported app asset $($source.RelativePath)."
            } finally {
                Invoke-DeviceAdb -RetryClosed shell "rm -f $stagedAsset $stagedFallback" | Out-Null
            }
        }
    } finally {
        [IO.File]::Delete($readback)
    }

    # Never publish a receipt for a stale readback, preserved custom data,
    # or an upload until it has been checked at its final destination.
    if (-not $Offline -and ($checked.Count -or $verified.Count -ne $reusable.Count)) {
        $after = Get-ArchiveIdentities $assets $checked.ToArray()
        foreach ($path in $checked) {
            if ($after[$path] -cne $identities[$path]) { throw "Android archive changed during verification: $path" }
        }
        Save-ArchiveReceipts $receipt $verified.ToArray()
    }
    # The app must be able to traverse the download directory created by root ADB.
    if ((Invoke-DeviceAdb -RetryClosed shell "restorecon -R $appData/dl && echo restored") -notcontains 'restored') {
        throw 'Could not restore Android labels for the app assets.'
    }
}

function Get-ExtractedLibrary([string]$Path) {
    $details = @(Invoke-DeviceAdb shell "stat -c %u:%g:%a $Path && ls -Z $Path" |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($details.Count -ne 2 -or $details[0] -cnotmatch '^([0-9]+):([0-9]+):([0-7]{3,4})$') {
        throw 'Could not read permissions on the extracted pause library.'
    }
    $owner = "$($Matches[1]):$($Matches[2])"
    $mode = $Matches[3]
    if ($details[1] -cnotmatch '\bu:object_r:[a-z_]+:s0\b') {
        throw 'Could not read the Android label on the extracted pause library.'
    }
    [PSCustomObject]@{ Owner = $owner; Mode = $mode; Label = $Matches[0] }
}

function Set-PauseTextLanguage {
    $library = if ($Offline) {
        @{
            Variant = 'offline'
            Stock = '05857521b341b02ed97eda74a602bfb967eb7611ae11ac343da211b18e2c4864'
            English = '96c5c3e8f144ad50c12c022ffda5812e0553795e0a85fc77fb04c7e13d488b24'
            Previous = @(
                'ee96839ca5567a8d9020bf7445177ef1e297a6d33df191e229b873685feac3bd'
                'be0a75ed62d5e85eab0c660092836ca381e2c6534afa3e4f3fe33b0d2896c3bc'
                '7f023a0b0fecf78550d80a701a6bea4aeca33ed4445732eee9ee0a92285c5270'
                'd1a2a1cdb0f75fee143bc6d4ccab35b761569f55b390a403a51981bf87058ed6'
                '6769055c9278b08fb61c4565d592c948ddf45b370bdee57c2741b651790336cf'
                'ee51def511a3872cdf5ea6d1228c2a39d8b9afafb45cbb42f195c2127ce56198'
                '127921680798815c6d9becfbe6a3482511676e43ea765299c0268ec40ae66436'
                '4a112e120ebcdf194eed8bdb04aca772817fbdbc3d7cf718b412071698edcaae'
                '5856859cec4180196200ecdf7ee5634c4a5311d783debd0c1542ba4ed81bf64e'
            )
        }
    } else {
        @{
            Variant = 'stock'
            Stock = '590b086cf0ce7345554026a22c219f577688034bc6a2090d62e13cf97d4d4f2e'
            English = 'c8d4f09142cb0ddff7e8a5e27d5732147cc2fff05a35be40333d75a2d77068b1'
            Previous = @(
                'f0234d0a0d304e9624867a8041a58003de2769556482d0483695a46731a7fc06'
                '97bec6fbea19d53b3aef6ce4853bf8a4fb95ec30e9a8515e1d0a1df1dbcddc18'
                '6e50250d48a20c89d22848817d9ebdafe194d7059ca7df25652dc279e508c77b'
                '69814901d0b75a9ac8293edc4690e0a2a71de52041302109261e1a2b3fb1ac5a'
                'bc895bc6978b9d76d789a22abdf8fba8e8c0c167105ca3373905ad1b6d5923b8'
                '635e7b904e103c434896be92378b8404c82186edb20a070f25034341f862062c'
                '63fda23a719c71271ac14c7d1da9aa4db2435a585b3bd71c71e7ae0f6a78fd8d'
                '1ddd7d9f95a0bf738742ed18550f2be948e5ab841cf168856746761823f82107'
                '80615b629ba1a0eed6cd34a1aba3324ee241afdb032c35ef8c9b3952689086a4'
            )
        }
    }
    $targetHash = if ($English) { $library.English } else { $library.Stock }
    $languageRoot = if ($English) { $englishRoot } else { Join-Path $localState 'localization\stock' }
    $libraryRoot = Join-Path $languageRoot "native\$($library.Variant)"
    $known = @($library.Stock, $library.English) + $library.Previous
    if ($Offline) {
        $stockFixedHash = 'a7c148bfdb10bd7fa9b0898fe7fbb77433c2213e8ea647897b52ce1134349c24'
        $englishFixedHash = '1c18a8cf3fa25198819e6b411c09fa15bee03ee93a34d63fb62274a1a2a8b5e2'
        $known += @(
            $stockFixedHash, $englishFixedHash,
            '026d3611c85e4e09f9972a6d4d4161f00718096029da2b8f68dc6967bdc734e0',
            '50c30d29148adcd54b217ed7e245e06351f87f02881e93a6f072ea87863c9fb6',
            'd51a3cc2d8773a2b0de6efcd504df6c2103e0e521a541c9b5166ba2bb8bb09a4',
            '3c8878e950e11cdb848ffb03cee90ed9a1902e94194ad7e56ccd3af4645169aa',
            'e69e292de555ff29aa9dcf58bc431424dbd7c1fd74d8afb6bbc70f80496a989f',
            'a6025fddd2ca09eebe432b77322ac54f37df5a5e7ac8acc67744c9bd4f4e106b',
            '2abd91b69b6031617a29384dc278fc345b3ae66ce8bbbfcc94de5a831edf7c74'
        )
        $englishPreviewHash = '816037a4ac89dd60c7fa0e169eefbbe3e6b6e8e3d429ed06161cd8c28f3045fa'
        $englishQuestMenuHash = '8554591d323732f62f7b933ec900d4141966a84dd1bb5ee19d08d563f481d210'
        $stockRewardDialogHash = '80624cfe392e4efcd66670cb4a48a3d8adb5e9c3645406c3eea46ac6f56ee851'
        $englishRewardDialogHash = '169554ffbb21189737d7cbbadd275ed1be24745c40ff47d17501bf26a158ae72'
        $stockHomeMotionHash = '27f8ac008f56da74b1b554392180bc8a7fc277005c8de518824bb6cbc56bccd4'
        $englishHomeMotionHash = '83183e0aaecd606b248dab42890b4eefd3d3ecfcd47b5dd481f3eee4baa919b2'
        $stockLiveHomeHash = '80b92bc772855eaa51435d41827f45ee837d1947965b465bebd5819ccb0cdbd2'
        $englishLiveHomeHash = 'd38cc5db4f9142cdf1509640b0cf43921745a471f22462d75b545845fa95e891'
        $stockSeasonalHash = '9c058423dc76de28ed48cf83285ed829d5cf2c551e90c6bfd9893fabe0236b0b'
        $englishSeasonalHash = '387520a8d1d19a3f094e2f6896170819c0786f0b6a44bc6bd77851a4c7616219'
        $stockSeasonalLiveHash = 'c0c5fe57ce90ef79306dfdcaee78c55b61f6c777b97c01b6910154355c98d8ce'
        $englishSeasonalLiveHash = '80dac2a071313e721630ce7f2288b2df4fba9ff51225894dce1b41a68f3f6548'
        $known += @($englishPreviewHash, $englishQuestMenuHash, $stockRewardDialogHash, $englishRewardDialogHash,
            $stockHomeMotionHash, $englishHomeMotionHash, $stockLiveHomeHash, $englishLiveHomeHash,
            $stockSeasonalHash, $englishSeasonalHash, $stockSeasonalLiveHash, $englishSeasonalLiveHash,
            'cd943b4fdec24720a379acbfbf5c6c103d9809bbce28d835fd8baa6f37d7b385', # Live Home v3 stock
            '6f428424dfd0f5c2b2215a68a3f28d1eea3a1c894dff904d5bcd242d207183a2', # Live Home v3 English
            '78b5e2c71d588a93b1908af9f7cefa9d00f81115e3230112ddc8392331d2db0b', # Animated Events v1 stock
            '501f07fb3553a69fd7a818cf4055a00c2a1820e72a7c36c0ef8ee5d20de7cfac', # Animated Events v1 English
            '2319b1f507477e34463fc872ab09c455027f0ab79b8c64b2c24b093bdfeeaeaf', # Live Home v2 stock
            '11db71b07b365d96fa0c1bcd33963e6f43bb79449b1d56c1f50badfc325e2938', # Live Home v2 English
            '956618762df44c88fbd3f2773686c6bee5f1c7283b8940f5a1ea64bafe67cf5c', # Live Home v1 stock
            '0b9855a0bae731e65f7c504f23da8e715cb6be6b2141cb2e4863044a1b9a9a18', # Live Home v1 English
            '4b38d4c306ea37aa6dfafb6bca84052b84818313000a4d5511abcb8d9c3ff89f',
            '9bafe2c23f4ff3b003832c13907d1a2930bfb5f8706542e28cd4a25a53fea424')
        if ($FixOfflineTutorial) {
            $targetHash = if ($English) { $englishHomeMotionHash } else { $stockHomeMotionHash }
            $edition = if ($English) { 'english' } else { 'stock' }
            $libraryRoot = Join-Path $localState "localization\offline-gameplay\v13\$edition"
        }
        if ($AnimateHomeCharacter) {
            $libraryRoot = Join-Path $localState "localization\offline-home-live\v9\$edition"
        }
        if ($FixOfflineTutorial -and -not $IncludeTrainingEvents) {
            $targetHash = if ($English) { $englishSeasonalHash } else { $stockSeasonalHash }
            if ($AnimateHomeCharacter) {
                $libraryRoot = Join-Path $localState "localization\offline-seasonal\v7\animated\$edition"
            } else {
                $libraryRoot = Join-Path $localState "localization\offline-seasonal\v1\normal\$edition"
            }
        }
    } else {
        $stockFixedHash = '704482054e60e726123af7828d9f0762281e97de4283667077412b6ef3fd553e'
        $englishFixedHash = 'd3b951183c0acd0f13d956fc584c86b0848a05c5ebce8f48eb8021a4b5870a40'
        $englishQuestMenuHash = '500d2516ed70f99f386a5fce7ab77a620128b4b7815c6ab7b5ca1c40d5e91f0f'
        $stockRewardDialogHash = '41827a44292c7298b751cf1770a7e5a30581a512310cd5e72d7fb7a879507d4d'
        $englishRewardDialogHash = 'be6e58b496c13420f4e6124c3b87298a1725590ce52e00aa92253d8612c15fb9'
        $stockQuestRewardDialogHash = '76062157847377c14feba63081f90101e0b99c8370768cd243586b935299956a'
        $englishQuestRewardDialogHash = '44ac6435b8168b9b76e9df5b661a5ac8ccca137c7247fce80bccb18d93f77c7f'
        $englishMissionClaimHash = '0b21dd571375915bf6a2cc73794197f223a66e7b1c771f7339872bc7a4bc86ff'
        $stockComboVoiceHash = '4bfdede5a905d41c0f69e7860f91cddf084dad8d68e012fb40b278e23e74e786'
        $englishComboVoiceHash = '28b207f37358f8cb195ea1049d5aeb546c62e4ef7b58f80ff5d95746dfe035d8'
        $stockHelperInviteHash = '4990475684844d0c1cb29ec85ff086a8e24b3839d6a5d096f8c125cbc4baf644'
        $englishHelperInviteHash = '3464e4e08b1dec4d5f1a573ce84cc1097076bfe9bdce38ff7718d62678c85c3f'
        $stockPlayerInviteHash = 'c4a85c58129b84d38704132cb60c7d288616cce394f32ceff2ab3e4a869dc367'
        $englishPlayerInviteHash = 'c44574b43a0edc4bdbb31747cbf3f8356611f0c26f0dda245abb33fc530f397e'
        $stockHomeMotionHash = 'd41518a8bcb0592b5011422ca65c4325a71c33e4044de4bbe5b04879d64eb74e'
        $englishHomeMotionHash = '9a25d3a189a64db801f293d2efa1d2fed2f633fa1b000e1de73f712412ee263e'
        $stockItemShopHash = 'a16b274f8bf2fa88e4b6dfbf605e8ba2ae8297fb32c5cc1a1e974ac9f4394087'
        $englishItemShopHash = '71f2e26c4246778357707ece89c8891d1624738fb8a499c6c5110609431d9ad4'
        $stockLiveHomeHash = '96cb723c3a02140446aa21be32f6a6b8446db968798d9359415dda43389529b0'
        $englishLiveHomeHash = '80cfe23834888157a58fab00d56c90be616e6f034035aeea9177a89c6f4609a2'
        $itemShopUiHashes = @{
            'abbff004eb3c3a75f75c030db9121074b362fd8b8fbec7759ce41091bec36e35' = '78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99'
            '529c40922946b299c0905d8c356e09c44713013967ff2913c5f147134b9a33d0' = 'f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981'
            '52bd59b3c62b1ddda9615a6bfa1c3b4abf941a09c2d4a4932752f5aa96790955' = '3e578aca5c945a68f0fd3a59e481f26257931e4cb46f1018ff70a198a173ac87'
            '4bd5ed1587c2b470b7f4b25a477b9fb228113e57e557cf56f661d09a1b803796' = '326e6bf7a3fab675622e1fa8a9d2a2fafcb3352d91994b72fb80857e10f14186'
        }
        $known += @($itemShopUiHashes.Values) + @(
            '32caab650f0db83dc2c76945d017d0d882c8150e732624d98a9c4b7043fb0cdd', # Item Shop UI v2 stock
            'a48708108558a495b98867bb822549284fd0431dca0074164ca299ff6daba424', # Item Shop UI v2 Live Home stock
            '210aa846b337da5f6151329d50270b6b4aa7846bc36044f4720de853546a39ac', # Item Shop titles v1 stock
            'eb2f8a432297b4494c22e9e70b5c95dc24772ab45d0d1f5a153feff0fca4069c', # Item Shop titles v1 English
            '9e26d9c483b6e3b1ff71016094dfb7cf833c7ec2fe0fd90b4a66377e5a9d7d00', # Item Shop titles v1 Live Home stock
            'eab99e0ac7c1d65f82869e4d772585e84b15f7e4727b6757004e601a96ae6cbf') # Item Shop titles v1 Live Home English
        $known += @($stockFixedHash, $englishFixedHash, $englishQuestMenuHash, $stockRewardDialogHash, $englishRewardDialogHash,
            $stockQuestRewardDialogHash, $englishQuestRewardDialogHash, $englishMissionClaimHash, $stockComboVoiceHash,
            $englishComboVoiceHash, $stockHelperInviteHash, $englishHelperInviteHash, $stockPlayerInviteHash, $englishPlayerInviteHash,
            $stockHomeMotionHash, $englishHomeMotionHash, $stockItemShopHash, $englishItemShopHash,
            $stockLiveHomeHash, $englishLiveHomeHash,
            '160267f82cb63e63a8f9191d9d350f59137ed51976c9e6441978d9fc84b8cc8a', # Live Home v3 stock
            '5717c59fc423e468e35ec5463a527944e3a4879039fc97e86b5d405fdf258f2e', # Live Home v3 English
            'dce90d5ad949c1d73926c2b7d902200845deb634d106006c2e3e874e453b7fd6', # Live Home v2 stock
            'f4b1d2386118f458b6bcf74088705afcf5ed8a7244c5c0a16ad58a0e1eae0667', # Live Home v2 English
            'df7df55d398e925ec1d6a26e65cf6f8cb67470baf5740c007ecae6d35d56269e', # Live Home v1 stock
            '8e0541f946d3dac3c713285561e012916166bcb5bed43223f027697267f73ff8', # Live Home v1 English
            '5ea1f5012fd0c2c3e117051bb8bdf479ef1662e6356ec578432d783300f6d7e5',
            '36a4279714d4f0b90531a570b381097cac4097f99bc0b7e8a20fd5a42a1baf4e',
            '05bf4d28bd066524ce1b2a7311d8ce3625d77eaec8104d9af196ea5bfcfe8466',
            '21cdbfa021f12cb8978bba9bec03f0d66820cfc9227e7f252701c32a0a5ecc85',
            '73f3dc991c8e1bc14fe40de1a79df910a4d5119486a92a2d45930d96eb88d8d1',
            '7911f22e7e842ec152db9a345c020eb95880ea207bd1de5ad068bd7b41e32112')
        if ($FixConnectedResults) {
            $targetHash = if ($English) { $englishItemShopHash } else { $stockItemShopHash }
            $edition = if ($English) { 'english' } else { 'stock' }
            $libraryRoot = Join-Path $localState "localization\connected-results\v13\$edition"
        }
        if ($AnimateHomeCharacter) {
            $libraryRoot = Join-Path $localState "localization\connected-home-live\v9\$edition"
        }
    }
    # Preserve Retake's selected card growth after the locale and Events edits.
    $retakeGrowthHashes = @{
        'a16b274f8bf2fa88e4b6dfbf605e8ba2ae8297fb32c5cc1a1e974ac9f4394087' = 'abbff004eb3c3a75f75c030db9121074b362fd8b8fbec7759ce41091bec36e35'
        '71f2e26c4246778357707ece89c8891d1624738fb8a499c6c5110609431d9ad4' = '529c40922946b299c0905d8c356e09c44713013967ff2913c5f147134b9a33d0'
        '160267f82cb63e63a8f9191d9d350f59137ed51976c9e6441978d9fc84b8cc8a' = 'f5c8bf61ddf7894e0ad498330609e0ccffe3fecb7eb34e0ee8db089e57b2a3e9'
        '5717c59fc423e468e35ec5463a527944e3a4879039fc97e86b5d405fdf258f2e' = '2aa11c5044bdd0740ac70e19e482410e1f757912fbba30bf5003d285537ce8b1'
        '27f8ac008f56da74b1b554392180bc8a7fc277005c8de518824bb6cbc56bccd4' = 'd494b38c2ceeb668e75a0892f5760b6d503a71f5ed811875fddb4d7f451f6d16'
        '83183e0aaecd606b248dab42890b4eefd3d3ecfcd47b5dd481f3eee4baa919b2' = '2d236d988c9db5af48e58914cdd6bb98a0c5c28712cbdfe6ddc646e5ff8ddc3c'
        'cd943b4fdec24720a379acbfbf5c6c103d9809bbce28d835fd8baa6f37d7b385' = '0088024d54f34f2b02e2914b7240a0559156ad0d6c02ee2525ae24b5072826bc'
        '6f428424dfd0f5c2b2215a68a3f28d1eea3a1c894dff904d5bcd242d207183a2' = '7f775ffa32c333d0a120186a9fdb8873a1a127370e9260c4405df7ca2803d8d1'
        '9c058423dc76de28ed48cf83285ed829d5cf2c551e90c6bfd9893fabe0236b0b' = 'c105019d00f4e836cafc40b231856b0ddc7aee51b286db0740bf22f2e78da035'
        '387520a8d1d19a3f094e2f6896170819c0786f0b6a44bc6bd77851a4c7616219' = '9e853178d976c688312571e31d196dd2794823054203e9dfcab56aa218b44a84'
        '78b5e2c71d588a93b1908af9f7cefa9d00f81115e3230112ddc8392331d2db0b' = '6bf5c0128d56d6c9f456b9952d0f1ac646bcd46b72afa9db9f22fda49ebd879d'
        '501f07fb3553a69fd7a818cf4055a00c2a1820e72a7c36c0ef8ee5d20de7cfac' = '4100ca53846710d0aa4b0163e15699526807bfa85bb00039274a38dfc239bdcc'
        '96cb723c3a02140446aa21be32f6a6b8446db968798d9359415dda43389529b0' = '52bd59b3c62b1ddda9615a6bfa1c3b4abf941a09c2d4a4932752f5aa96790955'
        '80cfe23834888157a58fab00d56c90be616e6f034035aeea9177a89c6f4609a2' = '4bd5ed1587c2b470b7f4b25a477b9fb228113e57e557cf56f661d09a1b803796'
        '80b92bc772855eaa51435d41827f45ee837d1947965b465bebd5819ccb0cdbd2' = '0055198a10c7d412f010321a66c6687d803b5b1e7fc06859b51a478cd5bb0bd5'
        'd38cc5db4f9142cdf1509640b0cf43921745a471f22462d75b545845fa95e891' = 'a59b33ccf43a434c16096c86634bfe7ab259473762f03479342e5ff4dbf53565'
        'c0c5fe57ce90ef79306dfdcaee78c55b61f6c777b97c01b6910154355c98d8ce' = '61eb08a49e4b27ccf8368dff9fd9b8c7efaf366c98d1642eaa4a2e6f3509b85e'
        '80dac2a071313e721630ce7f2288b2df4fba9ff51225894dce1b41a68f3f6548' = '93604acfeadc38c1cffc2c55043c38e825dd96cee1f02ee29cf225040cc17515'
    }
    $known += @($retakeGrowthHashes.Values)
    if ($FixOfflineTutorial -or $FixConnectedResults) {
        $libraryRoot = Join-Path (Split-Path -Parent $libraryRoot) "retake-stats-v1\$edition"
        $targetHash = $retakeGrowthHashes[$targetHash]
        if (-not $targetHash) { throw 'The Retake preview library has no verified digest.' }
    }
    if (-not $Offline -and $FixConnectedResults) {
        $libraryRoot = Join-Path (Split-Path -Parent $libraryRoot) "item-shop-ui-v3\$edition"
        $targetHash = $itemShopUiHashes[$targetHash]
        if (-not $targetHash) { throw 'The Item Shop UI library has no verified digest.' }
    }
    # Live Home v9 follows Retake and the Item Shop. Keep older builds in
    # the allowlist so enabling and disabling the preview are reversible.
    $liveHomeHashes = @{
        '78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99' = 'd353c859089e6994a570c923e4fc1658268c01350b30f3a20ee91b8753622eb8'
        'f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981' = '9d72a653ffcf067609f1740bc9f60a0c74509410fb95a7a2929bf0c254681750'
        'd494b38c2ceeb668e75a0892f5760b6d503a71f5ed811875fddb4d7f451f6d16' = 'fc06cfbbba76e42a288f3cdae1fdc6042b3ac66bcb4abe207f12a2944c9a0d71'
        '2d236d988c9db5af48e58914cdd6bb98a0c5c28712cbdfe6ddc646e5ff8ddc3c' = '9b24d28db1f2ea7072ad5e40fe115d22865f97ad0c57cc8b9409b24e166013a6'
        'c105019d00f4e836cafc40b231856b0ddc7aee51b286db0740bf22f2e78da035' = 'bc05dbe1437abe5b53b7fb543842854ae41e3c07dde21258d74ad8ff28eeadaf'
        '9e853178d976c688312571e31d196dd2794823054203e9dfcab56aa218b44a84' = 'a066ca8138083d3cbf5f049e93f881d59591247a9fd82750ef536f768a0fc025'
    }
    $known += @(
        'bd085ab9e22e31dc1f35215d0409d9f8714847f30606ed8651bfd3cca2bfc291',
        'c390555da2c361d004c77e7d9124ce9abe3b03b1dd6faebb0d90ecac769924e3',
        '9b021903eacaa21637a8167f5366c3e9992ed138ee2cef4313596f45de152b4e',
        'a16a1103bcfc60fa97006b9315adf618ee9cdf10d293d730cfceae5f8274b1be',
        '88fc00cfa80a9b9a1c687a4df69120b370d05663ed573dd7a6325bf683a3d7ff',
        '276d8b90113a68fcaf65c3a98888017b14fa83648bcf75423c08720f4b631c2b'
    ) # v5 wait-pose previews
    # Allow upgrading Live Home v7 with or without the shop-entry-v5 menu.
    $known += @(
        '1bba96ea47d95ddc41043ce487fe1815cb5c172b32bec4f0d2ea89319a65809f',
        '91c97be58b58c523dc15b9de9ad2691880443e8b2084d4988d6116a883a49a2a',
        '6224ab88de539de47f504325a886f921065b1a9a974e4de872724ad54d5aa675',
        '5505d11418c74a9ce34cec6d84212681e8e9f4e2e6515422bba250fd691feb37',
        '99bea04d0676bc9f908186fe2c2298b24544a1d1ea79ecf2a0e5f64f23568bdc',
        '7bfce85557020b18fbac6b3655db93ef20ec677c5ee5ab074348d89a3f2c1417',
        '73403978e4ffe26cf09c917504959b3c3cdf5192257e2f1965fd69bd13c462a6',
        'acc9e889dba26a40178b3bed930139d9a774e43a18ad8a4cfb9c5627e50e6b02',
        'c341b8de1ff8bd848396372e289cae509ce72ee020645957b097fa7fad6f5637',
        'ab02e2e92a014d692caed030597a5ea013755ef2a5ff3fd1328869b5e9ba80aa',
        '5eaf136b1492a8753b5b2cff0465d77adce2cad5bb9c042af2bfb19ccab4c46a',
        'd645fc9427fafa6c6f91db3f7d57bd0d1cfd0413c45bcdce82fbf53e4b9703ba'
    )
    # Live Home v8 restored the close-up photo on Expand. Accept upgrades
    # from both the base preview and its shop-entry-v7 build.
    $known += @(
        'b7b6e5458cc04da0b9e734e80574217c109b7e83d7dbca9743a457bf75e8b0b6',
        '62ec141180fe212993e85262d89f53d5d1e7482a8f1b251417a2abbef95eaf6f',
        'ae091a27dda76757651c0bdca1837f76694f5a655783ac5092736d5b5fc994ea',
        '77ffed961b859e6749b6f4b976454167ce2a96d4fb0a53871e7598bc01e1e009',
        'ef4ba1186d14db8e9c507311b4893a0825f56337d03dd7620aa3715a21094eab',
        'd189a6d99db0846ced28c2bbbcb31d1f7e640f18472937355741d587e3f5821f',
        'b67d7601a3f2b5f1bc8611d06cdd4371d49b126e2f4eb3a2296cff1b56d731c9',
        'fc9cba822780573dd60c64dcba769dcdb053aab47bd79cb5f55cb5e48b92b368',
        '356e8a56a9fe6058ac45055cf8ae8a3e5fd7f41a70028770f0dca5fc6f2ab08e',
        '415b8847c2d23d649f08ee8b5bebdb27f257d9e20a9ff20b4b869d7f09185ee9',
        'f8ddda2428b38e223c51726e5281d8ad32cbdcbb748dcc560b715fbcb52aaec4',
        'c872f4357a4ccd965f715fbe56d6ddd4a3e4e7882fd4a6474c65470a50285989'
    )
    $known += @($liveHomeHashes.Values)
    if ($AnimateHomeCharacter) {
        $targetHash = $liveHomeHashes[$targetHash]
        if (-not $targetHash) { throw 'The live Home library has no verified digest.' }
    }
    $oldMenuReleases = @(
        '7e849db373c3ba88dd34074f5ac242efc5e251bcdd178fe2e589ed3071b780b5',
        'f13deb009cfa10298d51a86f172d368a36dc17559c205a062c979a4812d8fc38',
        '567d2ff249e87888cb85ac5d96cbe8010e29d922e1d10544f54abb17c59220c6',
        '79e08ab47eeeb284bc195faa674494a4393840bffef954cdc52d854afed07402',
        'd70560fa428f4aacd6dbc535a5fc1068c7a6a8f5af375864bcb6adda9ef4266c',
        '2a53ddac24b0480f044723edc4ccfc8233cce7685cfb37bf43abc666bfd387ba',
        'ae5bb00519643cc37a141a1d7ba0e27004506f5f861e16a50ebb370e3588fddb',
        '13cde527a8adea2d8e6df22e524dc8ddee6ea5f07284f15ebc2f82b33b0c8dbd',
        '736d92eae0384b9be52b30a7da1ac105f6fb814634549a7cf01cf10968c76829',
        '49d3096401cadd449f0e687b10f091fc03a703e2194ffd908a6c757ab845482b',
        '3f9367f2d9703777cbe32a877d01d60d16caf72d8c68daa51246a0b3acb9f1be',
        'd3c6f24a863b62d62866a59ee7d419f1dec0fe3762006bda39f8ec81ba3f7491',
        'ddeec78f745256dcf7b3e6abe551d0e2d65d941ce719cc32a1b544c2faff033d',
        '5957456a0104662365bb015dd640045565e014dc66c54bfc3f287f7c3126649b',
        '506de614dd0c46ddd3230b8d3c1f48826db3ecaf275209d6b8ac567618b392be',
        '65c8077b2d190ce541206cbbeccc98f1e81971212944ae6736d3a962bfd4f306',
        'e1d122af9fb25cd5e6a0e09c441b9d412e7121a778d8a374e3bff3f4b7666afd',
        '5bf0ce0471ef3af04ac487a6b2c7271c260e2e59541241446a3a298c6fa5922d',
        'e21a789d63b7cec746c8148a9602322b348be0e5b060bd3918794ee6a5c828be',
        'b1ce36b90f52b1a4b0c44c76c099e445159191e0eef0cf4d89503141bb9f3399',
        '9cd2aa246b20a747e1e563f66de05b59675eac67c0615eef198010946e0edf94',
        '9089dd7d5227f200cf08e548735b7a04f043421616f7e5c68c6ab40c2952e55a',
        '36a71c2bb2d90a828a745690fb9c3caccd5b313f02f858a53519d1dbbb146472',
        '7415a6f31159ab62dfdea508b111d1c159cfdbe9245d7e2a7455847292c4a030',
        '6b015ac25fc3ccb2a346f82a2dfb13d9529c364f4e39af3c7e03518517eeed23',
        'de6d14eebb5fd950a4db68834cf0412906802150e094bfb8e113ed852da030a3',
        '58f5f7376f6021e77cb29de589bc1ab795a5dd0a378bb4eeaed97db72c1fc792',
        '8c32ceb31a60ecf6aeea1ecc9aa6e17fc735b24e13912c22141e1d78f35651d4',
        '2d24ab7f5d0fc9ee35464f78c9ae1bd79c6c5a4ac4fb26792bacca4e670d4428',
        'b0fe712337f15b1469ba1e08f7541bb516570cb88c0401e81104da1c5fd657d4'
    )
    $known += $oldMenuReleases
    $legacyWindowShop = @(
        'a5f4f1fb6b56adb0ca0467c1254d0ca4af1448a02bf21111b3d31f4bae742ca3',
        'a8390f39effacef2f66ad01539c06221d48aa5bfdcf1ef3db3ca287c682f7ca7',
        '3980e760bb9376390aab86e530e7ef64c3314065d675bbeafbe99dfc5489efb6',
        '1f380f8297bd76e2bd9dc10154e023e3bb6759fd4dad8198dc698a4ab3d4e9c1',
        'd81e6835a7b62c4b1c138d11ed093b60ed2e2f7abbd6b69b46fed3c22b0365ff',
        '003d21b063608aa2c0e0848f89bd530abb8604de2b8ab87017e9826722c7d6d8',
        '6880e458a413893c3a41a719e545b22a91f332d0051c973e2b5b697763030450',
        '21a006e00187f03834509e2cfc27ef3c3c722c95155a64d4c9c28bceadc7d5b8',
        '6dd66eb38f8beb5dcb3906707a1b2b62281526466f85d0e3a624fd33771fd966',
        'e950cec8de7a7d29310dd7a83481d615cfbe23179d45d032fcc6d58503dd6aeb',
        '6f0b1747226e2c0cf47de0f9cb8ca0928e09beb97745edf9f8985638e3c6ff1f',
        '6f25d9432ce7756dee0bd5d4678e4492fdd17d68191cb1249271d48526b62c44',
        '1b9540f167e6799a522a4ded24fb9f25fe66478c945cc9eb335597eec7934fa8',
        '25273986332b909873c54173c269030e1671b3182fa7a69deacffbc8680abd1a',
        '6610304cc7b687f4ccec994f0913dff16f55f603823f23d67fe80ae4641dcd32',
        'f2b645b597a4e1a3762bea5e944f7430e924cda0a2b20b96f36c8e45f9d0ddd8'
    )
    $known += $legacyWindowShop
    # Existing v5 libraries may already be installed with either shop mode.
    $known += @(
        '71276acacf810a11366e8ec0eb3c459f913050fe9e92e7281af777045164187f',
        '3a1ebc87fdec0a54a38a9a99c7708db0a6e5e5d09f64a30cce5c525a15077c91',
        '9fbc17637696d58007b7106473abc45595b98c32b4edde0fccf59860aee30730',
        '25fc4a5c95a2c96c7495336cb31fcc8d23f0e131ec113aa6ba69a3e405d61caa',
        '540a37134319eaf4e1a46732250dd385519bfaac7ee9d50351042b01afbb1c66',
        '000f3f6cecccbb45fb6031101ac8377310e8f78dcde4ae5dc1cf7112d9e07ff0',
        '653f9c7f037a53109db15c0721c07ae786fa9edc71d27ecb4515afda60520b57',
        '2b5f6da35e99d3a0161ddc8b0224cc076ec561987e3c66a2ba7b6575b32aa583',
        'c80dd88fb9e277a9c32c116ade75469eb973b18b8b5a37a151d381d3b771dca2',
        'c400f65870770f2127aa4117090511e0ded8ad8386b4fc51ae2b6ae528c5f233',
        'c064c3b4c56088ad2d5da7d631ed4e17f6f53dacfe96fb3177dafa93fbbd60a7',
        'd52a12f4dd275932d1b04288bb7edb1dc664ab954e18a8a9d1ce5fc7852ebc85'
    )
    # Allow upgrading clients still using the single Item Shop row (v6).
    $known += @(
        'b8b2c3b7ba65a1ffb337591f0742b57f280b631d1395792ed69448c8b1a936ff',
        'c8b4a3bc76df169a62bf1b5124c32d7f794b626d53a993f1c4263fd6105d6a2b',
        'b79eb551bf754a8fff0a91f2bba7a4022c6f1a87d389032d131b335d5b8fb4b5',
        'd8588f13df06358a28389e0cb6226e6370adac27e7ac71050b74b9c825d93a01',
        '948e23bfde33dac760d4beb38fac2e69c53b8cc54e33ba6c70cc476d160096d4',
        '58416e003808c0f255290f6bc6de5050a0674551a9730c447cf35a2aab5a2160',
        '76f054aa9a89ef150a0cf434cbc46360c252bebc2236fdfc8f124bb6feacd756',
        '182500bad85d2dc72a30f24069e7a1c98605059939488c287f7051d6fb26529e',
        '8b0906b9aee7732496d5e99e16207cb0e6341013c5e24689e0742f559e23582e',
        'aeeec79c6669cf87621b47a0bb398215c15f21764d3cf21bc0ef5ab2b535b450',
        '6b63f0af174546f21558fb6d3bcb3d2a590ca9d0768ccab40b54d116c4d133cb',
        'd607de7e61d6e71239bec7a9b85d7c39e52bcb58c5003fd0d7e0c4532e3e4e49'
    )
    # v7 only picked up connected orders after the native shop had opened.
    $known += @(
        '69c75cd9c995b38cca3538d8e4355e381ddeca7cff073807b36a9641e97ead93',
        '15d6f08232edfdcf4887e983ae8d73f93bb5ac9ed10a806c56775a300b6e4c6e',
        '43cc67d50e07caa0abb9f8c215a35bffbf81042d601b101f72377c0e5315924f',
        'a3fc5c717b58a1a658925643073dcb94e1a6c7cdf3e81406780a1df734b23358'
    )
    $shopEntryHashes = @{
        'a066ca8138083d3cbf5f049e93f881d59591247a9fd82750ef536f768a0fc025' = 'bd5eb383747a7e16459eb3f77a6a4ecad4f7a7e6877aeba7666e4f8a3c86b373'
        'bc05dbe1437abe5b53b7fb543842854ae41e3c07dde21258d74ad8ff28eeadaf' = 'c1e43c2a0f52f94decdfcac4af55d833d78b89ebe537987d95d9cfd317dd4e8d'
        '9e853178d976c688312571e31d196dd2794823054203e9dfcab56aa218b44a84' = 'f650726773d319b2845708e8505a8c84a086a6c762db0a33ec7cf9118735a9f9'
        'c105019d00f4e836cafc40b231856b0ddc7aee51b286db0740bf22f2e78da035' = '94047d58e428e696eaaa5c3eca5bf349fef7efb87d40665c027d40c04ef537f6'
        '9b24d28db1f2ea7072ad5e40fe115d22865f97ad0c57cc8b9409b24e166013a6' = 'fa62d5c33b1dea88cc75781f7bf1ae66f4be5634369f186e66cdcbe50609eac3'
        'fc06cfbbba76e42a288f3cdae1fdc6042b3ac66bcb4abe207f12a2944c9a0d71' = 'c8a7d5e4781edffb5b49dd1b5c542f5ff07167c5f2f56d850d13214e9816bdab'
        '2d236d988c9db5af48e58914cdd6bb98a0c5c28712cbdfe6ddc646e5ff8ddc3c' = 'f0c336d4a1b1461113e5f5c93279df7a3a31f510b4a41c617624f4b66cb2cb5f'
        'd494b38c2ceeb668e75a0892f5760b6d503a71f5ed811875fddb4d7f451f6d16' = '80ac482f0ad6dd1a2b32eada00fb402e4b7d897feea225480a880619146914a4'
        'f0041d3bc9ae6ac3c6f552cfea81f7195486327ac74b013c138d2fc2fa9e3981' = '74b4571953957e4f10a08b3201b0c943b881217d96f7d3d6893972a142f7bf7f'
        '78da43d7ee45d6584ffa4061569cec2e36ca514597db1b900b9da9d1046c2d99' = '0e42a29475e631e38751af5c6a6c8a42f7ace7c368c65dcfcd744f9f0038c991'
        '9d72a653ffcf067609f1740bc9f60a0c74509410fb95a7a2929bf0c254681750' = 'f427d86b1a3ff02ac13cb29cb03d7f69134470fa0061eadada2151bd7886cf9e'
        'd353c859089e6994a570c923e4fc1658268c01350b30f3a20ee91b8753622eb8' = '6710cd2003bf9e11cef7ba2f760570ae6bfe4fbd3ae68781b526f51f577fdb16'
    }
    $known += @($shopEntryHashes.Values)
    if ($FixOfflineTutorial -or $FixConnectedResults) {
        $shopRelease = 'shop-entry-v8'
        $libraryRoot = Join-Path (Split-Path -Parent $libraryRoot) "$shopRelease\$edition"
        $targetHash = $shopEntryHashes[$targetHash]
        if (-not $targetHash) { throw 'The in-game shop has no verified digest.' }
    }
    if ($Offline) {
        # Also recognize these variants with the option off, so the very next
        # Offline launch can restore the standard sensitivity and drag limit.
        # v7 standard, 360 and pan releases may still be installed at upgrade.
        $known += @(
            'a8ae38c6826349c097239f137a3fc1fe439bc5adbd9c6ee0ba000a11614aca4c',
            'e8d8383d8714a57997e288f215b1e51077cc466dd55e4802bbb55e3a2fe36e3f',
            '98dbe23a53c43d0382d6f5f4b2d6c9b584c0fd6633ddda4bd951543c0275f315',
            'b4d0c9476806a2d2ee6bdb9d221c70215e50b9251142c297b5b70af4910e1987',
            '5a757e1512c5de7e9b6696c83720b83521ec1d025f75ed72da4b460c0c0d6b3a',
            'fa361f63efd96e42bde6d86e109d5f4663f6465af72849d482546a21d0bddb82',
            '3b6f386fb34d14e93f38cefca2a2b2248e7389a2fb57f356cb6f159c503925cf',
            '1e1ff25274ce0ea9817b1ee221ee0d3d0098f73fa9ecbfa2566600a5adeaf3c5',
            '47700709358d657167ef5b7af66529356f073954fe7107f55e1bb63a40b08e2f',
            'bd01aae1ca51efc9368a09cb660f1358d1805be7928351c8503aefeddd183e16',
            '256f433c5a1b127f1428ad5b21f9794caa7dc12a605a1e9feb194da58e41427d',
            '32aa51eb4ebe8eb699ec77353a5222d6000aa8a2350d04831c79c4ecdb7d6d2f',
            'b1a876091663dfa5d50c2968444517ed7c61db2e776279e8c63105abc43b07e2',
            'ea02f67311df80f2835d8b99d178f8a7d7a3db7b0a0965ea16cea2db45c75103',
            '3bfec5b01908945827553a5c310ea98c82dd81985115b8290990f65303db950e',
            '11e4024c5d60ce4e6d505c98d077c335b601fca419e96d4dccae365c59f7ef6c',
            '187b359e8adc86a94fa23f45f6a15036f885486231a5be7d173bfbb3a3a2e070',
            '3d4d4d77612a850f71e5599a24b8d1bac875124eafeb5e50c7b61beefd500f05',
            'd0df1619a5c409b65d18c168664c288325ca16b90b9c2ccb95383a5324b8371f',
            '9a523bec85b799709df25a89a6ce4df9201823be00dd1adcce89a3cbc1227b5e',
            'a7520cbf106e9f493dd144ac827a1ee50083ae0435d8a51059103b2262e9eb26',
            '084e8562ddb21508ef57e739eee945d8a44a04bf320fbecf713dec8c42a7ddf3',
            '0056fbe1fb9bc7e624d4c06b1334a923644a91d40ef07f06ae27c8a078954ad7',
            '68ffc7bfd4ae2e5f6f6a0e1ff8e7e329fb562ced17478125f1ed8c4161eac618'
        )
        $shotRotationHashes = @{
            '94047d58e428e696eaaa5c3eca5bf349fef7efb87d40665c027d40c04ef537f6' = 'a1ad30c84ad4543c433fe5d48298e771ba61a76c9419d78df186e0d1f629bd9e'
            'f650726773d319b2845708e8505a8c84a086a6c762db0a33ec7cf9118735a9f9' = '52e3867fa4168f60a5826c11b3f0fb680354f9d68f78611520ea7e082b0d9931'
            'c1e43c2a0f52f94decdfcac4af55d833d78b89ebe537987d95d9cfd317dd4e8d' = '089a6b40df0b67406ef701d4712c778de2a197f460b3870d78bbef637b86b35f'
            'bd5eb383747a7e16459eb3f77a6a4ecad4f7a7e6877aeba7666e4f8a3c86b373' = 'a83a227fb50d746296bbfcfc21125d2c37abb6ddac1b554e85340057aec806a6'
            '80ac482f0ad6dd1a2b32eada00fb402e4b7d897feea225480a880619146914a4' = '0ecddc9f24a9a05c3e13e0992550dd61b86d11a8c70e64d7faa8a08aad6a4644'
            'f0c336d4a1b1461113e5f5c93279df7a3a31f510b4a41c617624f4b66cb2cb5f' = 'fa69a4fb62dae7e4ee379abece292a0d6c3f44df5148090b0d7d20ee795d373f'
            'c8a7d5e4781edffb5b49dd1b5c542f5ff07167c5f2f56d850d13214e9816bdab' = '6c85fda64d9b19dbba0e388b6473f24eff960781445c1c91767c669a5472dd4b'
            'fa62d5c33b1dea88cc75781f7bf1ae66f4be5634369f186e66cdcbe50609eac3' = 'ac6e89e799bbe8dc838dea4dbf0bda3ff1878d4cf088f8b21e6ec957b1da7ee0'
        }
        $shotPanHashes = @{
            '94047d58e428e696eaaa5c3eca5bf349fef7efb87d40665c027d40c04ef537f6' = '92db3e33e9a8a516e81b36ec8869c0c124a44249a7abf3b320af3530e9cb1fec'
            'f650726773d319b2845708e8505a8c84a086a6c762db0a33ec7cf9118735a9f9' = '590a51f49f0922cd5953d0e3c61808e92a8f81fe18e979fa958ab56279069317'
            'c1e43c2a0f52f94decdfcac4af55d833d78b89ebe537987d95d9cfd317dd4e8d' = 'b2e1a563970e55b9f17ea062923a4dab47a3f61bd82ab29829ab9126d3999aa7'
            'bd5eb383747a7e16459eb3f77a6a4ecad4f7a7e6877aeba7666e4f8a3c86b373' = '05ce4bffa069e90d51a48cd9830b202cfce66be0393f86abbd25da104feec6c5'
            '80ac482f0ad6dd1a2b32eada00fb402e4b7d897feea225480a880619146914a4' = '140481adc209e3a9b37bd406ca3dbb8ed04b13ca00a6081972d94d26a00224f3'
            'f0c336d4a1b1461113e5f5c93279df7a3a31f510b4a41c617624f4b66cb2cb5f' = '353547e877252224999c2af7c59023b4c20cf509b4e7274a79f3bc956f14c489'
            'c8a7d5e4781edffb5b49dd1b5c542f5ff07167c5f2f56d850d13214e9816bdab' = 'cbf9e6daa4e4b7a976285705b6cf7e706861c8b3653902ea3b00fb2a8e0125c8'
            'fa62d5c33b1dea88cc75781f7bf1ae66f4be5634369f186e66cdcbe50609eac3' = '4d4abec2b87c98401ca11573e36b1051d3eab28217e76772de6388b61a33f359'
        }
        $known += @($shotRotationHashes.Values) + @($shotPanHashes.Values)
        if ($OfflinePanShotCamera) {
            $targetHash = $shotPanHashes[$targetHash]
            if (-not $targetHash) { throw 'The free Offline camera has no verified digest.' }
            $libraryRoot = Join-Path (Split-Path -Parent $libraryRoot) "shot-pan-v1\$edition"
        }
        elseif ($OfflineFreeShotCamera) {
            $targetHash = $shotRotationHashes[$targetHash]
            if (-not $targetHash) { throw 'The Offline Shot camera has no verified digest.' }
            $libraryRoot = Join-Path (Split-Path -Parent $libraryRoot) "shot-rotation-v1\$edition"
        }
    }
    Set-ManagedLanguageLibrary 'libspsys.so' $libraryRoot $targetHash $known $nativeLanguageMarker (Split-Path -Leaf $englishRoot)
}

function Set-OfflineCatalogLanguage {
    $stockHash = 'a4c71716750cd02a30514fc6f4b26e62b46f9d6f2607d2130c622652924e6144'
    $englishHash = 'e367c1dfbb2021dc599c9e730b8a9d8ac2aaf86003af0f5787d0d85d323a0329'
    $stockCacheHash = 'a08771fd33e05691d68ad5a2f3c49734b65a7b045d06010685a14ce31f87811d'
    $englishCacheHash = 'fe8f63cf87de34590cf75b59e911faffaa735b70e67b55e5797491c4b85fb6b7'
    $stockItemsHash = '2fa671653568901c65105edd3b7049adace8212c907f5fb296ffd36acc6849c8'
    $englishItemsHash = '053a6d39ac60c9563dbdfed9a1190b0a58653fbab4adaf59c930cf357a071fe4'
    $previousEnglishHashes = @(
        '2b7967b2ca85fe81af895f605d557583ef2ac9c7c0973ac588848c6e94f119e9',
        '116e2019ac5196784b5da78f3b6ec5a645d105487b2d08902e64c1bcc7f06453',
        'd95e1587c1515da9a1d93b531cead05bc213b47b9947a1f8481c548c3213ce69',
        'caf468f11a61927287185bbaad8c4f6bda603f1396e052c2eaf18b56692da29b',
        '3da61fe97543bdb7d247261cc7f61413f6f1106b1c0782d32aae86c201bb4fb7',
        'e1d9dc5151c171f5572ceea208e1637b3cbfeac642784c6cbd3bdc7028d7c86c',
        '0d08afda6b6649168c437eaa9a5a5a86db4097746e0368ff67213370deb468ab',
        '0bdf82049d032a41f7d96cb524af87fb61bf44b27420a5c836ebbc1d52012cec',
        'f02929de164a9366b01d8a1f21ce0ffa6342d7a056f79fae6c935eba890926c3',
        '1bd9cfdb0018c23622a468315a27da6e5c10d97dae47cccd02ffac993369b7af',
        'b33dc5d608889208392743aab5eafefc5762eb3b3691cf229feffc6a96f08c5e',
        '4df3db62563253834f35cfb992048c55fc1ddc22110903128fb20e98f07d6dfb',
        '02173bebe72dc08d2486d627812c7aa47343f308d409963fda8cbfddd3e38261',
        'c30ae255829a305dbc67a7596a7dfc822228000e8efe535a5c9b12f0fd26d9a7',
        'de8093b732121bc77b02854621689ce1bf5e5e5491c2a78b6063ce5e7cff36d5',
        'bb2630243ad30fea2413c2c3fb37d4f270d12f05a8f08ce6d8d435f3919e1f35',
        '1f7e4ebf744b723d5e3c2bf811e3e83a748aeb435c4cf9b76be11960ff213d1c',
        '3e40ecbd73875fbe54f9a74f1d9e11a5e1e8a02773cc0443fec4c69f8beabfb3',
        '510b3580ce9d6e30ae89850f2f2ce2ef6ea63e8001df68d24076e73fee6f8fdd',
        '8a67e5611f868be2e5134a2333bbe0faf8b3e879f53624a3d6580d88300809a0',
        '69e7fe0750960be3bbb87b9970cb766301a9a888fd3bb4c1acf3572f91271d25',
        '8b3cf4320e45f40c0807a06578e7ff7d67ce99214f03e098dd348fc971738a81',
        '53189532400e379e09c7478051fa71066bc3392deb43cba930acebbd06ce5e35',
        '61002314627c11578c623ac5820f1d1e179a07a2c732413da5cc0117a9e7c340',
        '8ce1b970bc0cdace07734286cbf50ada33a75632c2d764c0008e7f4b7bd25302',
        'eea146a507d8327c6507a1166019b38df75702920dda7002241354d98fa6a0f3'
    )
    $targetHash = if ($English) { $englishHash } else { $stockHash }
    $edition = if ($English) { 'english' } else { 'stock' }
    $known = @(
        $stockHash, $englishHash, $stockCacheHash, $englishCacheHash, $stockItemsHash, $englishItemsHash,
        '85060f2d95fbcead5fdd3ee4476949c6cc8c7ee51656455169001ac4ac337768', # Stock inventory v1
        'd9d2f53fd0e5bc41f7d6bb07e52aa3fe0e00509fe8c2cc74ae75d1a1d748326d', # English inventory v1
        '3c9fa10a7321631374c29fd73b06a0071b952730cb5d80767748be62ece6b93e', # Stock cache v1
        '49d916aecd9dd477b00df949759e7af25fe7ee2f71110697b51bf7bbeb318f7f' # English cache v1
    ) + $previousEnglishHashes
    if ($ReuseOfflineCatalog) {
        if ($ProgressPython) {
            $targetHash = if ($English) { $englishItemsHash } else { $stockItemsHash }
            $catalogLibraryRoot = Join-Path $offlineCatalogRoot "inventory-v2\$edition"
            if (-not (Test-Path -LiteralPath (Join-Path $catalogLibraryRoot 'libktsys.so') -PathType Leaf)) {
                & $ProgressPython -B (Join-Path $PSScriptRoot 'offline_inventory.py') $offlineCatalogRoot $edition
                if ($LASTEXITCODE -ne 0) { throw 'Could not prepare Offline inventory support.' }
            }
            Set-ManagedLanguageLibrary 'libktsys.so' $catalogLibraryRoot $targetHash $known $offlineCatalogMarker 'v24-inventory-v2'
            return
        }
        $targetHash = if ($English) { $englishCacheHash } else { $stockCacheHash }
        $catalogLibraryRoot = Join-Path $offlineCatalogRoot "cache-v2\$edition"
        Set-ManagedLanguageLibrary 'libktsys.so' $catalogLibraryRoot $targetHash $known $offlineCatalogMarker 'v24-cache-v2'
        return
    }
    $catalogLibraryRoot = Join-Path $offlineCatalogRoot $edition
    if (-not $English -and -not (Test-Path -LiteralPath (Join-Path $catalogLibraryRoot 'libktsys.so') -PathType Leaf)) {
        $baseCatalogRoot = Split-Path -Parent $offlineCatalogRoot
        foreach ($version in @('v23', 'v22', 'v21', 'v20', 'v19', 'v18', 'v17', 'v16', 'v15', 'v14', 'v13', 'v12', 'v11', 'v10', 'v9', 'v8', 'v7', 'v3')) {
            $catalogLibraryRoot = Join-Path $baseCatalogRoot "$version\stock"
            if (Test-Path -LiteralPath (Join-Path $catalogLibraryRoot 'libktsys.so') -PathType Leaf) { break }
        }
    }
    Set-ManagedLanguageLibrary 'libktsys.so' $catalogLibraryRoot $targetHash $known $offlineCatalogMarker 'v24'
}

function Set-ManagedLanguageLibrary(
    [string]$Name, [string]$LibraryRoot, [string]$TargetHash, [string[]]$KnownHashes,
    [string]$Marker, [string]$MarkerValue, [string]$InstalledMessage
) {
    $packageDetails = @(Invoke-DeviceAdb shell dumpsys package $package)
    $packagePattern = '^\s*codePath=(/data/app/jp\.furyu\.tologra-[A-Za-z0-9_+=-]{1,80})\s*$'
    $codePathRows = @($packageDetails | Select-String -CaseSensitive $packagePattern)
    if ($codePathRows.Count -ne 1 -or -not ($packageDetails -cmatch '^\s*primaryCpuAbi=x86\s*$')) {
        throw 'Could not find the x86 installation of the game in the managed emulator.'
    }
    $codePath = $codePathRows[0].Matches[0].Groups[1].Value
    $libRoot = "$codePath/lib"
    $nativeDir = "$libRoot/x86"
    $destination = "$nativeDir/$Name"
    $apkPaths = @(Invoke-DeviceAdb shell pm path $package | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($apkPaths.Count -ne 1 -or $apkPaths[0] -cne "package:$codePath/base.apk" -or
        -not ($packageDetails -cmatch ('^\s*legacyNativeLibraryDir=' + [regex]::Escape($libRoot) + '\s*$'))) {
        throw 'Android reported an unexpected path for the installed game.'
    }
    $checkPath = "[ ! -L $codePath ] && [ ! -L $libRoot ] && [ ! -L $nativeDir ] && [ ! -L $destination ] && [ -f $destination ]"
    if ((Invoke-DeviceAdb shell "$checkPath && echo ready") -notcontains 'ready') {
        throw 'The managed game installation is missing its regular x86 text library.'
    }

    $readback = (New-DeviceReadbackPath)
    $transaction = [Guid]::NewGuid().ToString('N')
    $before = "$nativeDir/.pause-before-$transaction"
    $staged = "$nativeDir/.pause-next-$transaction"
    $uploadStarted = $false
    try {
        Invoke-DeviceAdb pull $destination $readback | Out-Null
        $currentHash = (Get-FileHash -LiteralPath $readback).Hash
        if ($currentHash -notin $KnownHashes) {
            throw "The $Name library in Android differs from the verified game versions."
        }
        if ($currentHash -ne $TargetHash) {
            $source = Get-AppAssetSources $LibraryRoot -Required @($Name) -Optional @()
            if ($source.Hash -ne $TargetHash) { throw "The local $Name library failed verification." }
            $installed = Get-ExtractedLibrary $destination
            $uploadStarted = $true
            Invoke-DeviceAdb push $readback $before | Out-Null
            Invoke-DeviceAdb push $source.Path $staged | Out-Null
            foreach ($upload in @(@{ Path = $before; Hash = $currentHash }, @{ Path = $staged; Hash = $TargetHash })) {
                Invoke-DeviceAdb pull $upload.Path $readback | Out-Null
                if ((Get-FileHash -LiteralPath $readback).Hash -ne $upload.Hash) { throw 'The pause library upload failed verification.' }
            }
            Invoke-DeviceAdb shell "chown $($installed.Owner) $staged && chmod $($installed.Mode) $staged && restorecon $staged"
            $prepared = Get-ExtractedLibrary $staged
            if ($prepared.Owner -cne $installed.Owner -or $prepared.Mode -cne $installed.Mode -or
                $prepared.Label -cne $installed.Label) {
                throw 'The staged pause library has different Android permissions.'
            }
            if ($Marker -and $English) { [IO.File]::WriteAllText($Marker, $MarkerValue, $utf8) }
            $publish = "$checkPath && cmp $before $destination >/dev/null 2>&1 && mv -f $staged $destination && echo updated"
            if ((Invoke-DeviceAdb shell $publish) -notcontains 'updated') { throw 'Android did not update the pause library.' }
            Invoke-DeviceAdb pull $destination $readback | Out-Null
            if ((Get-FileHash -LiteralPath $readback).Hash -ne $TargetHash) { throw "The installed $Name library failed verification." }
            if ($InstalledMessage) { Write-Host $InstalledMessage }
            elseif ($Name -ceq 'libktsys.so') { Write-Host 'Updated the offline catalog language.' }
            elseif ($FixOfflineTutorial) { Write-Host 'Applied offline gameplay fixes.' }
            elseif ($FixConnectedResults) { Write-Host 'Applied connected gameplay fixes.' }
            else { Write-Host 'Updated the native game text.' }
        }
        if ($Marker) {
            if ($English) { [IO.File]::WriteAllText($Marker, $MarkerValue, $utf8) }
            else { [IO.File]::Delete($Marker) }
        }
    } finally {
        [IO.File]::Delete($readback)
        if ($uploadStarted) {
            try { Invoke-DeviceAdb shell "if $checkPath; then rm -f $before $staged; fi" | Out-Null }
            catch { Write-Warning "Could not remove the staged pause library files on $serial." }
        }
    }
}

$running = Get-ManagedEmulator
if ($Stop) {
    if ($ExpectedEmulatorPid -and (-not $running -or $running.ProcessId -ne $ExpectedEmulatorPid)) { return }
    if (-not $running) { throw "No managed AVD is running on $serial in $state." }
    $ownedProcess = Get-Process -Id $running.ProcessId -ErrorAction SilentlyContinue
    if (-not $ownedProcess) { return }
    try {
        $consoleName = (Invoke-TimedAdb 'emu avd name' 3000) -split '[\r\n]+'
        if ($consoleName -notcontains $avdName) { throw 'Unexpected AVD name.' }
        if ($ownedProcess.HasExited) { return }

        try {
            $homeResult = Invoke-TimedAdb 'shell "input keyevent KEYCODE_HOME && echo workshop-home-sent"' 3000
            if ($homeResult -notmatch '(?m)^workshop-home-sent\s*$') { throw 'Android did not confirm the Home input.' }
            $gameActivity = "(?m)^\s*m(?:Resumed|Pausing)Activity\s*[:=][^\r\n]*\b$([regex]::Escape($package))/"
            $pauseWindow = [Diagnostics.Stopwatch]::StartNew()
            do {
                $activities = Invoke-TimedAdb 'shell dumpsys activity activities' 1500
                $backgrounded = $activities -match '(?m)^\s*mResumedActivity\s*[:=]\s*ActivityRecord\{' -and
                    $activities -notmatch $gameActivity
                if ($backgrounded) { break }
                Start-Sleep -Milliseconds 150
            } while ($pauseWindow.ElapsedMilliseconds -lt 3000)
            if (-not $backgrounded) { throw 'Android still reports the game as foreground or pausing.' }
            Write-Host 'Android moved the game to the background.'
        } catch {
            Write-Warning ('Could not confirm Android backgrounding. ' + $_.Exception.Message)
        }
        if ($ownedProcess.HasExited) { return }

        if ($Offline -and $ProgressPython) {
            try {
                & $ProgressPython -B (Join-Path $PSScriptRoot 'offline_profile.py') capture --directory $state --adb $adb --serial $serial
                if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not refresh the Offline profile snapshot.' }
            } catch { Write-Warning ('Could not refresh the Offline profile snapshot. ' + $_.Exception.Message) }
        }
        try {
            $sync = Invoke-TimedAdb 'shell "sync && echo workshop-storage-synced"' 7000
            if ($sync -notmatch '(?m)^workshop-storage-synced\s*$') { throw 'Android did not confirm storage sync.' }
            Write-Host 'Android storage sync finished.'
        } catch {
            Write-Warning ('Could not confirm Android storage sync. ' + $_.Exception.Message)
        }
        if ($ownedProcess.HasExited) { return }

        if (-not $Offline) {
            try {
                if ((Invoke-TimedAdb 'reverse --list' 2500) -match '\stcp:443\s') {
                    $null = Invoke-TimedAdb 'reverse --remove tcp:443' 2500
                }
            } catch {
                Write-Warning ('Could not remove the ADB reverse route before exit. ' + $_.Exception.Message)
            }
        }
        if ($ownedProcess.HasExited) { return }
        $shutdown = Invoke-TimedAdb 'emu kill' 4000
        if ($shutdown -notmatch '(?m)^OK\s*$') { throw "The emulator did not acknowledge shutdown on $serial." }
        if (-not $ownedProcess.WaitForExit(15000)) { throw "Android is still running on $serial after the stop request." }
        Write-Host "Managed Android device stopped on $serial."
    } finally {
        $ownedProcess.Dispose()
    }
    return
}

$apkHash = if ($Offline) {
    '0A28603191D9AEE0208BF1273A6D9CB8F3AEC082D573F476CC99C6B93A01926D'
} else {
    '8B499EBECE74B5224EDDC4A2AB28A298E414E1418E105CC29D313FA91CFE9C42'
}
if (-not $ApkPath -and $Offline) {
    $ApkPath = Join-Path $installation 'tologra-revival-v014.apk'
} elseif (-not $ApkPath) {
    $candidates = @(Get-ChildItem -LiteralPath $installation -File -Filter '*1.11.2*.apk')
    if ($candidates.Count -ne 1) { throw 'Pass -ApkPath for the original Gravure Chance 1.11.2 APK.' }
    $ApkPath = $candidates[0].FullName
}
if ((Get-FileHash -LiteralPath $ApkPath).Hash -ne $apkHash) {
    if ($Offline) { throw 'Offline mode requires the verified tologra-revival-v014.apk.' }
    throw 'The file does not match the original 1.11.2 APK used by this project.'
}
$appAssets = @()
if (-not $Offline) {
    $recoveredDefault = Join-Path $localState 'data\recovered-assets'
    if (-not $RecoveredAssetsRoot -and $null -ne (Get-MenuImportAttributes $recoveredDefault)) {
        $RecoveredAssetsRoot = $recoveredDefault
    }
    if ($RecoveredAssetsRoot) { $appAssets += @(Get-RecoveredAssetSources $RecoveredAssetsRoot) }
    $recoveredPaths = @($appAssets | Select-Object -ExpandProperty RelativePath)
    if ($TitleAssetsRoot) {
        $missingTitle = @($titlePaths | Where-Object { $_ -cnotin $recoveredPaths })
        $missingOptionalTitle = @($optionalTitlePaths | Where-Object { $_ -cnotin $recoveredPaths })
        if ($missingTitle -or $missingOptionalTitle) {
            $appAssets += @(Get-AppAssetSources $TitleAssetsRoot -Required $missingTitle -Optional $missingOptionalTitle)
        }
    }
    $login = $appAssets | Where-Object RelativePath -ceq $loginAsset
    if (-not $login -or $login.Hash -eq $generatedFallbackHashes[$loginAsset]) {
        if (Test-Path -LiteralPath (Join-Path $recoveredDefault $loginAsset) -PathType Leaf) {
            $stockLogin = Get-AppAssetSources $recoveredDefault -Required @($loginAsset) -Optional @()
            if ($stockLogin.Hash -eq $stockLoginHash) {
                $stockLogin.ReplaceHashes = @($generatedFallbackHashes[$loginAsset])
                $appAssets = @($appAssets | Where-Object RelativePath -cne $loginAsset) + @($stockLogin)
            }
        }
    }
    $missingMenu = @($menuPaths | Where-Object { $_ -cnotin $recoveredPaths })
    if ($missingMenu) {
        $menuAssets = @()
        if ($GameAssetsRoot) {
            $menuAssets = @(Get-AppAssetSources $GameAssetsRoot -Required @() -Optional $missingMenu)
            if (-not $menuAssets -and $missingMenu.Count -eq $menuPaths.Count) {
                throw 'GameAssetsRoot must contain at least one of menu/cycmn_data.lzs and menu/cyhome_data.lzs.'
            }
        } else {
            $dropIn = Join-Path $localState 'data\game-assets'
            if (Test-Path -LiteralPath $dropIn -PathType Container) {
                $menuAssets = @(Get-AppAssetSources $dropIn -Required @() -Optional $missingMenu)
            }
            if (-not $menuAssets -and $TitleAssetsRoot) {
                $menuAssets = @(Get-AppAssetSources $TitleAssetsRoot -Required @() -Optional $missingMenu)
            }
        }
        $appAssets += $menuAssets
    }
    if ($RecoveredAssetsRoot -ne $recoveredDefault -and (Test-Path -LiteralPath $recoveredDefault -PathType Container)) {
        $appAssets = @(Merge-RecoveredAssetSources $appAssets @(Get-RecoveredAssetSources $recoveredDefault))
    }
    if ($RecoveredAssetsRoot) { Write-Host "Recovered app assets ready for import: $($appAssets.Count)." }
}

$previousEnglishRoot = Join-Path $localState 'localization\en'
$previousTranslationRoots = @{}
$englishVersion = 80
$englishRoot = Join-Path $previousEnglishRoot "v$englishVersion"
$offlineCatalogRoot = Join-Path $localState 'localization\offline-catalog\v24'
if (-not $Offline -or $English -or (Test-Path -LiteralPath $offlineLanguageMarker -PathType Leaf)) {
    $englishVersions = @($englishVersion..2 | ForEach-Object { Join-Path $previousEnglishRoot "v$_" } |
        Where-Object { [IO.Directory]::Exists($_) })
    $englishVersions += $previousEnglishRoot
    $builtInAssets = @('built_in/title.lzs', 'built_in/built_in.lzs')
    $requiredEnglish = @('built_in/built_in.lzs', 'message/msg_System.lzs', 'adv/Plot.lzs')
    $originalLanguageHashes = @{
        'adv/adv_1205001.lzs' = 'eea2b4f823807c696376acd707e7ad606f64c008eda86d989ea9da7abc4cc1aa'
        'adv/adv_1205002.lzs' = '5085be413ccd1dde682add28fea31bc1ccdda7a1c5dfcb076eec2f973c5e50f6'
        'adv/adv_1305001.lzs' = 'fbfa14c085fb04f1d880e61beef6fe6149e588b3d7fa7e198a574c190a6d8452'
        'adv/adv_1305002.lzs' = '4f8c9979add42ac943d6ba1ffda455fd56e2e82b66171cee902f93ee518a3bfa'
        'bg_img/bg_img_043.lzs' = '54fdd54662d6445984c7080287c2b1c430497d6c00f60f7e87353750611bd7f2'
        'built_in/title.lzs' = '50f5a170a1b354384f5d3ef156b0d72c4487fa6f2377e63ad5deaf1b450e0b68'
        'built_in/built_in.lzs' = 'c36a4995ede4fb5ba56d3c90b09bad2b752b71de51e2ff63517708624922312a'
        'message/msg_System.lzs' = '05a0e55bae9f2a44da43734b39e999859ed678562bff21f472b499001ef743a0'
        'adv/Plot.lzs' = 'a4c41b0fcdcda3fc4a78920b4aa03d912092a0c28c96cd86fac3c322c887c0b9'
        'adv/adv_common.lzs' = '808fbef5f4b165b735846e701e5b04d7a2f65fd48d2f9e013b7ac7ea3b842fcf'
        'menu/cyquest_data.lzs' = 'c45247d9339855f9434d7d58b8a4c33a0b642bd3020791de3e842e0a558aa00d'
        'menu/cycmn_data.lzs' = 'f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b'
        'menu/cychara_data.lzs' = '2ef42e695d8c15aec889abffe923e59a687d7d4737e4bc5aebbe6cbee4f91fc4'
        'menu/cynew_character_data.lzs' = 'f9341132bbf3aa3e29520a649b662e6db0a82ce62f4dfc7aeee6708d577e9f5f'
        'menu/onechance_data.lzs' = '3efa629834c3910fe094a16c713a3670001718f3c6abf53791a189beaeea7a43'
        'menu/cyhome_data.lzs' = '96fd1745c2634b08cfaf09b5ae13395643fa4d975087c0a64214fa88afca20b0'
        'login/login.lzs' = $stockLoginHash
        'bg/bg06.lzs' = 'f467ee7357c97504c9bd25f1b434472d5fefa484d7adc466e2e528197da34a5c'
        'menu/cyresult_data.lzs' = '12b60458524e4ad25de260ef3e4ef0d314bfa3350a8e6ff62dd4de3d054d442d'
        'menu/cycommu_data.lzs' = '3429c359ed52f3bff4689fd8b39b299d7b6148fa7951fbe69c3bd3d47640b0b3'
        'menu/cygacha_data.lzs' = '0d5697be97847f05bef14c592c88a16d9712e86f7abe3ae18cb85e5e059c057d'
        'menu/contest_data.lzs' = 'c05ed7981b9667b384ee87911c795a19d4c8927c67d484e7a4156f5bc838d410'
        'puzzle/cnpuzzle_data.lzs' = '48d2bf2e4a3783437124176c3fe2d0ad36c11e1ab3af0a164c26295adc8b585f'
        'puzzle/cnpuzzle_shop_data.lzs' = 'edf863eb3a7a1e35e5055c5c5f6c3ad6880044752fb303ebc8294a335f613f0b'
        'puzzle/ckanimation_data.lzs' = 'a282da392fe6554d750fd91eb644576e6a9294aa0d747fa6bb77b394e3febdc1'
        'tutorial/cktutorial_data.lzs' = '232c93ab94b9a187ced526bcac14d1403e450befe6d330f5af303fab2a716708'
    }
    if ($Offline) {
        $originalLanguageHashes['built_in/title.lzs'] = '62c4a3fad434086ddf22ff378d99d001ed7d6540a9267f64eee8682e401316b5'
        $optionalAssets = @(
            'adv/adv_1205001.lzs', 'adv/adv_1205002.lzs', 'adv/adv_1305001.lzs', 'adv/adv_1305002.lzs',
            'bg_img/bg_img_043.lzs',
            'bg/bg06.lzs', 'login/login.lzs', 'menu/cynew_character_data.lzs', 'menu/contest_data.lzs', 'menu/cycommu_data.lzs', 'menu/cygacha_data.lzs',
            'puzzle/ckanimation_data.lzs', 'puzzle/cnpuzzle_shop_data.lzs', 'tutorial/cktutorial_data.lzs'
        )
        $offlineAssets = @($originalLanguageHashes.Keys | Where-Object { $_ -cnotin $builtInAssets -and $_ -cnotin $optionalAssets })
        $appAssets = @(Get-AppAssetSources (Join-Path $localState 'data\recovered-assets') -Required $offlineAssets -Optional $optionalAssets)
        $offlineAssets = $appAssets.RelativePath
        $requiredEnglish = $builtInAssets + @($offlineAssets | Where-Object { $_ -cne 'bg/bg06.lzs' })
    }
    # Look up the small translated subset without streaming the entire
    # recovered asset list through two pipelines for each language file.
    $assetsByPath = [Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
    foreach ($file in $appAssets) { $assetsByPath.Add($file.RelativePath, $file) }
    foreach ($asset in $originalLanguageHashes.Keys) {
        $roots = $englishVersions
        $currentRoot = $englishRoot
        $stockRoot = Join-Path $localState 'localization\stock'
        if ($Offline -and $asset -ceq 'built_in/title.lzs') {
            $roots = @($englishVersions | ForEach-Object { Join-Path $_ 'offline' })
            $currentRoot = Join-Path $englishRoot 'offline'
            $stockRoot = Join-Path $stockRoot 'offline'
        }
        $latestTranslation = $null
        foreach ($languageRoot in $roots) {
            if ([IO.File]::Exists((Join-Path $languageRoot $asset))) {
                $latestTranslation = Get-AppAssetSources $languageRoot -Required @($asset) -Optional @()
                break
            }
        }
        if (-not $English -and -not $latestTranslation) { continue }
        $translated = $latestTranslation -and $languageRoot -eq $currentRoot
        $originalHash = $originalLanguageHashes[$asset]
        $original = $assetsByPath[$asset]
        if ($original -and -not $original.Hash) {
            $original.Hash = (Get-FileHash -LiteralPath $original.Path -Algorithm SHA256).Hash
        }
        if (-not $original -and $asset -cin $builtInAssets) {
            if (Test-Path -LiteralPath (Join-Path $stockRoot $asset) -PathType Leaf) {
                $original = Get-AppAssetSources $stockRoot -Required @($asset) -Optional @()
            }
        }
        if ($asset -cnotin $requiredEnglish -and ($original.Hash -ne $originalHash -or ($English -and -not $translated))) {
            continue
        }
        if (-not $original -or $original.Hash -ne $originalHash -or ($English -and -not $translated) -or
            $originalHash -eq $latestTranslation.Hash) {
            throw "The verified Japanese and generated English archives are required to switch $asset."
        }
        $language = if ($English) { $latestTranslation } else { $original }
        if (-not $Offline -and $asset -ceq 'message/msg_System.lzs') {
            $details = Join-Path $localState 'localization\offer-details\v1'
            $rateDigest = '685e044e75a7b0b5c393a0fddc60635dd16444a60a2c195af79a74fce11e0e7f'
            if ($English -and (Test-Path -LiteralPath (Join-Path $details $asset) -PathType Leaf)) {
                $language = Get-AppAssetSources $details -Required @($asset) -Optional @()
                if ($language.Hash -ne $rateDigest) { throw 'Invalid English drop-rate labels.' }
            }
            $original.ReplaceHashes = @($original.ReplaceHashes) + $rateDigest
        }
        $previousTranslationRoots[$asset] = $roots
        $language.ReplaceHashes = @((@($originalHash) + @($latestTranslation.Hash) + @($original.ReplaceHashes)) |
            Where-Object { $_ -and $_ -ne $language.Hash })
        $language.VerifyExisting = -not $Offline -or $English
        $assetsByPath[$asset] = $language
    }
    $appAssets = @($assetsByPath.Values)
}
if (($Offline -and $FixOfflineTutorial) -or (-not $Offline -and $FixConnectedResults)) {
    $itemShopPath = 'menu/cycmn_data.lzs'
    $itemShopReleases = Join-Path $localState 'localization\connected-item-shop'
    $itemShopVersion = if ($DesktopShop) { 'v3' } else { 'v2' }
    if ($BaseSuit) { $itemShopVersion += '-suit-v2' }
    $itemShopRoot = Join-Path $itemShopReleases $itemShopVersion
    $itemShopEdition = if ($English) { "english-v$englishVersion" } else { 'stock' }
    $itemShop = Get-AppAssetSources (Join-Path $itemShopRoot $itemShopEdition) -Required @($itemShopPath) -Optional @()
    $priorShop = @(
        foreach ($release in 'v1', 'v2', 'v3', 'v2-suit-v2', 'v3-suit-v2') {
            $releaseRoot = Join-Path $itemShopReleases $release
            if (-not (Test-Path -LiteralPath $releaseRoot -PathType Container)) { continue }
            foreach ($editionRoot in (Get-ChildItem -LiteralPath $releaseRoot -Directory)) {
                if ($editionRoot.Name -match '\A(?:english(?:-v[0-9]+)?|stock)\z' -and
                    (Test-Path -LiteralPath (Join-Path $editionRoot.FullName $itemShopPath) -PathType Leaf)) {
                    Get-AppAssetSources $editionRoot.FullName -Required @($itemShopPath) -Optional @()
                }
            }
        }
    )
    $commonMenu = $appAssets | Where-Object RelativePath -ceq $itemShopPath
    $itemShop.ReplaceHashes = @((@($commonMenu.Hash) + @($commonMenu.ReplaceHashes) + @($priorShop.Hash)) |
        Where-Object { $_ -and $_ -ne $itemShop.Hash })
    $itemShop.VerifyExisting = $true
    $appAssets = @($appAssets | Where-Object RelativePath -cne $itemShopPath) + @($itemShop)

    # This is a local material variant. Only swap the two known wardrobe
    # archives. Leave unrelated costumes, stats, card IDs and saves alone.
    $suitCache = Join-Path $localState 'localization\base-suit\v2'
    $suitPath = 'co/co33.lzs'
    if ($BaseSuit -or [IO.File]::Exists("$suitCache\active\$suitPath")) {
        $regular = Get-AppAssetSources "$suitCache\original" -Required @($suitPath) -Optional @()
        $variant = Get-AppAssetSources "$suitCache\active" -Required @($suitPath) -Optional @()
        if ($regular.Hash -ne '37b28bef72815e8eb622706a7a507b1da56b6745bf9feb565e17aea3ee5856dc' -or
            $variant.Hash -ne 'e23d90ebea35bb74f5f509190e6f4ab617c60f43a0ac818c8daffb211c4618c6') {
            throw 'Unexpected clothing archive. The device was left unchanged.'
        }
        $garment = if ($BaseSuit) { $variant } else { $regular }
        $garment.ReplaceHashes = @(if ($BaseSuit) { $regular.Hash } else { $variant.Hash })
        $garment.VerifyExisting = $true
        $appAssets = @($appAssets | Where-Object RelativePath -cne $suitPath) + @($garment)
    }
}
if (-not $Offline -and $FixConnectedResults) {
    $gachaPath = 'menu/cygacha_data.lzs'
    $gachaEdition = if ($English) { "english-v$englishVersion" } else { 'stock' }
    $gachaRoot = Join-Path $localState "localization\connected-gacha-banner\v1\$gachaEdition"
    $originalGacha = $appAssets | Where-Object RelativePath -ceq $gachaPath
    # Keep these verified base/overlay pairs in sync with revival_connected_gacha_banner.py.
    $gachaVariants = @{
        '0d5697be97847f05bef14c592c88a16d9712e86f7abe3ae18cb85e5e059c057d' = '79f1ed1203ff458d08b8557089c17d203ec74615074de97f6a45292ffac03dda'
        '1cb0a54a1c377a0b066026bb8a8a6c5ddc37dcccae8483cbdd97b1b0faf17e2d' = '9fefb7793e655098c4b2c2a398f25530ede13fb9085b34a11eaf24f58c4fb80c'
        '5bf56c904b8d5c158025c5d57bc5f310eaf610325d95c23a0caef8f0488fa906' = 'c022c32d6db1cfb6bdace8747ae57a767eaf2280dcf28de7245a34601aa4ae86'
        '83fe217002849b1b79c0623df7b5d410eed7e002f84091322c999fcbf6645d26' = '58cc0ba8365e3dd941faa86d0f73712f9cfd746b4d0a20d459e1ee294a1a1593'
    }
    if ($originalGacha -and $gachaVariants.ContainsKey($originalGacha.Hash) -and
        (Test-Path -LiteralPath (Join-Path $gachaRoot $gachaPath) -PathType Leaf)) {
        $expectedGacha = $gachaVariants[$originalGacha.Hash]
        $gachaBanner = Get-AppAssetSources $gachaRoot -Required @($gachaPath) -Optional @()
        if ($gachaBanner.Hash -ne $expectedGacha) { throw 'Unexpected connected Gacha banner archive.' }
        $gachaBanner.ReplaceHashes = @((@($gachaVariants.Values) + @($gachaVariants.Keys) + @($originalGacha.ReplaceHashes)) |
            Where-Object { $_ -and $_ -ne $gachaBanner.Hash })
        $gachaBanner.VerifyExisting = $true
        $appAssets = @($appAssets | Where-Object RelativePath -cne $gachaPath) + @($gachaBanner)
    }
}
Set-EnglishMenuAssets $appAssets
if ($Offline -and $English) {
    $masterIds = @(1, 2, 4, 6, 7, 8, 9, 10, 12, 14, 18, 24, 28, 29, 30, 34)
    $masterPaths = @($masterIds | ForEach-Object { 'english-master-v19/{0:D2}.bin' -f $_ })
    $catalogAssets = @(Get-AppAssetSources (Join-Path $offlineCatalogRoot 'english') -Required $masterPaths -Optional @())
    foreach ($asset in $catalogAssets) {
        $asset.ReplaceHashes = @($asset.Hash)
        $asset.VerifyExisting = $true
    }
    $appAssets += $catalogAssets
}
if ($Offline -and $English -and $FixOfflineTutorial) {
    $previewRoot = Join-Path $localState 'localization\offline-quest-previews\v2'
    $priorPreviewRoot = Join-Path $localState 'localization\offline-quest-previews\v1'
    $previewPaths = @(Get-ChildItem -LiteralPath (Join-Path $previewRoot 'quest-previews-v1') -File |
        Where-Object Name -CMatch '\Aquest_[1-6]_[0-9]{3}\.png\z' |
        ForEach-Object { "quest-previews-v1/$($_.Name)" })
    if (-not $previewPaths) { throw 'Could not find the generated offline quest previews.' }
    $previewAssets = @(Get-AppAssetSources $previewRoot -Required $previewPaths -Optional @())
    foreach ($asset in $previewAssets) {
        $previousTranslationRoots[$asset.RelativePath] = @($priorPreviewRoot)
        $asset.ReplaceHashes = @($asset.Hash)
        $asset.VerifyExisting = $true
    }
    $appAssets += $previewAssets
}

if (-not $Offline) {
    if (-not $CaPath) {
        $defaultCa = Join-Path $localState 'server\ca.pem'
        if ((Test-Path -LiteralPath $defaultCa -PathType Leaf) -or -not $NoLaunch) { $CaPath = $defaultCa }
    }
    if ($CaPath -and -not (Test-Path -LiteralPath $CaPath -PathType Leaf)) { throw "Local server CA missing: $CaPath" }
    if (-not $NoLaunch -and -not (Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort $HostPort -ErrorAction SilentlyContinue)) {
        throw "A managed HTTPS listener is required on 127.0.0.1:$HostPort before launching the game."
    }
}

$emulatorLauncher = $null
if (-not $running) {
    if (Get-NetTCPConnection -State Listen -LocalPort @($EmulatorPort, ($EmulatorPort + 1)) -ErrorAction SilentlyContinue) {
        throw "Emulator ports $EmulatorPort and $($EmulatorPort + 1) must be free for the isolated AVD."
    }
    if ($BrowserControlPort -and (Get-NetTCPConnection -State Listen -LocalPort $BrowserControlPort -ErrorAction SilentlyContinue)) {
        throw "The window control port $BrowserControlPort is already in use."
    }

    $imageFiles = @('source.properties', 'ramdisk.img', 'system.img', 'userdata.img')
    if ($Offline) { $imageFiles += @('kernel-ranchu-64', 'vendor.img') }
    else { $imageFiles += 'kernel-ranchu' }
    if ($imageFiles | Where-Object { -not (Test-Path -LiteralPath (Join-Path $imageDirectory $_) -PathType Leaf) }) {
        $hasher = [Security.Cryptography.SHA256]::Create()
        try {
            $imageKey = [BitConverter]::ToString($hasher.ComputeHash($utf8.GetBytes($imageDirectory.ToLowerInvariant())))
        } finally {
            $hasher.Dispose()
        }
        $imageMutex = [Threading.Mutex]::new($false, "Local\GravureImage-$imageKey")
        $ownsImageMutex = $false
        try {
            try { $ownsImageMutex = $imageMutex.WaitOne([TimeSpan]::FromMinutes(4)) }
            catch [Threading.AbandonedMutexException] { $ownsImageMutex = $true }
            if (-not $ownsImageMutex) { throw 'The shared Android system image is still being prepared.' }
            if ($imageFiles | Where-Object { -not (Test-Path -LiteralPath (Join-Path $imageDirectory $_) -PathType Leaf) }) {
                $archiveName = "x86-$($apiLevel)_r$imageRevision.zip"
                $archive = if ($portable) { Join-Path $portableRuntime "images\$archiveName" }
                    else { Join-Path $imageCache $archiveName }
                $archiveHash = if ($Offline) { 'CE03C42D80C0FC6DC47F6455DBEE7AA275D02780' } else { 'F6C3E3DD7BD951454795AA75C3A145FD05AC25BB' }
                $null = New-Item -ItemType Directory -Path $imageCache -Force
                if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
                    if ($portable) { throw "The Gravure bundle is missing the Android image: $archive" }
                    Write-Host "Downloading the official Android x86 image for API $apiLevel..."
                    $download = "$archive.download"
                    & curl.exe --fail --location --retry 2 --output $download "https://dl.google.com/android/repository/sys-img/android/$archiveName"
                    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -Algorithm SHA1 -LiteralPath $download).Hash -ne $archiveHash) {
                        throw 'The Android system image download failed verification.'
                    }
                    Move-Item -LiteralPath $download -Destination $archive
                }
                if ((Get-FileHash -Algorithm SHA1 -LiteralPath $archive).Hash -ne $archiveHash) {
                    throw "The cached Android archive failed verification: $archive"
                }
                $imageParent = Split-Path -Parent $imageDirectory
                $null = New-Item -ItemType Directory -Path $imageParent -Force
                & tar.exe -xf $archive -C $imageParent
                if ($LASTEXITCODE -ne 0) { throw 'Unable to extract the Android system image.' }
            }
        } finally {
            if ($ownsImageMutex) { $imageMutex.ReleaseMutex() }
            $imageMutex.Dispose()
        }
    }

    $avdData = Join-Path $avdHome "$avdName.avd"
    $androidUser = Join-Path $state '.android'
    $avdConfig = Join-Path $avdData 'config.ini'
    $hasAvdConfig = Test-Path -LiteralPath $avdConfig
    if ($hasAvdConfig) {
        # The emulator rewrites this INI with spaces around '=' when it shuts down.
        $configuredImages = @(Get-Content -LiteralPath $avdConfig | ForEach-Object {
            if ($_ -match '^\s*image\.sysdir\.1\s*=\s*(.*?)\s*$') { $Matches[1] }
        })
        if ($configuredImages.Count -ne 1 -or
            $configuredImages[0].Replace('/', '\').TrimEnd('\') -ne $imageDirectory.TrimEnd('\')) {
            throw "Refusing to overwrite an unrelated AVD definition: $avdConfig"
        }
    }
    $null = New-Item -ItemType Directory -Path $androidUser, $avdData -Force
    [IO.File]::WriteAllLines((Join-Path $avdHome "$avdName.ini"), @(
        'avd.ini.encoding=UTF-8', "path=$avdData", "path.rel=avd/$avdName.avd", "target=android-$apiLevel"
    ), $utf8)
    if (-not $hasAvdConfig) {
        $avdDisplayName = if ($Offline) { 'Gravure Revival Offline' } elseif ($LocalPlayerTwo) { 'Gravure Player 2' } else { 'Gravure Local' }
        $dataPartitionSize = if ($Offline) { 4GB } else { 1GB }
        # A portable offline save carries the disk, never another PC's AVD config.
        if ($Offline) {
            $restoredDisk = [IO.FileInfo]::new((Join-Path $avdData 'userdata-qemu.img'))
            if ($restoredDisk.Exists -and $restoredDisk.Length -in @(4GB, 6GB, 8GB)) {
                $dataPartitionSize = $restoredDisk.Length
            }
        }
        [IO.File]::WriteAllLines($avdConfig, @(
            "AvdId=$avdName", "avd.ini.displayname=$avdDisplayName", 'avd.ini.encoding=UTF-8', 'abi.type=x86',
            "disk.dataPartition.size=$dataPartitionSize", 'hw.cpu.arch=x86', 'hw.cpu.ncore=2', 'hw.ramSize=1536',
            'hw.gpu.enabled=yes', 'hw.gpu.mode=swiftshader_indirect', 'hw.keyboard=yes',
            'hw.lcd.width=540', 'hw.lcd.height=960', 'hw.lcd.density=240', "image.sysdir.1=$imageDirectory",
            'tag.display=Default', 'tag.id=default'
        ), $utf8)
    }

    # Keep tablet layout and touch coordinates proportional on both renderers.
    # Apply only on a stopped, managed AVD after verifying its sysdir above.
    $fullHD = $GraphicsMode -eq 'FullHD'
    $accelerate = $fullHD -or $GraphicsMode -eq 'Hardware'
    if ($GraphicsMode -eq 'Auto' -and $BrowserControlPort -and $env:SESSIONNAME -notlike 'RDP-*') {
        $devices = @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue |
            Where-Object { $_.CurrentHorizontalResolution -and $_.Name -match 'NVIDIA|Radeon|Intel.*(Iris|Arc)' })
        $accelerate = $devices.Count -gt 0
    }
    $renderer = if ($accelerate) { 'host' } else { 'swiftshader_indirect' }
    $cpuCount = if ([Environment]::ProcessorCount -ge 8) { 4 } else { 2 }
    $hardware = [ordered]@{
        'hw.gpu.mode' = $renderer
        'hw.cpu.ncore' = $cpuCount
        'hw.ramSize' = if ($accelerate) { 2048 } else { 1536 }
        'hw.lcd.width' = if ($fullHD) { 1080 } elseif ($accelerate) { 720 } else { 540 }
        'hw.lcd.height' = if ($fullHD) { 1920 } elseif ($accelerate) { 1280 } else { 960 }
        'hw.lcd.density' = if ($fullHD) { 480 } elseif ($accelerate) { 320 } else { 240 }
    }
    $config = Get-Item -LiteralPath $avdConfig
    if ($config.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refusing a redirected AVD config.' }
    $unchanged = @([IO.File]::ReadAllLines($avdConfig) | Where-Object { -not $hardware.Contains(($_ -split '=', 2)[0].Trim()) })
    $graphics = @($hardware.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" })
    [IO.File]::WriteAllLines($avdConfig, [string[]]($unchanged + $graphics), $utf8)
    Write-Host "Android graphics $renderer, $($hardware['hw.lcd.width']) x $($hardware['hw.lcd.height']), $cpuCount cores."
    $emulatorTemp = [IO.Directory]::CreateDirectory((Join-Path $state 'temp')).FullName
    $childEnvironment = @{
        TEMP = $emulatorTemp
        TMP = $emulatorTemp
        ANDROID_HOME = $sdk
        ANDROID_SDK_ROOT = $sdk
        ANDROID_AVD_HOME = $avdHome
        ANDROID_USER_HOME = $androidUser
        ANDROID_EMULATOR_HOME = $androidUser
    }
    if ($BrowserControlPort) {
        # Keep Android audio capture active without opening a native Windows output stream.
        $childEnvironment.QEMU_AUDIO_DRV = 'none'
    }
    $savedEnvironment = @{}
    try {
        foreach ($key in $childEnvironment.Keys) {
            $savedEnvironment[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
            [Environment]::SetEnvironmentVariable($key, $childEnvironment[$key], 'Process')
        }
        $emulatorArguments = @('-avd', $avdName, '-port', $EmulatorPort, '-no-snapshot',
            '-no-boot-anim', '-gpu', $renderer, '-network-user-mode-options',
            'restrict=on', '-sysdir', ('"{0}"' -f $imageDirectory))
        if ($BrowserControlPort) {
            $emulatorArguments += @('-grpc', $BrowserControlPort, '-grpc-use-token')
        } else {
            $emulatorArguments += '-no-audio'
        }
        if (-not $Offline) { $emulatorArguments += @('-writable-system', '-timezone', 'Etc/UTC') }
        $windowOptions = @{}
        if ($Headless) {
            $emulatorArguments += '-no-window'
            $windowOptions.WindowStyle = 'Hidden'
        }
        $emulatorLauncher = Start-Process -FilePath $emulator -ArgumentList $emulatorArguments @windowOptions -PassThru `
            -RedirectStandardOutput (Join-Path $state 'emulator.stdout.log') `
            -RedirectStandardError (Join-Path $state 'emulator.stderr.log')
    } finally {
        foreach ($key in $savedEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($key, $savedEnvironment[$key], 'Process')
        }
    }
    Write-Host "Waiting for the isolated AVD at $serial..."
} elseif ([bool]($running.CommandLine -match '(?:^|\s)-no-window(?:\s|$)') -ne $Headless.IsPresent) {
    throw "The managed AVD is running in a different window mode. Use -Stop and then start it again."
} elseif ($BrowserControlPort -or $running.CommandLine -match '(?:^|\s)-grpc-use-token(?:\s|$)') {
    throw 'Stop the previous managed Android session before switching its browser control.'
}

$deadline = [DateTime]::UtcNow.AddMinutes(3)
$missingProcessSince = $null
$booted = $false
try {
    do {
        # The launcher can exit after passing control to the actual QEMU process.
        $launcherExited = $emulatorLauncher -and $emulatorLauncher.HasExited
        $attachedProcessExited = $running -and -not (Get-Process -Id $running.ProcessId -ErrorAction SilentlyContinue)
        if (($launcherExited -or $attachedProcessExited) -and -not (Get-ManagedEmulator)) {
            if ($null -eq $missingProcessSince) { $missingProcessSince = [DateTime]::UtcNow }
            if ([DateTime]::UtcNow -ge $missingProcessSince.AddSeconds(5)) { Throw-EmulatorStartupExit }
        } else {
            $missingProcessSince = $null
        }
        try {
            $ready = (Invoke-TimedAdb 'devices' 2500) -match "(?m)^$serial[ \t]+device[ \t\r]*$"
            $booted = $ready -and ((Invoke-TimedAdb 'shell getprop sys.boot_completed' 2500).Trim() -eq '1')
        } catch {
            Write-Verbose $_.Exception.Message
        }
        if ($booted) { break }
        Start-Sleep -Seconds 1
    } while ([DateTime]::UtcNow -lt $deadline)
} finally {
    if ($emulatorLauncher) { $emulatorLauncher.Dispose() }
}
if (-not $booted) { throw "The isolated AVD did not boot. See the emulator logs in $state." }
Start-ManagedAdbRoot
if ($BrowserControlPort) {
    $showKeyboard = if ($HideAndroidKeyboard) { '0' } else { '1' }
    if ((Invoke-DeviceAdb shell settings get secure show_ime_with_hard_keyboard) -notcontains $showKeyboard) {
        Invoke-DeviceAdb shell settings put secure show_ime_with_hard_keyboard $showKeyboard
    }
}
Invoke-DeviceAdb shell 'svc wifi disable; svc data disable; settings put global airplane_mode_on 1; am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true'
$networkDeadline = [DateTime]::UtcNow.AddSeconds(15)
do {
    $offlineNetwork = (Invoke-DeviceAdb shell settings get global airplane_mode_on) -contains '1' -and
        (Invoke-DeviceAdb shell dumpsys connectivity) -match 'Active default network: none'
    if (-not $offlineNetwork) { Start-Sleep -Milliseconds 400 }
} while (-not $offlineNetwork -and [DateTime]::UtcNow -lt $networkDeadline)
if (-not $offlineNetwork) {
    throw 'The AVD still has an active default network.'
}
if ($Offline) {
    if (Invoke-DeviceAdb reverse --list | Where-Object { $_.Trim() }) {
        throw 'The offline AVD has an active ADB reverse route.'
    }
} else {
    # The game interprets server timestamps as local time. Use UTC in the managed connected guest.
    if ((Invoke-DeviceAdb shell date '+%z') -notcontains '+0000') {
        Invoke-DeviceAdb shell setprop persist.sys.timezone Etc/UTC
    }
    if ((Invoke-DeviceAdb shell date '+%z') -notcontains '+0000') { throw 'The connected AVD could not apply UTC.' }
    Invoke-DeviceAdb remount
    $hostsFile = Join-Path $state 'probe-hosts'
    $loopbackHosts = '127.0.0.1 localhost toloveru-darkness-sg.com application.toloveru-darkness-sg.com'
    [IO.File]::WriteAllText($hostsFile, "$loopbackHosts`n::1 ip6-localhost`n", $utf8)
    Invoke-DeviceAdb push $hostsFile /system/etc/hosts
    Invoke-DeviceAdb shell 'chmod 644 /system/etc/hosts && restorecon /system/etc/hosts'
    if (-not ((Invoke-DeviceAdb shell cat /system/etc/hosts) -contains $loopbackHosts)) { throw 'Guest hosts verification failed.' }

    if ($CaPath) {
        $pem = Get-Content -LiteralPath $CaPath -Raw
        if ($pem -notmatch '^\s*-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+)-----END CERTIFICATE-----\s*$') { throw 'Provide one PEM CA certificate.' }
        $certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::new([Convert]::FromBase64String($Matches[1]))
        $md5 = [Security.Cryptography.MD5]::Create()
        try {
            # Android 6 indexes trust anchors using OpenSSL's subject_hash_old convention.
            $hash = [BitConverter]::ToUInt32($md5.ComputeHash($certificate.SubjectName.RawData), 0).ToString('x8')
        } finally {
            $md5.Dispose()
            $certificate.Dispose()
        }
        $readback = Join-Path $state 'guest-ca.pem'
        $localHash = (Get-FileHash -LiteralPath $CaPath).Hash
        for ($index = 0; $index -lt 10; $index++) {
            $guestCa = "/system/etc/security/cacerts/$hash.$index"
            if (-not ((Invoke-DeviceAdb shell "if [ -f $guestCa ]; then echo present; fi") -contains 'present')) { break }
            Invoke-DeviceAdb pull $guestCa $readback
            if ((Get-FileHash -LiteralPath $readback).Hash -eq $localHash) { break }
        }
        if ($index -eq 10) { throw 'No free guest CA slot for this certificate.' }
        Invoke-DeviceAdb push (Resolve-Path -LiteralPath $CaPath).ProviderPath $guestCa
        Invoke-DeviceAdb shell "chmod 644 $guestCa && restorecon $guestCa"
        Invoke-DeviceAdb pull $guestCa $readback
        if ((Get-FileHash -LiteralPath $readback).Hash -ne $localHash) { throw 'Guest CA verification failed.' }
    }

    Invoke-DeviceAdb reverse tcp:443 "tcp:$HostPort"
    if (-not ((Invoke-DeviceAdb reverse --list) -match "\stcp:443\s+tcp:$HostPort(?:\s|$)")) { throw 'ADB reverse verification failed.' }
}
$stagedName = if ($Offline) { 'revival.apk' } else { 'gravure.apk' }
$stagedApk = Join-Path $state $stagedName
$assetLock = [Threading.Mutex]::new($false, "Local\GravureLocal-AppAssets-$EmulatorPort")
$ownsAssetLock = $false
try {
    try { $ownsAssetLock = $assetLock.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $ownsAssetLock = $true }
    if (-not $ownsAssetLock) { throw 'Another launch is installing game files into this device.' }
    Install-ManagedGameApk $stagedApk
    $setPauseLanguage = $FixOfflineTutorial -or $FixConnectedResults -or $English -or (Test-Path -LiteralPath $nativeLanguageMarker -PathType Leaf)
    $setCatalogLanguage = $Offline -and ($ReuseOfflineCatalog -or $English -or (Test-Path -LiteralPath $offlineCatalogMarker -PathType Leaf))
    if ($appAssets -or $setPauseLanguage -or $setCatalogLanguage -or $FixConnectedRegistrationDate -or -not $NoLaunch) {
        Invoke-DeviceAdb shell am force-stop $package
        # A previous desktop bridge may have been interrupted. A direct or
        # browser launch must never inherit its menu marker or a pending reply.
        Invoke-DeviceAdb shell "rm -f /data/data/$package/files/workshop-window /data/data/$package/files/workshop-shop.bin"
    }
    if ($appAssets) {
        if ($Offline -and $English) {
            # Keep track of a partial install so a Japanese launch can restore stock archives.
            [IO.File]::WriteAllText($offlineLanguageMarker, (Split-Path -Leaf $englishRoot), $utf8)
        }
        Copy-AppAssets $appAssets
        if ($Offline -and -not $English) { [IO.File]::Delete($offlineLanguageMarker) }
    }
    if ($setPauseLanguage) { Set-PauseTextLanguage }
    if ($setCatalogLanguage) { Set-OfflineCatalogLanguage }
    $applyOfflineSave = $Offline -and $ProgressPython -and $FixOfflineTutorial -and -not $NoLaunch
    # Deliver configured gifts before the normal progress import. The ledger
    # lives in the same profile as the balances, so reopening Club cannot double it.
    if ($applyOfflineSave -and (Test-Path -LiteralPath (Join-Path $state 'club-activities.json') -PathType Leaf)) {
        $login = & $ProgressPython -B (Join-Path $PSScriptRoot 'offline_profile.py') login --directory $state --revival-apk $ApkPath
        if ($LASTEXITCODE -eq 0 -and $login) {
            $delivery = $login | ConvertFrom-Json
            if ($delivery.PSObject.Properties['error']) { Write-Warning "Offline gifts pending. Check Player Club." }
        }
    }
    $hasOfflineProfile = $applyOfflineSave -and (Test-Path -LiteralPath (Join-Path $state 'profile-settings.json') -PathType Leaf)
    $offlineClubProfile = Join-Path $localState 'controller\offline-club.json'
    $hasOfflineName = $applyOfflineSave -and (Test-Path -LiteralPath $offlineClubProfile -PathType Leaf)
    if ($SkipTutorial -or $SkipGameplay -or $UnlockQuests -or $hasOfflineProfile -or $hasOfflineName) {
        $progressArgs = @('-B', (Join-Path $PSScriptRoot 'offline_progress.py'),
            '--adb', $adb, '--serial', $serial, '--revival-apk', $ApkPath)
        if ($hasOfflineProfile) { $progressArgs += @('--profile-dir', $state) }
        if ($hasOfflineName) { $progressArgs += @('--club-profile', $offlineClubProfile) }
        if ($SkipTutorial) { $progressArgs += '--skip-tutorial' }
        if ($SkipGameplay) { $progressArgs += '--skip-gameplay' }
        if ($UnlockQuests) { $progressArgs += '--unlock-quests' }
        & $ProgressPython @progressArgs
        if ($LASTEXITCODE -ne 0) { throw 'Could not apply the Offline progress settings.' }
    }
    if ($FixConnectedRegistrationDate) {
        $version = if ($English) { 'v14' } else { 'v13' }
        $registrationLibrary = Join-Path $localState "localization\connected-registration-date\$version"
        $stockRegistration = 'ebcfbcec91b8c91d3b8e72554acf7506b5938cf088577cb43b83b1b620896132'
        $fixedRegistration = '84ab342832d4eb743f61f82a913726f736780f8cb248573cef290cd131929303'
        $englishRegistration = '594b1e3391e96e33e2db9cd989e9167d7334ee48b55659bcdd0704fdb270c361'
        $fixedNoticeLinks = '7f1634fac30ecffe3b7c95f105307c926bacc8fa5cf34bdeeff2ef769dcc0850'
        $englishNoticeLinks = '9a45d6930d0b9ade40bda6bab37d535457c4d5d083fc08c460d20a3325669a5e'
        $quietStartup = 'dfbc93ec50007bdf2656ed41afde1b93c9bb2306808b23f630593cddb2a1b353'
        $englishQuietStartup = 'ef57daf4c88d0c0020eae31b5a42b91632b035e6afd54ec28a8e400e47874a78'
        $shopErrors = '1eae4487e15fdd0ff8ea1118b630cb20507c8cb96d04e09faf4f93a7f942f140'
        $englishShopErrors = 'a0e78e479ce21007878bb51e8dc8f46978b353148f4b0f779b5248a8a560ffa8'
        $masterCache = '89851221c91429c2e67f7b5e8e716ed078a365e5baa5ad053063e1ecd989373f'
        $englishMasterCache = '73b0401fcef7eb4dad4b0ede137da85dcb8b12f9733e05a52d4c7468e2335d55'
        $registrationHash = if ($English) { $englishMasterCache } else { $masterCache }
        $knownRegistrationHashes = @($stockRegistration, $fixedRegistration, $englishRegistration, $fixedNoticeLinks,
            $englishNoticeLinks, $quietStartup, $englishQuietStartup, $shopErrors, $englishShopErrors, $masterCache, $englishMasterCache,
            '0577eca49f46470f6f47152b1e5215a4cccf0f8e723aba5e5ee8883d212b0642', # v9
            'c0bcaaff1b0eee669c4797cf395e1406748a1ad6a2cea7cff6ad08a911585443', # v10
            '71c4bce3cbcfa3cf4b1a449a3b0147556b4282dbc40131b5bc24e0fc892fbedd', # v5
            '5624bc2652b16b4677ed6fbed6aec43290659207adc0a086ccf87a6b64a50092') # v6
        Set-ManagedLanguageLibrary 'libktsys.so' $registrationLibrary $registrationHash $knownRegistrationHashes `
            -InstalledMessage 'Applied the connected registration date fix and Item Shop notices.'
    }
} catch {
    if (-not (Get-ManagedEmulator)) {
        [Console]::Error.WriteLine('GRAVURE_ANDROID_START=exited')
    }
    throw
} finally {
    if ($ownsAssetLock) { $assetLock.ReleaseMutex() }
    $assetLock.Dispose()
}
if (-not $NoLaunch) {
    $activity = if ($Offline) { 'lib.smart.frame.game.OfflineBootstrapActivity' } else { '.MainActivity' }
    if (-not $Offline) {
        $missingMenu = foreach ($relative in $menuPaths) {
            $guestPath = "/data/data/$package/dl/res/assets/$relative"
            if ((Invoke-DeviceAdb shell "if [ -f $guestPath ]; then echo present; fi") -notcontains 'present') { $relative }
        }
        if ($missingMenu) { Write-Host "Original menu files still needed after sign-in: $($missingMenu -join ', ')." }
    }
    $launchOutput = @(Invoke-DeviceAdb shell am start -W -n "$package/$activity")
    $launchOutput | Write-Host
    if ($launchOutput -notcontains 'Status: ok') { throw 'Android did not start the game activity.' }
}
Write-Host "Managed Android device ready at $serial. ADB: $adb"
Write-Host "AVD state and logs: $state"
