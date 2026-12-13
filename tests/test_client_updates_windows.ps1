[CmdletBinding()]
param([string]$OutputDirectory = (Join-Path $env:TEMP ('TLR-ClientQA-' + [Guid]::NewGuid().ToString('N'))))

# Builds two clients locally using a fresh throwaway key. No network, accounts,
# live settings, APK, SDK or real installation paths are used.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$work = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
if (Test-Path -LiteralPath $work) { throw 'Choose a new test directory outside the project.' }
$null = [IO.Directory]::CreateDirectory($work)
$key = Join-Path $work 'throwaway.pfx'
[string]$install = Join-Path $work 'Client installation'
[string]$sealed = Join-Path $install '.client-releases\1.0.2'
$password = [Security.SecureString]::new()
[Guid]::NewGuid().ToString('N').ToCharArray() | ForEach-Object { $password.AppendChar($_) }
$password.MakeReadOnly()
$env:TLR_THEME_DIRECTORY = Join-Path $work 'theme'
$env:TLR_DISABLE_UPDATES = $null
$env:TLR_CLIENT_READY = $null
Add-Type -AssemblyName System.IO.Compression.FileSystem,System.Web.Extensions
try {
    & (Join-Path $root 'New-ClientSigningKey.ps1') -Path $key -Password $password
    foreach ($v in '1.0.1','1.0.2') {
        $options = @{
            Version = $v
            Repository = 'example-client/qa-releases'
            ResourceBaseUrl = 'https://assets.example.test/resources/v1'
            SigningKey = $key
            Password = $password
            OutputDirectory = Join-Path $work $v
        }
        if ($v -eq '1.0.1') { $options.ServerUrl = 'https://game.example.test' }
        & (Join-Path $root 'New-ClientRelease.ps1') @options
    }
} finally {
    $password.Dispose()
    if (Test-Path -LiteralPath $key -PathType Leaf) { Remove-Item -LiteralPath $key }
}

function Assert-Rejected([scriptblock]$action, [string]$expected) {
    try { & $action } catch {
        if ($_.Exception.GetBaseException().Message -notmatch $expected) { throw }
        return
    }
    throw "Expected rejection matching '$expected'."
}
function Test-Launch([string]$version) {
    $process = Start-Process -FilePath (Join-Path $install 'To Love Ru.exe') -ArgumentList "-CheckClientPackage $version" -WorkingDirectory $install -WindowStyle Hidden -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw "Unable to initialize the expected client $version." }
}

# Exercise the same check as the launcher using only the two disposable releases.
# Count requests to catch an unnecessary ZIP download, including after rollback.
function Assert-ManualCheck([byte[]]$Manifest, [string]$Message, [string]$ReadyVersion = '',
                            [switch]$Failed, [switch]$ExpectZip, [switch]$Disabled) {
    $requests = [Collections.Generic.List[string]]::new()
    $download = [Action[string,IO.Stream,int]] {
        param($name, $output, $limit)
        $requests.Add($name)
        switch -CaseSensitive ($name) {
            'ToLoveRu-client.json' { $bytes = $Manifest }
            'ToLoveRu-client.zip'  { $bytes = $zipBytes }
            default { throw "Unexpected update asset '$name'." }
        }
        if ($bytes.Length -gt $limit) { throw "Invalid download limit for $name." }
        $output.Write($bytes, 0, $bytes.Length)
    }
    $result = $checkRelease.Invoke($null, @($install, $download))
    $expected = if ($Disabled) { '' }
                elseif ($ExpectZip) { 'ToLoveRu-client.json,ToLoveRu-client.zip' }
                else { 'ToLoveRu-client.json' }
    if (($requests -join ',') -cne $expected) { throw "Unexpected requests '$requests' for '$Message'." }
    if ($result.Message -notmatch $Message -or $result.Failed -ne $Failed.IsPresent -or
        [string]$result.ReadyVersion -cne $ReadyVersion) {
        throw "Expected '$Message' with ready version '$ReadyVersion'. Received $($result | ConvertTo-Json -Compress)"
    }
    $cache = Join-Path $install '.client-releases'
    if ((Test-Path -LiteralPath $cache) -and (Get-ChildItem -LiteralPath $cache -Force |
            Where-Object { $_.Name -match '^\.(incoming|download)-' })) {
        throw "The manual check left an incomplete download for '$Message'."
    }
}

[IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $work '1.0.1\ToLoveRu-client.zip'), $install)
if (Get-ChildItem -LiteralPath $install -Recurse -File | Where-Object {
    $_.Name -match '\.(pfx|p12|apk|db|sqlite|pem|key)$|^docker_|^admin_web|Admin\.exe|^server_state_bundle|ClientChannel\.json'
}) { throw 'Unexpected content in client ZIP.' }
$entry = Join-Path $install 'To Love Ru.exe'
$initial = (Get-FileHash -LiteralPath $entry).Hash
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($entry))
$updates = $assembly.GetType('ClientUpdates', $true)
$flags = [Reflection.BindingFlags]'Static,NonPublic,Public'
$stageUpdate = $updates.GetMethod('Stage', $flags)
$checkRelease = $updates.GetMethod('CheckRelease', $flags)
$check = $updates.GetMethod('CheckInstalled', $flags)
$prepareRestart = $updates.GetMethod('PrepareRestart', $flags)
$available = $updates.GetProperty('AvailableVersion', $flags)
$readSettings = $assembly.GetType('LauncherSettings',$true).GetMethod('Read',$flags)
$json = [Web.Script.Serialization.JavaScriptSerializer]::new()
[string]$settings = Join-Path $work 'settings.json'
$fresh = $readSettings.Invoke($null, @($settings, $json))
if (!$fresh.UseRemoteServer -or $fresh.RemoteAddress -notmatch '^https://game\.example\.test(:443)?$') {
    throw 'The packaged server was not selected for a new profile.'
}
if ($fresh.ResourceBaseUrl -cne 'https://assets.example.test/resources/v1/') { throw 'Incorrect resource mirror.' }
[IO.File]::WriteAllText($settings, '{"UseRemoteServer":false,"GameVolume":42,"ResourceBaseUrl":"https://other.example.test/"}')
$existing = $readSettings.Invoke($null, @($settings, $json))
if ($existing.UseRemoteServer -or $existing.GameVolume -ne 42 -or $existing.ResourceBaseUrl -ne 'https://other.example.test/') { throw 'Existing player preferences were reset.' }

Test-Launch '1.0.1'
$stale = [IO.File]::ReadAllBytes((Join-Path $work '1.0.1\ToLoveRu-client.json'))
$descriptor = [IO.File]::ReadAllBytes((Join-Path $work '1.0.2\ToLoveRu-client.json'))
$envelope = $json.DeserializeObject([Text.Encoding]::UTF8.GetString($descriptor))
$signature = [Convert]::FromBase64String($envelope.signature)
$signature[0] = $signature[0] -bxor 1
$envelope.signature = [Convert]::ToBase64String($signature)
$forged = [Text.Encoding]::UTF8.GetBytes($json.Serialize($envelope))
$zipBytes = [IO.File]::ReadAllBytes((Join-Path $work '1.0.2\ToLoveRu-client.zip'))
$env:TLR_DISABLE_UPDATES = '1'
try { Assert-ManualCheck $descriptor 'disabled' -Disabled }
finally { $env:TLR_DISABLE_UPDATES = $null }
# Throw directly in the CLR so PowerShell cannot wrap WebException in RuntimeException.
if (!('OfflineClientFixture' -as [type])) {
    Add-Type -TypeDefinition @'
public static class OfflineClientFixture {
    public static readonly System.Action<string, System.IO.Stream, int> Download =
        (name, output, limit) => { throw new System.Net.WebException(); };
}
'@
}
$offline = $checkRelease.Invoke($null, @($install, [OfflineClientFixture]::Download))
if (!$offline.Failed -or $offline.ReadyVersion -or $offline.Message -notmatch 'GitHub') {
    throw 'A network error must be reported without offering a restart.'
}
Assert-ManualCheck $stale 'up to date'
Assert-ManualCheck $forged 'verify' -Failed
if ($available.GetValue($null)) { throw 'An unsigned or outdated descriptor exposed the Update action.' }
if (Test-Path -LiteralPath (Join-Path $install '.client-releases')) {
    throw 'The check created an update cache before finding a valid newer release.'
}
$zip = [IO.MemoryStream]::new($zipBytes)
try {
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $stale, $zip)) } 'Stale or incomplete update'
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $forged, $zip)) } 'signature rejected'
    $zipBytes[128] = $zipBytes[128] -bxor 1
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $descriptor, $zip)) } 'Invalid package digest'
    Assert-ManualCheck $descriptor 'verify' -Failed -ExpectZip
    if ($available.GetValue($null) -ne '1.0.2') { throw 'The verified release should be available to retry.' }
    if (Test-Path -LiteralPath $sealed) { throw 'A rejected update became visible.' }
    $zipBytes[128] = $zipBytes[128] -bxor 1
    # Stage directly in a separate cache so the manual check starts from 1.0.1.
    [string]$stageOnly = Join-Path $work 'Direct staging'
    if ($stageUpdate.Invoke($null, @($stageOnly, $descriptor, $zip)) -ne '1.0.2') { throw 'No update staged.' }
    Assert-ManualCheck $descriptor 'ready' -ReadyVersion '1.0.2' -ExpectZip
    Assert-ManualCheck $descriptor 'already' -ReadyVersion '1.0.2'
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $descriptor, $zip)) } 'already been installed'
} finally { $zip.Dispose() }
$null = $check.Invoke($null, @($sealed, '1.0.2'))
$launchArgs = [string[]]@('-CheckClientPackage','1.0.2')
Assert-Rejected { $prepareRestart.Invoke($null, @($install, '1.0.1', $launchArgs)) } 'No newer'
$restart = $prepareRestart.Invoke($null, @($install, '1.0.2', $launchArgs))
if ($restart.FileName -ne $entry -or $restart.WorkingDirectory -ne $install -or $restart.UseShellExecute) {
    throw 'The restart action must reuse the installed launcher and its rollback checks.'
}
$restart.WindowStyle = 'Hidden'
$process = [Diagnostics.Process]::Start($restart)
try {
    if (!$process.WaitForExit(45000) -or $process.ExitCode -ne 0) { throw 'The staged client did not start.' }
} finally { $process.Dispose() }
$updated = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Join-Path $sealed 'To Love Ru.exe')))
$readUpdated = $updated.GetType('LauncherSettings',$true).GetMethod('Read',$flags)
[string]$profile = Join-Path $work 'updated-settings.json'
$community = 'https://toloveru.fitnessapp.win/'
$fresh = $readUpdated.Invoke($null, @($profile, $json))
if (!$fresh.UseRemoteServer -or $fresh.RemoteEndpoint().AbsoluteUri -cne $community -or $fresh.RemoteCaPath) {
    throw 'Missing default community server on a clean installation.'
}
$startOffline = $updated.GetType('Launcher',$true).GetMethod('StartOffline',$flags)
if (!$startOffline.Invoke($null, @($true,$false,$fresh.UseRemoteServer,$false))) {
    throw 'The default server must not override -PlayOffline.'
}
foreach ($legacy in '{"GameVolume":32}', '{"UseRemoteServer":false,"RemoteAddress":null,"RemoteCaPath":null,"GameVolume":32}') {
    [IO.File]::WriteAllText($profile, $legacy)
    $migrated = $readUpdated.Invoke($null, @($profile, $json))
    if (!$migrated.UseRemoteServer -or $migrated.RemoteEndpoint().AbsoluteUri -cne $community -or
        $migrated.GameVolume -ne 32 -or [IO.File]::ReadAllText($profile) -cne $legacy) {
        throw 'A profile with no previous server must pick up the default without overwriting settings.'
    }
}
foreach ($saved in '{"UseRemoteServer":false,"RemoteAddress":""}', '{"UseRemoteServer":false,"RemoteAddress":"https://custom.example.test"}') {
    [IO.File]::WriteAllText($profile, $saved)
    if ($readUpdated.Invoke($null, @($profile, $json)).UseRemoteServer) { throw 'Local server selection was lost.' }
}
[IO.File]::WriteAllText($profile, '{"UseRemoteServer":true,"RemoteAddress":"https://custom.example.test:8443","RemoteCaPath":"custom.pem"}')
$custom = $readUpdated.Invoke($null, @($profile, $json))
if (!$custom.UseRemoteServer -or $custom.RemoteAddress -cne 'https://custom.example.test:8443' -or
    $custom.RemoteCaPath -cne 'custom.pem') { throw 'Custom server settings were lost.' }
