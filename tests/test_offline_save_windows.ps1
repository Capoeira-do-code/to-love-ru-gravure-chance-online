# Run against a standalone client. All device files and settings are synthetic.
param(
    [string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot),
    [switch]$WithDevice
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression,System.IO.Compression.FileSystem,System.Web.Extensions
$exe = Join-Path $BuildDirectory 'To Love Ru.exe'
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($exe))
$method = $assembly.GetType('OfflineSave').GetMethod('Transfer', [Reflection.BindingFlags]'Static,NonPublic')
$root = Join-Path ([IO.Path]::GetTempPath()) ('TLR-save-test-' + [guid]::NewGuid().ToString('N'))
$source = Join-Path $root 'old-pc'
$target = Join-Path $root 'new-pc'
$archive = Join-Path $root 'game.tlrsave'
$disk = 'offline-device\avd\GravureRevivalOffline28.avd'
$utf8 = [Text.UTF8Encoding]::new($false)

function Write-TestFile([string]$Tree, [string]$Name, [string]$Content) {
    $path = Join-Path $Tree $Name
    $null = [IO.Directory]::CreateDirectory((Split-Path -Parent $path))
    [IO.File]::WriteAllText($path, $Content, $utf8)
}
function Invoke-OfflineSave([string]$Tree, [bool]$Import, [string]$Path) {
    $method.Invoke($null, @($Tree, $Import, $Path, $null))
}
function Assert-TransferRejected([string]$Tree, [bool]$Import, [string]$Path, [string]$Expected) {
    try { $null = Invoke-OfflineSave $Tree $Import $Path }
    catch {
        if ($_.Exception.GetBaseException().Message -notmatch $Expected) { throw }
        return
    }
    throw "Accepted an invalid offline transfer ($Expected)."
}
function Assert-Contents([string]$Tree, [string]$Name, [string]$Expected) {
    if ([IO.File]::ReadAllText((Join-Path $Tree $Name)) -cne $Expected) { throw "Unexpected contents of $Name" }
}
function Write-Number([byte[]]$Buffer, [int]$Offset, [long]$Value, [int]$Width = 4) {
    for ($i = $Width - 1; $i -ge 0; $i--) {
        $Buffer[$Offset + $i] = $Value -band 255
        $Value = $Value -shr 8
    }
}
function New-TestDisk([string]$Tree, [string]$Name, [long]$Size, [string]$Backing) {
    $folder = [IO.Directory]::CreateDirectory((Join-Path $Tree $disk))
    $path = Join-Path $folder.FullName $Name
    $raw = [IO.File]::OpenWrite($path)
    try { $raw.SetLength($Size); $raw.WriteByte(11) } finally { $raw.Dispose() }
    $h = [byte[]]::new(4 * 65536)
    Write-Number $h 0 0x514649fb
    Write-Number $h 4 3
    Write-Number $h 8 280 8
    Write-Number $h 16 $Backing.Length
    Write-Number $h 20 16
    Write-Number $h 24 $Size 8
    Write-Number $h 100 104
    Write-Number $h 104 0xe2792aca
    Write-Number $h 108 3
    [Text.Encoding]::ASCII.GetBytes('raw').CopyTo($h, 112)
    Write-Number $h 120 0x6803f857
    Write-Number $h 124 144
    [Text.Encoding]::ASCII.GetBytes($Backing).CopyTo($h, 280)
    $h[65536] = 77
    [IO.File]::WriteAllBytes("$path.qcow2", $h)
}
function New-BadArchive([string]$Path, [string]$Name, [string]$Content, [bool]$Corrupt) {
    $zip = [IO.Compression.ZipFile]::Open($Path, [IO.Compression.ZipArchiveMode]::Create)
    try {
        $bytes = $utf8.GetBytes($Content)
        $stream = $zip.CreateEntry($Name).Open()
        try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
        $digest = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
        if ($Corrupt) { $digest = '0' * 64 }
        $writer = [IO.StreamWriter]::new($zip.CreateEntry('TLR-Offline-v1.sha256').Open(), $utf8)
        try { $writer.Write("$digest $Name") } finally { $writer.Dispose() }
    } finally { $zip.Dispose() }
}

