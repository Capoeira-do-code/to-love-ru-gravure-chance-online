# No adb.exe, device, game or network access. Load only the startup functions.
$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot '..\tools\start_local_android.ps1'
$errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($file, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
$ast.FindAll({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -in 'Start-ManagedAdbRoot', 'Invoke-AppAssetPathChecks', 'Get-ArchiveIdentities', 'Copy-AppAssets'
}, $false) | ForEach-Object { . ([scriptblock]::Create($_.Extent.Text)) }

$serial = 'emulator-5566'
$EmulatorPort = 5566
$avdName = 'GravureRevivalOffline28'
$consoleName = $avdName
$calls = [Collections.Generic.List[string]]::new()
$phase = 'shell'
function Get-ManagedEmulator { [PSCustomObject]@{ProcessId = 24} }
function Get-NetTCPConnection($State, $LocalAddress, $LocalPort, $OwningProcess, $ErrorAction) {
    if ($OwningProcess -ne 24 -or $LocalPort -ne 5567 -or $LocalAddress -ne '127.0.0.1') { throw 'Wrong AVD.' }
    return $true
}
function Start-Sleep($Milliseconds) {}
function Invoke-TimedAdb($Command, $TimeoutMilliseconds) {
    $calls.Add($Command)
    switch ($Command) {
        'emu avd name' { return "$consoleName`r`nOK" }
        'shell id -u' {
            if ($phase -eq 'dropped') { throw 'device not found' }
            if ($phase -eq 'root') { return '0' }
            return '2000'
        }
        'root' {
            $script:phase = 'dropped'
            throw 'timeout expired while waiting for device'
        }
        'connect emu:5566,5567' { $script:phase = 'root'; return 'Connected' }
        default { throw "Unexpected ADB command $Command" }
    }
}
Start-ManagedAdbRoot
if ($phase -ne 'root' -or ($calls -join '|') -cne
    'emu avd name|shell id -u|root|emu avd name|shell id -u|connect emu:5566,5567|emu avd name|shell id -u') {
    throw 'The launcher failed to recover the serial and verify root.'
}
$calls.Clear()
Start-ManagedAdbRoot
if (($calls -join '|') -cne 'emu avd name|shell id -u') { throw 'Restarted an already-root daemon.' }
$consoleName = 'Unrelated'
try { Start-ManagedAdbRoot; throw 'Accepted another AVD.' }
catch { if ($_.Exception.Message -notmatch 'not the managed isolated AVD') { throw } }

function Invoke-DeviceAdb([switch]$RetryClosed) { $probeResult }
$probeResult = @(('a' * 64), 'missing')
$probeArgs = @{
    Paths = @('adv/Plot.lzs', 'menu/test.lzs')
    Command = 'for p in {paths}'
    AllowedStates = @('exists', 'missing')
    ErrorPrefix = 'Invalid guest file '
    AllowHashes = $true
}
$result = @(Invoke-AppAssetPathChecks @probeArgs)
if ($result.Count -ne 2 -or $result[0] -ne ('a' * 64) -or $result[1] -ne 'missing') { throw 'Invalid batch.' }
$probeResult = @('unexpected', 'missing')
try { Invoke-AppAssetPathChecks @probeArgs; throw 'Ignored invalid guest path.' }
catch { if ($_.Exception.Message -ne 'Invalid guest file adv/Plot.lzs') { throw } }

# An unchanged API 23 archive must not cross ADB again. An in-place edit
# with the same size, inode and mtime must invalidate the receipt via ctime.
$source = [pscustomobject]@{
    RelativePath = 'menu/test.lzs'
    Hash = 'A' * 64
    ReplaceHashes = @('B' * 64)
    VerifyExisting = $true
}
$stamp = 'fd20h:58082:128:2026-12-01 17:04:30.000000000:2026-12-01 17:09:58.881000000'
$package = 'example.test'
$state = $PSScriptRoot
$previousTranslationRoots = @{}
$Offline = $false
$pulls = 0
$cache = @()
$actual = 'A' * 64
function Invoke-DeviceAdb([switch]$RetryClosed) {
    $arg = $args -join ' '
    switch -Wildcard ($arg) {
        '*dumpsys package*' { '  userId=1' }
        'shell if *' { 'ready' }
        '*mkdir*' { 'ready'; 'ready'; 'ready'; 'ready' }
        '*echo exists*' { 'exists' }
        '*stat -c*' { $stamp }
        'pull *' { $script:pulls++ }
        '*restorecon*' { 'restored' }
        default { throw "Unexpected test command $arg" }
    }
}
function Get-MenuImportAttributes { return }
function New-DeviceReadbackPath { Join-Path $env:TEMP ([guid]::NewGuid().ToString()) }
function Get-FileHash { [pscustomobject]@{ Hash = $actual } }
function Save-ArchiveReceipts($Receipt, $Records) { $script:cache = @($Records) }
Copy-AppAssets @($source)
if ($pulls -ne 1 -or $cache.Count -ne 1) { throw 'No archive receipt.' }
$temporary = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$state = [IO.Directory]::CreateDirectory($temporary).FullName
$receipt = Join-Path $state '.verified-archives.txt'
try {
    [IO.File]::WriteAllLines($receipt, [string[]]$cache)
    function Get-MenuImportAttributes { [IO.FileAttributes]::Normal }
    Copy-AppAssets @($source)
    if ($pulls -ne 1) { throw 'Read an unchanged verified archive.' }
    $stamp = $stamp.Replace('.881000000', '.882000000')
    $actual = 'C' * 64
    try { Copy-AppAssets @($source); throw 'Accepted modified archive.' }
    catch { if ($_.Exception.Message -notmatch 'Unexpected existing language archive') { throw } }
    if ($pulls -ne 2) { throw 'Failed to re-check changed archive.' }
} finally {
    [IO.File]::Delete($receipt)
    [IO.Directory]::Delete($temporary)
}

# The account-link digest belongs exclusively to a normal connected client.
# Rejection must happen before resolving state. The repository itself cannot
# be a state directory, even if a future regression lets these flags through.
$launcher = Join-Path $PSScriptRoot '..\Start-Local.ps1'
foreach ($options in @(@{Offline=$true}, @{StopClient=$true}, @{ClientOnly=$true; GuestSlot=('a' * 32)})) {
    try { & $launcher @options -StateRoot $PSScriptRoot -LauncherBinding ('a' * 64); throw 'Accepted binding in the wrong mode.' }
    catch { if ($_.Exception.Message -notmatch '^LauncherBinding requires') { throw } }
}
foreach ($digest in @(('a' * 63), ('B' * 64), ('0' * 64 + ' --admin'))) {
    try { & $launcher -ClientOnly -StateRoot $PSScriptRoot -LauncherBinding $digest; throw 'Accepted an invalid binding.' }
    catch [System.Management.Automation.ParameterBindingException] {}
}

# The option cannot be forwarded to the connected client at either boundary.
foreach ($scriptPath in $launcher, $file) {
    $options = if ($scriptPath -eq $launcher) { @{ClientOnly=$true} } else { @{} }
    try { & $scriptPath @options -StateRoot $PSScriptRoot -OfflineFreeShotCamera -Headless; throw 'Accepted online rotation.' }
    catch { if ($_.Exception.Message -notmatch '^OfflineFreeShotCamera requires') { throw } }
    try { & $scriptPath @options -StateRoot $PSScriptRoot -OfflinePanShotCamera -Headless; throw 'Accepted online pan.' }
    catch { if ($_.Exception.Message -notmatch '^OfflinePanShotCamera requires') { throw } }
}
$selector = $ast.Find({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Set-PauseTextLanguage'
}, $false)
. ([scriptblock]::Create($selector.Extent.Text))
$localState = $PSScriptRoot
$englishRoot = Join-Path $localState 'localization\en\v80'
function Set-ManagedLanguageLibrary($Name, $LibraryRoot, $TargetHash, $KnownHashes) {
    if ($Name -ne 'libspsys.so' -or $TargetHash -notin $KnownHashes) { throw 'Unknown target library.' }
    if ($OfflineFreeShotCamera -ne $LibraryRoot.Contains('shot-rotation-v1')) { throw 'Wrong camera release.' }
    if ($OfflinePanShotCamera -ne $LibraryRoot.Contains('shot-pan-v1')) { throw 'Wrong free camera release.' }
    [PSCustomObject]@{Hash=$TargetHash; Known=$KnownHashes}
}
$cameraHashes = @()
foreach ($English in $false, $true) {
    foreach ($AnimateHomeCharacter in $false, $true) {
        $Offline = $FixOfflineTutorial = $true
        $FixConnectedResults = $false
        foreach ($IncludeTrainingEvents in $false, $true) {
            $OfflinePanShotCamera = $false
            $OfflineFreeShotCamera = $true
            $enabled = Set-PauseTextLanguage
            $OfflineFreeShotCamera = $false
            $OfflinePanShotCamera = $true
            $pan = Set-PauseTextLanguage
            $OfflinePanShotCamera = $false
            $disabled = Set-PauseTextLanguage
            if ($enabled.Hash -eq $disabled.Hash -or $enabled.Hash -notin $disabled.Known -or
                $disabled.Hash -notin $enabled.Known) { throw 'Irreversible rotation option.' }
            if ($pan.Hash -eq $disabled.Hash -or $pan.Hash -notin $disabled.Known -or
                $pan.Hash -notin $enabled.Known -or $enabled.Hash -notin $pan.Known -or
                $disabled.Hash -notin $pan.Known) { throw 'Irreversible free camera option.' }
            $cameraHashes += $enabled.Hash, $pan.Hash
        }
        $Offline = $FixOfflineTutorial = $IncludeTrainingEvents = $false
        $FixConnectedResults = $true
        $connected = Set-PauseTextLanguage
        if ($cameraHashes | Where-Object { $_ -in $connected.Known }) { throw 'Offline Shot camera accepted online.' }
    }
}
if (($cameraHashes | Sort-Object -Unique).Count -ne 16) { throw 'Missing Offline Shot camera variant.' }
