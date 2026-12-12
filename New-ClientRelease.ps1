[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9]+\.[0-9]+\.[0-9]+\z')][string]$Version,
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,99}\z')][string]$Repository,
    [Parameter(Mandatory = $true)][string]$SigningKey,
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
    [string]$ServerUrl,
    [string]$ResourceBaseUrl,
    [Security.SecureString]$Password
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression,System.IO.Compression.FileSystem,System.Security
$root = $PSScriptRoot
$tools = Join-Path $root 'tools'
$build = Join-Path $tools 'launcher\Build.cmd'
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
if (Test-Path -LiteralPath $output) { throw 'Choose a new output directory.' }
if (([Version]$Version).ToString() -cne $Version) { throw 'Use three numeric version parts without leading zeros.' }
if ($ServerUrl) {
    $endpoint = [Uri]$ServerUrl
    if (!$endpoint.IsAbsoluteUri -or $ServerUrl -notmatch '^https://[^/@\\?#\s]+/?$' -or
        $endpoint.Scheme -ne 'https' -or $endpoint.Port -lt 1 -or $endpoint.HostNameType -notin 'Dns','IPv4') {
        throw 'Use an HTTPS server origin with only a hostname or IPv4 address and an optional port.'
    }
    $ServerUrl = $endpoint.GetLeftPart([UriPartial]::Authority)
}
if ($ResourceBaseUrl) {
    $sourceUrl = [Uri]$ResourceBaseUrl
    if (!$sourceUrl.IsAbsoluteUri -or $ResourceBaseUrl -cnotmatch '\Ahttps://[a-zA-Z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._~+/-]*)?\z' -or
        $sourceUrl.Scheme -ne 'https' -or $sourceUrl.Port -lt 1 -or $sourceUrl.HostNameType -notin 'Dns','IPv4' -or
        $ResourceBaseUrl -match '/\.{1,2}(/|$)|\.(apk|zip|pak(?:\.\d+)?)$') {
        throw 'Use an HTTPS resource directory with no credentials, query, fragment or file name.'
    }
    $ResourceBaseUrl = $sourceUrl.AbsoluteUri.TrimEnd('/') + '/'
}
if (!$Password) { $Password = Read-Host 'Release signing key password' -AsSecureString }
$keyFile = (Resolve-Path -LiteralPath $SigningKey).ProviderPath
$certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::new($keyFile,$Password,
    [Security.Cryptography.X509Certificates.X509KeyStorageFlags]::EphemeralKeySet)
$key = [Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($certificate)
if (!$key -or $key.KeySize -lt 3072) { throw 'The PFX must have an RSA private key of at least 3072 bits.' }
$utf8 = [Text.UTF8Encoding]::new($false)
$stage = Join-Path ([IO.Path]::GetTempPath()) ('TLR-ClientBuild-' + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($stage)
try {
    # Pin the public certificate in the initial install. The private key
    # never enters the build or the ZIP.
    $channel = Join-Path $stage 'ClientChannel.json'
    $configuration = [ordered]@{
        version = $Version
        repository = $Repository
        certificate = [Convert]::ToBase64String($certificate.RawData)
        serverUrl = $ServerUrl
        resourceBaseUrl = $ResourceBaseUrl
    }
    [IO.File]::WriteAllText($channel, ($configuration | ConvertTo-Json -Compress), $utf8)
    $launcher = Join-Path $stage 'To Love Ru.exe'
    & $build $launcher $channel -ClientOnly
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $launcher -PathType Leaf)) {
        throw 'Could not compile the Windows client.'
    }
    $smoke = Start-Process -FilePath $launcher -ArgumentList '-CheckClientPackage' -WorkingDirectory $stage -WindowStyle Hidden -Wait -PassThru
    if ($smoke.ExitCode -ne 0) { throw 'The client could not load its embedded resources.' }

    $files = [ordered]@{
        'To Love Ru.exe' = $launcher
        'Jugar To Love Ru.exe' = $launcher
        'WebView2.LICENSE.txt' = Join-Path $tools 'launcher\WebView2\LICENSE.txt'
        'WebView2.NOTICE.txt' = Join-Path $tools 'launcher\WebView2\NOTICE.txt'
    }
    # Export an explicit list of runtime files. A stray file in the developer's
    # tools folder (including a config, secret or backup) must never be shipped.
    foreach ($asset in [IO.File]::ReadAllLines((Join-Path $tools 'launcher\ClientRuntime.txt'))) {
        if (!$asset) { continue }
        if ($asset -cnotmatch '\A(?:Start-Local\.ps1|Rollback-Client\.ps1|Client-Updates\.md|tools/(?:launcher/|fixtures/(?:base-suit/)?)?[A-Za-z0-9_-][A-Za-z0-9_.-]{0,100}\.(?:py|ps1|css|html|js|json|txt|bin|png|jpg))\z' -or
            $files.Contains($asset)) { throw "Invalid release file: $asset" }
        $files[$asset] = Join-Path $root $asset
    }
    $archive = Join-Path $stage 'ToLoveRu-client.zip'
    $hashes = [ordered]@{}
    $zip = [IO.Compression.ZipFile]::Open($archive,[IO.Compression.ZipArchiveMode]::Create)
    try {
        foreach ($name in $files.Keys) {
            $source = $files[$name]
            if ((Get-Item -LiteralPath $source).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "Linked release file rejected: $name"
            }
            $hashes[$name] = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
            $null = [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,$source,$name,[IO.Compression.CompressionLevel]::Optimal)
        }
    } finally { $zip.Dispose() }
    $release = [ordered]@{
        product = 'TLR-Windows-client-v1'
        repository = $Repository
        version = $Version
        size = (Get-Item -LiteralPath $archive).Length
        sha256 = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        files = $hashes
    }
    if ($release.size -gt 96MB -or $hashes.Count -gt 512) { throw 'Client package exceeds updater limits.' }
    $message = $utf8.GetBytes(($release | ConvertTo-Json -Depth 4 -Compress))
    $signed = $key.SignData($message,[Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $envelope = [ordered]@{payload=[Convert]::ToBase64String($message);signature=[Convert]::ToBase64String($signed)}
    $manifest = Join-Path $stage 'ToLoveRu-client.json'
    [IO.File]::WriteAllText($manifest,($envelope | ConvertTo-Json -Compress),$utf8)
    $null = [IO.Directory]::CreateDirectory($output)
    Copy-Item -LiteralPath $archive,$manifest,$channel -Destination $output
    "Client v$Version for $Repository prepared locally at $output"
    "SHA-256 $($release.sha256)"
} finally {
    $key.Dispose()
    $certificate.Dispose()
    foreach ($name in 'To Love Ru.exe','To Love Ru Admin.exe','ClientChannel.json','ToLoveRu-client.zip','ToLoveRu-client.json') {
        $temporary = Join-Path $stage $name
        if (Test-Path -LiteralPath $temporary -PathType Leaf) { Remove-Item -LiteralPath $temporary }
    }
    [IO.Directory]::Delete($stage)
}
