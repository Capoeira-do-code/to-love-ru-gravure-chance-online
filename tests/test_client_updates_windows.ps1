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
            ServerUrl = 'https://game.example.test'
            ResourceBaseUrl = 'https://assets.example.test/resources/v1'
            SigningKey = $key
            Password = $password
            OutputDirectory = Join-Path $work $v
        }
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
$check = $updates.GetMethod('CheckInstalled', $flags)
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
$zip = [IO.MemoryStream]::new($zipBytes)
try {
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $stale, $zip)) } 'Stale or incomplete update'
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $forged, $zip)) } 'signature rejected'
    $zipBytes[128] = $zipBytes[128] -bxor 1
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $descriptor, $zip)) } 'Invalid package digest'
    if (Test-Path -LiteralPath $sealed) { throw 'A rejected update became visible.' }
    $zipBytes[128] = $zipBytes[128] -bxor 1
    if ($stageUpdate.Invoke($null, @($install, $descriptor, $zip)) -ne '1.0.2') { throw 'No update staged.' }
    Assert-Rejected { $stageUpdate.Invoke($null, @($install, $descriptor, $zip)) } 'already been installed'
} finally { $zip.Dispose() }
$null = $check.Invoke($null, @($sealed, '1.0.2'))
$state = Join-Path $work 'mock-state'
$resolved = & (Join-Path $sealed 'Start-Local.ps1') -ResolveStateRoot -StateRoot $state
if ($resolved -ne $state) { throw 'Versioned client resolved a different state root.' }
Test-Launch '1.0.2'
& (Join-Path $install 'Rollback-Client.ps1')
Test-Launch '1.0.1'
& (Join-Path $install 'Rollback-Client.ps1') -Restore
Test-Launch '1.0.2'
$scriptFile = Join-Path $sealed 'Start-Local.ps1'
$before = [IO.File]::ReadAllBytes($scriptFile)
[IO.File]::AppendAllText($scriptFile, '# invalid')
Assert-Rejected { $check.Invoke($null, @($sealed, '1.0.2')) } 'Client file verification failed'
Test-Launch '1.0.1'
[IO.File]::WriteAllBytes($scriptFile, $before)
Test-Launch '1.0.2'
if ((Get-FileHash -LiteralPath $entry).Hash -ne $initial) { throw 'Initial installation modified by update.' }
"Client signing, packaging, version switching, rollback, defaults and tamper tests passed at $work."
