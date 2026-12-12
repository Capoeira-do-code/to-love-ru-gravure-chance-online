function Assert-MenuArchive($Asset) {
    if ($Asset.Length -lt 9) { throw "Expected a nonempty LZS menu archive: $($Asset.FullName)" }
    $stream = [IO.File]::OpenRead($Asset.FullName)
    $reader = [IO.BinaryReader]::new($stream)
    try {
        $header = $reader.ReadUInt32()
        $expandedLength = $header -band 0x7fffffff
        if ($expandedLength -lt 64) { throw "Invalid LZS menu archive length: $($Asset.FullName)" }
        if ($header -ge 2147483648) {
            $entries = $reader.ReadUInt16()
            $indexLength = $entries * 64
            if ($expandedLength -ne ($stream.Length - 4) -or $entries -eq 0 -or $indexLength -gt $expandedLength) {
                throw "Invalid LZS menu archive index: $($Asset.FullName)"
            }
            for ($entry = 0; $entry -lt $entries; $entry++) {
                $stream.Position = 8 + $entry * 64
                $offset = [long]$reader.ReadUInt32()
                $length = [long]$reader.ReadUInt32()
                if ($offset -lt $indexLength -or ($offset + $length) -gt $expandedLength) {
                    throw "LZS menu archive contains a file outside its payload: $($Asset.FullName)"
                }
            }
        }
    } finally { $reader.Dispose() }
}

function Get-MenuImportAttributes([string]$Path) {
    try { $attributes = [IO.File]::GetAttributes($Path) }
    catch [IO.FileNotFoundException] { return }
    catch [IO.DirectoryNotFoundException] { return }
    if ($attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Menu assets cannot be imported through a link at $Path. Select a regular local folder or file."
    }
    $attributes
}

function Resolve-MenuImportDirectory([string]$Path, [switch]$AllowMissing) {
    if ($Path -notmatch '^[A-Za-z]:[\\/]') {
        throw 'Menu asset folders must use absolute paths on a local drive.'
    }
    $directory = [IO.DirectoryInfo]::new([IO.Path]::GetFullPath($Path))
    $ancestors = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    for ($ancestor = $directory; $ancestor; $ancestor = $ancestor.Parent) { $ancestors.Push($ancestor) }

    while ($ancestors.Count) {
        $ancestor = $ancestors.Pop()
        $attributes = Get-MenuImportAttributes $ancestor.FullName
        if ($null -eq $attributes) {
            if ($AllowMissing) { break }
            throw "Menu asset folder does not exist at $($ancestor.FullName)."
        }
        if (-not ($attributes -band [IO.FileAttributes]::Directory)) {
            throw "Expected a menu asset folder at $($ancestor.FullName)."
        }
    }
    $directory.FullName
}

function Merge-RecoveredAssetSources($Primary, $Fallback) {
    $paths = [Collections.Generic.Dictionary[string,string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($asset in (@($Primary) + @($Fallback))) {
        $path = $asset.RelativePath
        if ($paths.ContainsKey($path)) {
            if ($paths[$path] -cne $path) {
                throw "Recovered asset paths differ only by case: '$($paths[$path])' and '$path'."
            }
            continue
        }
        $paths.Add($path, $path)
        $asset
    }
}

function Test-ExistingMenuImport([string]$Path, [string]$Hash) {
    $attributes = Get-MenuImportAttributes $Path
    if ($null -eq $attributes) { return $false }
    if (($attributes -band [IO.FileAttributes]::Directory) -or
        (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash -ne $Hash) {
        throw "An item already exists at $Path and differs from the selected menu file. Choose a matching source or move the existing item before importing."
    }
    return $true
}

function Import-LocalMenuAssets {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$SourceRoot,
        [Parameter(Mandatory)][string]$GameAssetsRoot
    )

    $source = Resolve-MenuImportDirectory $SourceRoot
    $sourceMenu = Join-Path $source 'menu'
    if ((Get-MenuImportAttributes $sourceMenu) -band [IO.FileAttributes]::Directory) { $source = $sourceMenu }
    $assets = Resolve-MenuImportDirectory $GameAssetsRoot -AllowMissing
    $target = Resolve-MenuImportDirectory (Join-Path $assets 'menu') -AllowMissing

    $copies = @(foreach ($name in @('cycmn_data.lzs', 'cyhome_data.lzs')) {
        $path = Join-Path $source $name
        $attributes = Get-MenuImportAttributes $path
        if ($null -eq $attributes) { continue }
        if ($attributes -band [IO.FileAttributes]::Directory) { throw "Expected an LZS menu file at $path." }
        Assert-MenuArchive ([IO.FileInfo]::new($path))
        $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash
        $destination = Join-Path $target $name
        $status = if (Test-ExistingMenuImport $destination $hash) { 'Preserved' }
        [PSCustomObject]@{ Name = $name; Path = $path; Destination = $destination; Hash = $hash; Status = $status; Stage = $null }
    })
    if (-not $copies) {
        throw 'The selected folder must contain cycmn_data.lzs or cyhome_data.lzs, either directly or in its menu folder.'
    }

    $pending = @($copies | Where-Object { -not $_.Status })
    if ($pending.Count) {
        [IO.Directory]::CreateDirectory($target) | Out-Null
        $null = Resolve-MenuImportDirectory $target
        try {
            foreach ($copy in $pending) {
                $null = Get-MenuImportAttributes $copy.Path
                $sourceStream = [IO.File]::OpenRead($copy.Path)
                try {
                    $stage = Join-Path $target ".menu-import-$([Guid]::NewGuid().ToString('N')).tmp"
                    $stageStream = [IO.File]::Open($stage, 'CreateNew', 'Write', 'None')
                    $copy.Stage = $stage
                    try { $sourceStream.CopyTo($stageStream) }
                    finally { $stageStream.Dispose() }
                } finally { $sourceStream.Dispose() }
                if ((Get-FileHash -LiteralPath $copy.Stage -Algorithm SHA256 -ErrorAction Stop).Hash -ne $copy.Hash) {
                    throw "The staged copy of $($copy.Name) did not match the selected file."
                }
                Assert-MenuArchive ([IO.FileInfo]::new($copy.Stage))
            }

            foreach ($copy in $pending) {
                try {
                    [IO.File]::Move($copy.Stage, $copy.Destination)
                    $copy.Status = 'Imported'
                } catch [IO.IOException] {
                    if (-not (Test-ExistingMenuImport $copy.Destination $copy.Hash)) { throw }
                    $copy.Status = 'Preserved'
                }
            }
        } finally {
            foreach ($copy in $pending) {
                if ($copy.Stage) { [IO.File]::Delete($copy.Stage) }
            }
        }
    }

    $copies | Select-Object Name, Status
}