[IO.File]::WriteAllText($profile, '{"UseRemoteServer":false,"RemoteAddress":null,"RemoteCaPath":"custom.pem"}')
$pinned = $readUpdated.Invoke($null, @($profile, $json))
if ($pinned.UseRemoteServer -or $pinned.RemoteAddress -or $pinned.RemoteCaPath -cne 'custom.pem') {
    throw 'A private server certificate must never be attached to a public default.'
}
$state = Join-Path $work 'mock-state'
$resolved = & (Join-Path $sealed 'Start-Local.ps1') -ResolveStateRoot -StateRoot $state
if ($resolved -ne $state) { throw 'Versioned client resolved a different state root.' }
Test-Launch '1.0.2'
& (Join-Path $install 'Rollback-Client.ps1')
Assert-ManualCheck $descriptor 'on hold'
if ($available.GetValue($null)) { throw 'A held release must not appear as an available update.' }
Assert-Rejected { $prepareRestart.Invoke($null, @($install, '1.0.2', $launchArgs)) } 'on hold'
Test-Launch '1.0.1'
& (Join-Path $install 'Rollback-Client.ps1') -Restore
Test-Launch '1.0.2'
$scriptFile = Join-Path $sealed 'Start-Local.ps1'
$before = [IO.File]::ReadAllBytes($scriptFile)
[IO.File]::AppendAllText($scriptFile, '# invalid')
Assert-Rejected { $check.Invoke($null, @($sealed, '1.0.2')) } 'Client file verification failed'
Assert-Rejected { $prepareRestart.Invoke($null, @($install, '1.0.2', $launchArgs)) } 'Client file verification failed'
Assert-ManualCheck $descriptor 'verify' -Failed
Test-Launch '1.0.1'
[IO.File]::WriteAllBytes($scriptFile, $before)
Test-Launch '1.0.2'
if ((Get-FileHash -LiteralPath $entry).Hash -ne $initial) { throw 'Initial installation modified by update.' }
"Client signing, packaging, manual updates, version switching, rollback, defaults and tamper tests passed at $work."
