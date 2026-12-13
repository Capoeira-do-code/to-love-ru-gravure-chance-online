# No APK, device or network. Use a disposable manifest and two tiny cached variants.
param([Parameter(Mandatory)][string]$StateRoot)
$ErrorActionPreference = 'Stop'
$file = Join-Path $PSScriptRoot '..\tools\start_local_android.ps1'
$errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($file, [ref]$null, [ref]$errors)
if ($errors) { throw $errors[0] }
$ast.FindAll({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -in 'Set-EnglishMenuAssets', 'Get-AppAssetSources'
}, $false) | ForEach-Object { . ([scriptblock]::Create($_.Extent.Text.Replace('$PSScriptRoot', '$StateRoot'))) }

$localState = $StateRoot
$ProgressPython = Join-Path $StateRoot 'must-not-launch.exe'
$menuPaths = @()
$asset = 'login/login.lzs'
$base = 'a' * 64
$stock = 'b' * 64
$alternate = 'c' * 64
$hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([byte[]]@(1,2))).Replace('-', '').ToLowerInvariant()
$root = Join-Path $localState "localization\english-menu\v1\$($hash.Substring(0, 16))"
$cached = Join-Path $root $asset
[void][IO.Directory]::CreateDirectory((Split-Path -Parent $cached))
[IO.File]::WriteAllBytes($cached, [byte[]]@(1,2))
$index = @{$asset = @{$base = $hash; ('d' * 64) = $alternate}}
[IO.File]::WriteAllText((Join-Path $StateRoot 'english-menu-patches.json'), ($index | ConvertTo-Json))

$English = $true
$en = [pscustomobject]@{RelativePath=$asset; Hash=$base.ToUpperInvariant(); ReplaceHashes=@($stock); Path='source'; VerifyExisting=$true}
Set-EnglishMenuAssets @($en)
if ($en.Hash -ne $hash -or $en.Path -ne [IO.Path]::GetFullPath($cached) -or -not $en.VerifyExisting -or
    $hash -in $en.ReplaceHashes -or $base -notin $en.ReplaceHashes -or $stock -notin $en.ReplaceHashes -or
    $alternate -notin $en.ReplaceHashes) { throw 'Failed to reuse or migrate the translated archive.' }

$English = $false
$jp = [pscustomobject]@{RelativePath=$asset; Hash=$stock; ReplaceHashes=@($base); Path='stock'; VerifyExisting=$false}
Set-EnglishMenuAssets @($jp)
if ($jp.Hash -ne $stock -or $jp.Path -ne 'stock' -or $jp.VerifyExisting -or $base -notin $jp.ReplaceHashes -or
    $hash -notin $jp.ReplaceHashes -or $alternate -notin $jp.ReplaceHashes) { throw 'Failed to restore Japanese.' }
