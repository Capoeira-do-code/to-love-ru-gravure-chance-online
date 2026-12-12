param(
    [Parameter(Mandatory = $true)][string]$StateRoot,
    [switch]$SkipServerDependencies,
    [switch]$RequireRemoteDependencies,
    [switch]$RequireBrowserDependencies,
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'
$state = [IO.Path]::GetFullPath($StateRoot)
$environment = Join-Path $state 'python'
$python = Join-Path $environment 'Scripts\python.exe'

# Keep stdout machine-readable for actions whose caller expects a JSON document.
function Show-SetupMessage {
    param([Parameter(ValueFromPipeline = $true)]$Message)
    process { if (-not $Quiet) { Write-Host $Message } }
}

function Test-Python([string]$Path) {
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    try {
        & $Path -B -c 'import sys, struct; sys.exit(sys.version_info < (3, 11) or struct.calcsize(''P'') != 8)' 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

function Test-ServerPackages {
    try {
        & $python -B -c 'from cryptography import x509; from PIL import Image; import msgpack, sys; sys.exit(not hasattr(x509.Certificate, ''not_valid_after_utc'') or Image.__version__ != ''12.1.1'')' 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

function Test-RemotePackages {
    try {
        & $python -B -c 'from websockets.sync.client import connect; import websockets,sys; sys.exit(websockets.__version__ != ''16.0'')' 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

function Test-BrowserPackages {
    try {
        & $python -B -c 'from google import protobuf; from PIL import Image; import grpc, typing_extensions, websockets, sys; sys.exit((protobuf.__version__, Image.__version__, grpc.__version__, websockets.__version__) != (''6.33.6'', ''12.1.1'', ''1.86.0'', ''16.0''))' 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

$installation = Split-Path -Parent $PSScriptRoot
if ((Split-Path (Split-Path $installation -Parent) -Leaf) -eq '.client-releases' -and
    (Split-Path $installation -Leaf) -match '^[0-9]+\.[0-9]+\.[0-9]+$') {
    $installation = Split-Path (Split-Path $installation -Parent) -Parent
}
$portableRuntime = Join-Path $installation 'runtime'
if (Test-Path -LiteralPath (Join-Path $portableRuntime 'portable.txt') -PathType Leaf) {
    $python = Join-Path $portableRuntime 'python\python.exe'
    if (-not (Test-Python $python) -or (-not $SkipServerDependencies -and -not (Test-ServerPackages)) -or
        ($RequireRemoteDependencies -and -not (Test-RemotePackages)) -or
        ($RequireBrowserDependencies -and -not (Test-BrowserPackages))) {
        throw "The Gravure bundle has an incomplete Python runtime: $python"
    }
    return $python
}

if (-not (Test-Python $python)) {
    $runtimeRoot = Join-Path $state 'python-runtime'
    $basePython = Join-Path $runtimeRoot 'python.exe'
    if (-not (Test-Python $basePython)) {
        $candidates = @()
        $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($launcher) {
            try {
                $candidates += @(& $launcher.Source -0p 2>$null | ForEach-Object {
                    if ($_ -match '([A-Za-z]:\\[^\r\n]+\\python\.exe)\s*$') { $Matches[1] }
                })
            } catch { }
        }
        $candidates += @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue |
            Where-Object { $_.Source -notlike '*\Microsoft\WindowsApps\python.exe' } |
            Select-Object -ExpandProperty Source)
        $basePython = $candidates | Where-Object { Test-Python $_ } | Select-Object -First 1
    }

    if (-not $basePython) {
        # Python.org publishes this checksum on the 3.14.10 release page.
        $url = 'https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.exe'
        $sha256 = '92480239264744FE0386A1BD8275786FEFA126E3129E56A68E22B52C73329965'
        $downloadDirectory = Join-Path $state 'installers'
        $null = New-Item -ItemType Directory -Path $downloadDirectory -Force
        $installer = Join-Path $downloadDirectory 'python-3.14.10-amd64.exe'
        if (-not (Test-Path -LiteralPath $installer -PathType Leaf) -or (Get-FileHash -LiteralPath $installer).Hash -ne $sha256) {
            Show-SetupMessage 'Downloading Python from Python.org...'
            $partial = "$installer.download"
            & curl.exe --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 15 --max-time 180 --output $partial $url
            if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial).Hash -ne $sha256) {
                throw 'Could not verify the official Python installer.'
            }
            Move-Item -LiteralPath $partial -Destination $installer -Force
        }
        Show-SetupMessage 'Installing the local Python runtime...'
        $installerArgs = @('/quiet', '/norestart', 'InstallAllUsers=0', ('TargetDir="{0}"' -f $runtimeRoot), 'Include_launcher=0',
            'AssociateFiles=0', 'PrependPath=0', 'Shortcuts=0', 'Include_pip=1', 'Include_test=0', 'Include_doc=0', 'Include_tcltk=0',
            '/log', ('"{0}"' -f (Join-Path $downloadDirectory 'python-install.log')))
        $process = Start-Process -FilePath $installer -ArgumentList $installerArgs -WindowStyle Hidden -Wait -PassThru
        $basePython = Join-Path $runtimeRoot 'python.exe'
        if ($process.ExitCode -notin @(0, 3010) -or -not (Test-Python $basePython)) {
            throw "The local Python installer failed. See $(Join-Path $downloadDirectory 'python-install.log')."
        }
    }

    $venvArguments = @('-m', 'venv')
    if (Test-Path -LiteralPath (Join-Path $environment 'pyvenv.cfg')) { $venvArguments += '--upgrade' }
    & $basePython @venvArguments $environment | Show-SetupMessage
    if ($LASTEXITCODE -ne 0 -or -not (Test-Python $python)) { throw 'Could not prepare the Python environment.' }
}

if ((-not $SkipServerDependencies -and -not (Test-ServerPackages)) -or
    ($RequireRemoteDependencies -and -not (Test-RemotePackages))) {
    Show-SetupMessage 'Installing the local server dependencies...'
    & $python -m pip --disable-pip-version-check install --only-binary=:all: -r (Join-Path $PSScriptRoot 'requirements-local.txt') | Show-SetupMessage
    if ($LASTEXITCODE -ne 0 -or -not (Test-ServerPackages) -or
        ($RequireRemoteDependencies -and -not (Test-RemotePackages))) { throw 'Could not install the local server requirements.' }
}

if ($RequireBrowserDependencies -and -not (Test-BrowserPackages)) {
    Show-SetupMessage 'Instalando los componentes para jugar en el navegador...'
    & $python -m pip --disable-pip-version-check install --only-binary=:all: -r (Join-Path $PSScriptRoot 'requirements-browser.txt') | Show-SetupMessage
    if ($LASTEXITCODE -ne 0 -or -not (Test-BrowserPackages)) { throw 'No se pudieron instalar los componentes del navegador.' }
}

$python