try {
    $profile = '{"name":"Local player","theme":"mint","bio":"offline"}'
    $prefs = '{"gems":149,"items":{"1":42},"stage":1100001,"infiniteGems":true}'
    $snapshot = '{"clearedStages":[1100001],"lastStage":1100001}'
    $collection = '{"cards":[{"u_id":77,"pose_id":3}],"pictures":{}}'
    Write-TestFile $source 'controller/offline-club.json' $profile
    Write-TestFile $source 'controller/offline-playtime' '9876'
    Write-TestFile $source 'controller/settings.json' '{"OfflinePanShotCamera":true,"OfflineFreeShotCamera":true,"SkipTutorial":true,"RemoteAddress":"https://source.invalid","ArtworkPath":"old.jpg"}'
    Write-TestFile $source 'controller/private.bin' 'offline transfers must ignore this'
    Write-TestFile $source 'device/chat.json' 'ignore this as well'
    Write-TestFile $source 'offline-device/profile-settings.json' $prefs
    Write-TestFile $source 'offline-device/profile-snapshot.json' $snapshot
    Write-TestFile $source 'offline-device/collection-snapshot.json' $collection
    Write-TestFile $source 'offline-device/collection-badge.json' '{"level":500}'
    Write-TestFile $source 'offline-device/profile-applied.txt' ('b' * 64)
    Write-TestFile $source 'offline-device/english-assets.flag' 'v04'
    Write-TestFile $source 'offline-device/offline-catalog-english.flag' 'v24-inventory-v2'
    Write-TestFile $source 'offline-device/native-english.flag' 'v04'
    Write-TestFile $source 'offline-device/revival.apk' 'ignore this'
    Write-TestFile $source "$disk/config.ini" 'must not copy absolute paths'
    $photo = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($utf8.GetBytes('photo'))).Replace('-', '').ToLowerInvariant()
    $image = "offline-device/collection-photos/$photo.jpg"
    Write-TestFile $source $image 'photo'
    Write-TestFile $source 'offline-device/story-unlocks.json' '[2108001]'
    Write-TestFile $source 'offline-device/club-activities.json' '{"config":{"stock":[1001],"draws":[],"events":[],"contests":[]},"entries":{}}'
    $null = Invoke-OfflineSave $source $false $archive
    $zip = [IO.Compression.ZipFile]::OpenRead($archive)
    try {
        if ($zip.Entries.FullName -match 'private|chat|\.apk|config\.ini') { throw 'Export included an unrelated local file.' }
        $reader = [IO.StreamReader]::new($zip.GetEntry('controller/settings.json').Open())
        try { if ($reader.ReadToEnd() -match 'Remote|Artwork|source.invalid') { throw 'Leaked a host preference.' } } finally { $reader.Dispose() }
    } finally { $zip.Dispose() }

    $null = Invoke-OfflineSave $target $true $archive
    Assert-Contents $target 'controller/offline-club.json' $profile
    Assert-Contents $target 'controller/offline-playtime' '9876'
    Assert-Contents $target 'offline-device/profile-settings.json' $prefs
    Assert-Contents $target 'offline-device/profile-snapshot.json' $snapshot
    Assert-Contents $target 'offline-device/collection-snapshot.json' $collection
    Assert-Contents $target 'offline-device/offline-catalog-english.flag' 'v24-inventory-v2'
    Assert-Contents $target $image 'photo'
    Assert-Contents $target 'offline-device/story-unlocks.json' '[2108001]'
    Assert-Contents $target 'offline-device/club-activities.json' '{"config":{"stock":[1001],"draws":[],"events":[],"contests":[]},"entries":{}}'
    Write-TestFile $target 'controller/settings.json' '{"OfflineFreeShotCamera":false,"RemoteAddress":"https://keep.invalid","ArtworkPath":"keep.jpg"}'
    Write-TestFile $target 'controller/offline-club.json' '{"name":"previous"}'
    Write-TestFile $target 'controller/offline-playtime' '554'
    Write-TestFile $target 'device/account.bin' 'untouched'
    $null = Invoke-OfflineSave $target $true $archive
    $settings = Get-Content -LiteralPath (Join-Path $target 'controller/settings.json') -Raw | ConvertFrom-Json
    if (!$settings.OfflineFreeShotCamera -or !$settings.SkipTutorial -or $settings.RemoteAddress -ne 'https://keep.invalid' -or
        $settings.ArtworkPath -ne 'keep.jpg') { throw 'Import did not merge local preferences correctly.' }
    Assert-Contents $target 'device/account.bin' 'untouched'
    $backup = @(Get-ChildItem -LiteralPath (Join-Path $target 'offline-backups') -Filter '*.tlrsave')
    if ($backup.Count -ne 1) { throw 'Expected one backup.' }
    $null = Invoke-OfflineSave $target $true $backup[0].FullName
    Assert-Contents $target 'controller/offline-club.json' '{"name":"previous"}'
    Assert-Contents $target 'controller/offline-playtime' '554'
    $restored = Get-Content -LiteralPath (Join-Path $target 'controller/settings.json') -Raw | ConvertFrom-Json
    if ($restored.OfflineFreeShotCamera -or $restored.SkipTutorial -or $restored.OfflinePanShotCamera) {
        throw 'Restoring an older save did not restore its implicit gameplay defaults.'
    }

    foreach ($case in @(
        @('../outside.txt', '{}', $false, 'unexpected'),
        @('offline-device/../outside.txt', '{}', $false, 'unexpected'),
        @('offline-device/collection-photos/..\outside.jpg', '{}', $false, 'unexpected'),
        @('controller/private.bin', '{}', $false, 'unexpected'),
        @('controller/offline-club.json', '{}', $true, 'integrity'),
        @('offline-device/story-unlocks.json', '["2108001"]', $false, 'story unlocks'),
        @('controller/offline-playtime', '-23', $false, 'play time')
    )) {
        $bad = Join-Path $root (([guid]::NewGuid().ToString('N')) + '.tlrsave')
        New-BadArchive $bad $case[0] $case[1] $case[2]
        Assert-TransferRejected $target $true $bad $case[3]
        Assert-Contents $target 'controller/offline-playtime' '554'
    }
    # Force a locked destination late in the swap. Earlier files must roll back.
    $held = [IO.File]::Open((Join-Path $target $image), 'Open', 'Read', 'Read')
    try { Assert-TransferRejected $target $true $archive '.' } finally { $held.Dispose() }
    Assert-Contents $target 'controller/offline-club.json' '{"name":"previous"}'
    Assert-Contents $target 'controller/offline-playtime' '554'

    if ($WithDevice) {
        # The real managed disk has a multi-gigabyte logical size. Exercise ZIP64
        # and a portable relative backing pair without touching an Android SDK.
        $portable = Join-Path $root 'empty-pc'
        New-TestDisk $source 'userdata-qemu.img' 4GB 'userdata-qemu.img'
        New-TestDisk $source 'encryptionkey.img' 1MB '../other-file.img'
        Assert-TransferRejected $source $false $archive 'backing file'
        New-TestDisk $source 'encryptionkey.img' 1MB 'encryptionkey.img'
        $null = Invoke-OfflineSave $source $false $archive
        $null = Invoke-OfflineSave $portable $true $archive
        foreach ($name in 'userdata-qemu.img','encryptionkey.img') {
            $restored = Join-Path $portable "$disk\$name"
            $overlay = [IO.File]::ReadAllBytes("$restored.qcow2")
            if ($overlay[65536] -ne 77 -or [Text.Encoding]::ASCII.GetString($overlay, 280, $name.Length) -cne $name) {
                throw 'Restored Android app data or relative backing name differs.'
            }
            if ((Get-Item -LiteralPath $restored).Length -ne (Get-Item -LiteralPath (Join-Path $source "$disk\$name")).Length) {
                throw 'Restored Android disk size differs.'
            }
        }
        Assert-Contents $portable 'controller/offline-playtime' '9876'
        Assert-Contents $portable 'offline-device/profile-settings.json' $prefs
    }
    Write-Output 'Offline save export, clean restore, backups, rollback, private data isolation and invalid archive checks passed.'
}
finally {
    if ($root.StartsWith([IO.Path]::Combine([IO.Path]::GetTempPath(), 'TLR-save-test-'), [StringComparison]::OrdinalIgnoreCase) -and
        (Test-Path -LiteralPath $root)) { Remove-Item -LiteralPath $root -Force -Recurse }
}
