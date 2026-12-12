# No emulator, real player files or network required. Exercise the same
# directory push, readback verification and fallback as a first Play.
$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot '..\tools\start_local_android.ps1'
$errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($file, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
$ast.FindAll({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -in 'Send-MissingAssetBatch', 'Copy-AppAssets', 'Invoke-AppAssetPathChecks',
            'New-DeviceReadbackPath', 'Get-ArchiveIdentities'
}, $false) | ForEach-Object { . ([scriptblock]::Create($_.Extent.Text)) }
. (Join-Path $PSScriptRoot '..\tools\local_menu_assets.ps1')

$package = 'example.test'
$state = Join-Path $env:TEMP ('Asset QA ' + [Guid]::NewGuid().ToString('N'))
$inputFile = Join-Path $state 'fixture.dat'
$published = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
$counts = @{}
$Offline = $false

function Invoke-DeviceAdb([switch]$RetryClosed) {
    $command = $args -join ' '
    if ($args[0] -eq 'push') {
        $script:upload = $args[1]
        if ([IO.Directory]::Exists($upload)) { $counts.batch++ } else { $counts.single++ }
        return
    }
    if ($args[0] -eq 'pull') {
        if ([IO.Directory]::Exists($upload)) {
            if ($failure -eq 'transport') { throw 'Directory transfer rejected.' }
            Copy-Item -LiteralPath $upload -Destination $args[2] -Recurse
            if ($failure -eq 'corrupt') { [IO.File]::WriteAllText((Join-Path $args[2] '3'), 'bad') }
        } else { [IO.File]::Copy($upload, $args[2], $true) }
        return
    }
    if ($command -match '^shell for p in (.+?); do ') {
        if ($args[1].Length -gt 3500) { throw 'Exceeded the Android 6 shell limit.' }
        $tokens = $Matches[1].Trim().Split(' ')
        foreach ($token in $tokens) {
            if ($command.Contains('mkdir $d')) { 'ready' }
            elseif ($command.Contains('echo missing')) {
                if (-not $published.Contains($token)) { 'missing' }
                elseif ($Offline) { $digest.ToLowerInvariant() }
                else { 'exists' }
            } elseif ($command.Contains('ln $s $d')) {
                if ($RetryClosed -or -not $command.Contains('[ ! -L $d ] && [ ! -e $d ]')) {
                    throw 'Missing no-overwrite check or unsafe retry.'
                }
                if ($failure -eq 'conflict') { 'invalid'; return }
                if (-not $published.Add($token.Substring($token.IndexOf('/') + 1))) { throw 'Duplicate import.' }
                'imported'
            } else { throw "Unrecognized file probe: $command" }
        }
        return
    }
    switch -Regex ($command) {
        'shell dumpsys package' { '  userId=123' }
        '^shell if .*echo ready' { 'ready' }
        '^shell umask 077; mkdir .*\.app-batch-' { 'staged' }
        '^shell chown 123:123 .*chmod 0640' { 'ready' }
        '^shell if .*ln .*assets/([^ ]+).*echo imported' {
            if (-not $published.Add($Matches[1])) { throw 'Duplicate single import.' }
            'imported'
        }
        '^shell rm -f .*\.app-batch-' { $counts.cleanup++ }
        '^shell rm -f .*\.app-asset-' {}
        '^shell restorecon -R ' { $counts.restored++; 'restored' }
        default { throw "Unexpected ADB command: $command" }
    }
}

try {
    [void][IO.Directory]::CreateDirectory($state)
    [IO.File]::WriteAllText($inputFile, 'game asset')
    $digest = (Get-FileHash -LiteralPath $inputFile).Hash
    $files = @(for ($i = 0; $i -lt 143; $i++) {
        [pscustomobject]@{
            RelativePath = "sound/voice/long-file-name-$i.ogg"
            Path = $inputFile
            Hash = $null
            ReplaceHashes = @()
            VerifyExisting = $false
        }
    })
    foreach ($failure in 'none', 'transport', 'corrupt', 'conflict') {
        $published.Clear()
        [void]$published.Add($files[0].RelativePath)
        $counts = @{batch=0; single=0; cleanup=0; restored=0}
        $Offline = $failure -eq 'none'
        $sample = if ($Offline) { $files } else { $files[0..8] }
        try {
            Copy-AppAssets $sample
            if ($failure -eq 'conflict') { throw 'Ignored destination conflict.' }
            if ($published.Count -ne $sample.Count -or $counts.restored -ne 1) { throw 'Missing files or labels.' }
            if ($Offline) {
                Copy-AppAssets $sample
                if ($counts.batch -ne 2 -or $counts.single -or $counts.restored -ne 2) { throw 'Unexpected repeat upload.' }
            } elseif ($counts.batch -ne 1 -or $counts.single -ne 8) { throw 'Did not retry each missing asset.' }
        } catch {
            if ($failure -ne 'conflict' -or $_.Exception.Message -notlike 'Could not install Android asset:*' -or
                $published.Count -ne 1 -or $counts.single) { throw }
        }
        if ($counts.batch -ne $counts.cleanup -or [IO.Directory]::GetFileSystemEntries($state).Count -ne 1) {
            throw 'Temporary batch data left behind.'
        }
    }
    Write-Output 'Android asset batch verification, reuse, fallback and conflict checks passed.'
} finally {
    [IO.File]::Delete($inputFile)
    [IO.Directory]::Delete($state)
}
