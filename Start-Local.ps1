param(
    [string]$SdkRoot,
    [string]$ApkPath,
    [string]$TitleAssetsRoot,
    [string]$GameAssetsRoot,
    [string]$RecoveredAssetsRoot,
    [string]$StateRoot,
    [ValidatePattern('\A[0-9a-fA-F]{32}\z')][string]$GuestSlot,
    [ValidateRange(1, 65535)][int]$HostPort = 18443,
    [ValidateRange(5554, 5682)][int]$EmulatorPort = 5562,
    [switch]$Headless,
    [ValidateSet('Auto','Hardware','Software','FullHD')][string]$GraphicsMode = 'Auto',
    [ValidateRange(1024, 65535)][int]$BrowserControlPort,
    [ValidateRange(1, 2147483647)][int]$BrowserOwnerPid,
    [ValidateRange(1, 2147483647)][int]$ClientOwnerPid,
    [ValidateRange(1, 3155378975999999999)][long]$ClientOwnerStartTicks,
    [ValidatePattern('\A(?-i:[0-9a-f]{64})\z')][string]$LauncherBinding,
    [ValidateRange(1, 2147483647)][int]$ServerOwnerPid,
    [switch]$ServerOnly,
    [switch]$PreserveGuidedTutorial,
    [switch]$LocalPhotoPractice,
    [switch]$DisablePurchases,
    [switch]$DisableItemShop,
    [switch]$DisableFriendGacha,
    [switch]$DisableTicketExchange,
    [switch]$DisableSsrGacha,
    [switch]$AnimateHomeCharacter,
    [switch]$OfflineFreeShotCamera,
    [switch]$OfflinePanShotCamera,
    [switch]$BaseSuit,
    [ValidatePattern('\A(?:all|none|[0-9]{7}(?:,[0-9]{7})*)\z')][string]$SeasonalEvents = 'all',
    [switch]$IncludeTrainingEvents,
    [switch]$ClientOnly,
    [switch]$LocalPlayerTwo,
    [switch]$Offline,
    [switch]$SkipTutorial,
    [switch]$SkipGameplay,
    [switch]$UnlockQuests,
    [ValidateSet('list', 'save', 'collection', 'inventory', 'wallet', 'activities')][string]$OfflineProfileAction,
    [switch]$LiveCollection,
    [long]$CollectionPhoto,
    [switch]$CollectionLibrary,
    [int]$StoryEpisode,
    [int]$UnlockStory,
    [switch]$StopClient,
    [switch]$PrepareDataOnly,
    [switch]$PrepareServerDataOnly,
    [ValidateSet('list', 'create', 'save', 'delete', 'players', 'detail', 'history', 'template', 'rewards', 'save-rewards', 'item-shop', 'save-item-shop', 'gift')][string]$AdminAction,
    [switch]$RequireEnrollmentCode,
    [switch]$English,
    [string]$ImportGameBackup,
    [string]$ImportMenuAssets,
    [switch]$ResolveStateRoot,
    [string]$CertificateDir,
    [string]$RemoteServer,
    [string]$RemoteServerUrl,
    [switch]$LocalCompanion,
    [switch]$CheckRemoteServer,
    [ValidateRange(1, 65535)][int]$RemotePort = 443,
    [string]$RemoteCaPath,
    [ValidatePattern('\A[0-9]{1,3}(\.[0-9]{1,3}){3}\z')][string]$RemoteListenAddress,
    [string]$ReadyFile,
    [string]$StopFile,
    [string]$ServerLogDirectory,
    [switch]$OutputUtf8,
    [string]$ResourceBaseUrl,
    [string]$ResourceApk,
    [string]$ResourceFolder
)

$ErrorActionPreference = 'Stop'
if ($OutputUtf8) {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    $OutputEncoding = [Console]::OutputEncoding
}
$modeCount = [int]$ServerOnly.IsPresent + [int]$ClientOnly.IsPresent + [int]$StopClient.IsPresent +
    [int]$PrepareDataOnly.IsPresent + [int]$PrepareServerDataOnly.IsPresent +
    [int][bool]$AdminAction + [int][bool]$ImportGameBackup + [int][bool]$ImportMenuAssets +
    [int]$ResolveStateRoot.IsPresent + [int]$CheckRemoteServer.IsPresent + [int][bool]$OfflineProfileAction
if (($AdminAction -or $ServerOnly -or $PrepareServerDataOnly -or ($modeCount -eq 0 -and -not $Offline)) -and
    -not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'tools\run_local_server.ps1') -PathType Leaf)) {
    throw 'This distribution includes the client only. Use -Offline or connect to a server from the launcher.'
}
if ($modeCount -gt 1) { throw 'Select only one launcher mode.' }
if ($LauncherBinding -and (-not $ClientOnly -or $GuestSlot)) {
    throw 'LauncherBinding requires the online launcher and a lowercase SHA-256 digest.'
}
if ($RequireEnrollmentCode -and $AdminAction -ne 'create') {
    throw 'RequireEnrollmentCode requires AdminAction create.'
}
$prepareResources = $PrepareDataOnly -or $PrepareServerDataOnly
if (($ResourceApk -and $ResourceFolder) -or (($ResourceApk -or $ResourceFolder) -and (-not $prepareResources -or $ApkPath))) {
    throw 'Choose an APK or folder to import with -PrepareDataOnly or -PrepareServerDataOnly.'
}
if ($Offline -and ($modeCount -gt [int]$StopClient.IsPresent -or $TitleAssetsRoot -or $GameAssetsRoot -or $RecoveredAssetsRoot)) {
    throw 'Offline is a separate client mode and can only be combined with StopClient.'
}
$windowControl = [bool]$BrowserControlPort
$browserSession = $windowControl -and $modeCount -eq 0 -and -not $Offline
$clientSession = [bool]($ClientOwnerPid -or $ClientOwnerStartTicks)
if ($clientSession -and (-not ($ClientOnly -or ($Offline -and -not $StopClient)) -or
    -not ($ClientOwnerPid -and $ClientOwnerStartTicks -and $windowControl -and $Headless -and $ReadyFile -and $StopFile))) {
    throw 'Client ownership requires ClientOnly or Offline, both owner arguments, headless window control, ReadyFile and StopFile.'
}
if (($BrowserOwnerPid -and -not $browserSession) -or
    ($windowControl -and (-not $Headless -or -not $ReadyFile -or
        ($browserSession -and -not $StopFile) -or -not ($browserSession -or $ClientOnly -or ($Offline -and -not $StopClient))))) {
    throw 'Window control requires a headless client and a readiness file. The combined browser mode also requires a stop file.'
}
$resourceDownload = $prepareResources -and -not ($ResourceApk -or $ResourceFolder)
if (($ReadyFile -and (-not ($ServerOnly -or $ClientOnly -or $Offline -or $browserSession) -or $StopClient)) -or
    ($StopFile -and -not ($ServerOnly -or $browserSession -or $clientSession -or $resourceDownload))) {
    throw 'ReadyFile requires ServerOnly, ClientOnly, Offline or a browser session. StopFile requires an owned session, ServerOnly or resource download.'
}
if ($CertificateDir -and -not $ClientOnly) { throw 'CertificateDir requires ClientOnly.' }
if ($RemoteListenAddress -and (-not $ServerOnly -or $GuestSlot)) {
    throw 'RemoteListenAddress requires ServerOnly without a guest slot.'
}
if ($RemoteServerUrl -and ($RemoteServer -or $RemoteCaPath)) { throw 'Use an HTTPS server URL or a direct server with a CA certificate.' }
if (-not $RemoteServer -and ($RemoteCaPath -or $PSBoundParameters.ContainsKey('RemotePort'))) {
    throw 'Specify RemoteServer with RemotePort or RemoteCaPath.'
}
$remoteConnection = [bool]($RemoteServer -or $RemoteServerUrl)
if ($LocalCompanion) {
    $companionAddress = $null
    if (-not ($ClientOnly -or $StopClient) -or -not $RemoteServer -or
        -not [Net.IPAddress]::TryParse($RemoteServer, [ref]$companionAddress) -or
        $companionAddress.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or
        $companionAddress.ToString() -cne $RemoteServer) {
        throw 'LocalCompanion requires a direct IPv4 address and ClientOnly or StopClient.'
    }
    $addressBytes = $companionAddress.GetAddressBytes()
    if (-not ($addressBytes[0] -eq 10 -or ($addressBytes[0] -eq 172 -and $addressBytes[1] -ge 16 -and $addressBytes[1] -le 31) -or
        ($addressBytes[0] -eq 192 -and $addressBytes[1] -eq 168) -or
        ($addressBytes[0] -eq 100 -and $addressBytes[1] -ge 64 -and $addressBytes[1] -le 127))) {
        throw 'LocalCompanion requires a private LAN or VPN IPv4 address.'
    }
}
if ($CheckRemoteServer -and -not $remoteConnection) { throw 'CheckRemoteServer requires a remote server address.' }
if ($remoteConnection) {
    if ($CertificateDir -or $GuestSlot -or -not ($ClientOnly -or $StopClient -or $CheckRemoteServer)) {
        throw 'A remote server requires ClientOnly, StopClient or CheckRemoteServer.'
    }
    if ($PSBoundParameters.ContainsKey('HostPort')) { throw 'Use RemotePort for a remote server.' }
    if (($ClientOnly -or $CheckRemoteServer) -and $RemoteServer -and -not $RemoteCaPath) { throw 'Select the remote server CA certificate.' }
    if ($StopClient -and $RemoteCaPath) { throw 'Stopping a remote client only requires its server address and port.' }
    if ($RemoteServerUrl) {
        $serverOrigin = $null
        if ($RemoteServerUrl -notmatch '\Ahttps://[a-z0-9.-]+(?::[0-9]{1,5})?/?\z' -or
            -not [uri]::TryCreate($RemoteServerUrl, [UriKind]::Absolute, [ref]$serverOrigin) -or
            $serverOrigin.Port -lt 1 -or $serverOrigin.HostNameType -notin @([UriHostNameType]::Dns, [UriHostNameType]::IPv4)) {
            throw 'Enter an HTTPS server address with only its hostname and optional port.'
        }
        $RemoteServerUrl = 'https://' + $serverOrigin.IdnHost.ToLowerInvariant()
        if (-not $serverOrigin.IsDefaultPort) { $RemoteServerUrl += ':' + $serverOrigin.Port }
    } else {
        $RemoteServer = $RemoteServer.ToLowerInvariant()
        if ($RemoteServer.Length -gt 253 -or $RemoteServer -notmatch '\A[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\z') {
            throw 'RemoteServer must be an IPv4 address or DNS hostname.'
        }
    }
    $remoteArgs = if ($RemoteServerUrl) { @('--server-url', $RemoteServerUrl) }
        else { @('--host', $RemoteServer, '--port', $RemotePort) }
    if (-not $PSBoundParameters.ContainsKey('EmulatorPort')) { $EmulatorPort = 5568 }
}
if ($ServerLogDirectory -and -not $ServerOnly) { throw 'ServerLogDirectory requires ServerOnly.' }
if ($ServerOwnerPid -and (-not $ServerOnly -or -not $ReadyFile -or -not $StopFile)) {
    throw 'ServerOwnerPid requires ServerOnly, ReadyFile and StopFile.'
}
if ($PreserveGuidedTutorial -and -not $ServerOnly) { throw 'PreserveGuidedTutorial requires ServerOnly.' }
if (($SkipTutorial -or $SkipGameplay -or $UnlockQuests) -and (-not $Offline -or $StopClient)) {
    throw 'Progress shortcuts require an Offline launch. Connected changes require server administration.'
}
if ($LocalPhotoPractice -and ($Offline -or ($modeCount -gt 0 -and -not $ServerOnly))) {
    throw 'LocalPhotoPractice requires a local server.'
}
if (($DisablePurchases -or $DisableItemShop -or $DisableFriendGacha -or $DisableTicketExchange -or $DisableSsrGacha) -and
    ($Offline -or ($modeCount -gt 0 -and -not $ServerOnly))) {
    throw 'Purchase settings require a local server.'
}
if ($AnimateHomeCharacter -and $modeCount -gt 0 -and -not $ClientOnly) {
    throw 'AnimateHomeCharacter requires a game client.'
}
if ($OfflineFreeShotCamera -and (-not $Offline -or $StopClient -or $OfflineProfileAction)) {
    throw 'OfflineFreeShotCamera requires an Offline launch.'
}
if ($OfflinePanShotCamera -and (-not $Offline -or $StopClient -or $OfflineProfileAction)) {
    throw 'OfflinePanShotCamera requires an Offline launch.'
}
if ($PSBoundParameters.ContainsKey('SeasonalEvents') -and
    ($Offline -or ($modeCount -gt 0 -and -not $ServerOnly))) {
    throw 'SeasonalEvents requires a local server.'
}
if ($IncludeTrainingEvents -and $modeCount -gt 0 -and -not $ServerOnly) {
    throw 'IncludeTrainingEvents requires Offline or a local server.'
}
if ($English -and $modeCount -gt 0 -and -not ($ServerOnly -or $ClientOnly -or $OfflineProfileAction)) {
    throw 'English is available for the game, Offline profile editor and local server.'
}
if ($GuestSlot -and ($Offline -or ($modeCount -gt 0 -and -not ($ServerOnly -or $ClientOnly -or $StopClient)))) {
    throw 'GuestSlot requires the local server or the original client.'
}
if ($LocalPlayerTwo -and ($GuestSlot -or $Offline -or -not ($ClientOnly -or $StopClient))) {
    throw 'LocalPlayerTwo requires ClientOnly or StopClient without GuestSlot or Offline.'
}
if (-not $PSBoundParameters.ContainsKey('EmulatorPort')) {
    if ($LocalPlayerTwo) { $EmulatorPort = 5570 }
    elseif ($Offline) { $EmulatorPort = 5566 }
}
if ($windowControl -and $BrowserControlPort -in @($HostPort, $EmulatorPort, ($EmulatorPort + 1))) {
    throw 'Window control requires a different port from the game server and Android.'
}

$project = [IO.Path]::GetFullPath($PSScriptRoot).TrimEnd('\')
# Versioned client scripts keep using the installation's SDK and APKs.
$installation = $project
if ((Split-Path (Split-Path $project -Parent) -Leaf) -eq '.client-releases' -and
    (Split-Path $project -Leaf) -match '^[0-9]+\.[0-9]+\.[0-9]+$') {
    $installation = Split-Path (Split-Path $project -Parent) -Parent
}
$portableRuntime = Join-Path $installation 'runtime'
$portable = Test-Path -LiteralPath (Join-Path $portableRuntime 'portable.txt') -PathType Leaf
if ($portable -and -not $SdkRoot) { $SdkRoot = Join-Path $portableRuntime 'sdk' }
$defaultState = Join-Path $env:LOCALAPPDATA $(if ($portable) { 'Gravure' } else { 'TolograLocal' })
if (-not $StateRoot) {
    $verifiedState = 'E:\tologra-local-android'
    if (-not $portable -and (Test-Path -LiteralPath "$verifiedState\device\avd\GravureLocal.ini" -PathType Leaf) -and
        (Test-Path -LiteralPath "$verifiedState\device\avd\GravureLocal.avd\config.ini" -PathType Leaf)) {
        $StateRoot = $verifiedState
    } else { $StateRoot = $defaultState }
}
$state = [IO.Path]::GetFullPath($StateRoot)
if ($state -eq $installation -or $state.StartsWith("$installation\", [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a state directory outside the project.'
}
if ($ResolveStateRoot) { return $state }

# Keep child temporary files on the selected state volume for this invocation.
$launcherTemp = [IO.Directory]::CreateDirectory((Join-Path $state 'temp')).FullName
$callerTemp = [Environment]::GetEnvironmentVariable('TEMP', 'Process')
$callerTmp = [Environment]::GetEnvironmentVariable('TMP', 'Process')
$preparationMutex = $null
$preparationHeld = $false
try {
    [Environment]::SetEnvironmentVariable('TEMP', $launcherTemp, 'Process')
    [Environment]::SetEnvironmentVariable('TMP', $launcherTemp, 'Process')

    if ($browserSession) {
        $controller = [IO.Directory]::CreateDirectory((Join-Path $state 'controller')).FullName
        try {
            # Hold the same lock as the desktop launcher until Android has saved and stopped.
            $browserLock = [IO.File]::Open((Join-Path $controller 'launcher.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
        } catch [IO.IOException] {
            throw 'Close the other To Love Ru window or stop the other web session.'
        }
    }

    $pythonInstaller = Join-Path $project 'tools\install_local_python.ps1'
    if ($CheckRemoteServer) {
        $python = & $pythonInstaller -StateRoot $state -Quiet -SkipServerDependencies -RequireRemoteDependencies:([bool]$RemoteServerUrl)
        $checkArgs = $remoteArgs + @('--discover-locale')
        if ($RemoteCaPath) { $checkArgs += @('--ca', $RemoteCaPath) }
        & $python -B (Join-Path $project 'tools\remote_client.py') @checkArgs
        exit $LASTEXITCODE
    }
    function Resolve-GamePackages([string]$PythonExecutable, [switch]$NeedStock, [switch]$NeedRevival,
            [switch]$PreferRecoveredAssets, [switch]$RevivalImportOnly,
            [switch]$StartupEnglish, [switch]$StartupOnline) {
        $resourceArgs = @('-X', 'utf8', '-B', (Join-Path $project 'tools\prepare_game_resources.py'), '--state-root', $state)
        if ($ResourceBaseUrl) { $resourceArgs += @('--resource-base-url', $ResourceBaseUrl) }
        if ($OutputUtf8) { $resourceArgs += '--report-progress' }
        if ($StopFile) { $resourceArgs += @('--stop-file', $StopFile) }
        if ($ResourceApk) { $resourceArgs += @('--import-apk', $ResourceApk) }
        if ($ResourceFolder) { $resourceArgs += @('--import-folder', $ResourceFolder) }
        if ($RevivalImportOnly) { $resourceArgs += '--import-revival-only' }
        if ($NeedStock) {
            $resourceArgs += '--need-stock'
            if ($ApkPath -and -not $Offline) { $resourceArgs += @('--stock-apk', $ApkPath) }
        }
        if ($NeedRevival) {
            $resourceArgs += '--need-revival'
            if ($ApkPath -and ($Offline -or $OfflineProfileAction)) { $resourceArgs += @('--revival-apk', $ApkPath) }
        }
        if ($PreferRecoveredAssets) { $resourceArgs += '--prefer-recovered-assets' }
        if ($StartupEnglish) { $resourceArgs += '--startup-english' }
        if ($StartupOnline) { $resourceArgs += '--startup-online' }
        $result = & $PythonExecutable @resourceArgs
        if ($LASTEXITCODE -ne 0 -or -not $result) {
            if ($StopFile -and [IO.File]::Exists($StopFile)) { return [pscustomobject]@{ cancelled = $true } }
            if (-not ($ResourceApk -or $ResourceFolder)) {
                [Console]::Error.WriteLine('RESOURCE_IMPORT_REQUIRED')
            }
            throw 'Open Settings and select a compatible APK or game files folder.'
        }
        return (ConvertFrom-Json -InputObject $result)
    }

    # Match install_android_tools.ps1 without downloading tools for an existing device.
    if (-not $SdkRoot -and ($StopClient -or ($OfflineProfileAction -in 'collection','wallet','activities' -and $LiveCollection))) {
        $defaultSdk = Join-Path $env:LOCALAPPDATA 'Android\Sdk'
        $siblingSdk = Join-Path (Split-Path $installation -Parent) 'fitness-challenge\.tools\android-build\sdk'
        $SdkRoot = @((Join-Path $state 'sdk'), $env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, $defaultSdk, $siblingSdk) |
            Where-Object { $_ -and (Test-Path -LiteralPath (Join-Path $_ 'emulator\emulator.exe') -PathType Leaf) -and
                (Test-Path -LiteralPath (Join-Path $_ 'platform-tools\adb.exe') -PathType Leaf) } | Select-Object -First 1
    }

    $englishRoot = Join-Path $state 'localization\en\v80'
    if ($OfflineProfileAction) {
        $python = & $pythonInstaller -StateRoot $state -Quiet
        $revivalApk = (Resolve-GamePackages $python -NeedRevival).revival
        if ($OfflineProfileAction -eq 'collection') {
            $viewerArgs = @('-B', (Join-Path $project 'tools\offline_collection.py'),
                '--directory', (Join-Path $state 'offline-device'), '--revival-apk', $revivalApk)
            if ($English) { $viewerArgs += '--english' }
            if ($CollectionPhoto) { $viewerArgs += @('--photo', [string]$CollectionPhoto) }
            if ($CollectionLibrary) { $viewerArgs += '--library' }
            if ($StoryEpisode) { $viewerArgs += @('--story-episode', [string]$StoryEpisode) }
            if ($UnlockStory) { $viewerArgs += @('--unlock-story', [string]$UnlockStory) }
            if ($LiveCollection) {
                if (-not $SdkRoot) { throw 'No existing Android SDK was found for the live Offline collection.' }
                $viewerArgs += @('--adb', (Join-Path $SdkRoot 'platform-tools\adb.exe'), '--serial', "emulator-$EmulatorPort")
            }
            & $python @viewerArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not open the Offline collection.' }
            return
        }
        $editorArgs = @('-B', (Join-Path $project 'tools\offline_profile.py'), $OfflineProfileAction,
            '--directory', (Join-Path $state 'offline-device'), '--revival-apk', $revivalApk)
        if ($OfflineProfileAction -in 'wallet','activities' -and $LiveCollection) {
            if (-not $SdkRoot) { throw 'No existing Android SDK was found for the live Offline wallet.' }
            $editorArgs += @('--adb', (Join-Path $SdkRoot 'platform-tools\adb.exe'), '--serial', "emulator-$EmulatorPort")
        }
        if ($English) { $editorArgs += '--english' }
        if ($OfflineProfileAction -eq 'list') { & $python @editorArgs }
        else { [Console]::In.ReadToEnd() | & $python @editorArgs }
        if ($LASTEXITCODE -ne 0) { throw 'The Offline profile editor did not finish.' }
        return
    }
    if ($AdminAction) {
        . (Join-Path $project 'tools\run_local_admin.ps1')
        return
    }

    function Get-ControlFilePath([string]$Path) {
        if ($Path -notmatch '^[A-Za-z]:[\\/]') { throw 'Control files require absolute paths on a local drive.' }
        $resolved = [IO.Path]::GetFullPath($Path)
        if (-not [IO.Directory]::Exists([IO.Path]::GetDirectoryName($resolved)) -or [IO.Directory]::Exists($resolved)) {
            throw "Expected a control file in an existing directory: $Path"
        }
        return $resolved
    }

    function Initialize-LocalTitleData([string]$PythonExecutable) {
        $titleArgs = @('-B', (Join-Path $project 'tools\prepare_local_data.py'), '--state-root', $state)
        if ($ResourceBaseUrl) {
            Write-Host 'Comprobando la caché y el origen configurado de los recursos archivados...'
            $titleArgs += @('--resource-base-url', $ResourceBaseUrl)
        }
        if ($StopFile) { $titleArgs += @('--stop-file', $StopFile) }
        $prepared = & $PythonExecutable @titleArgs
        if ($StopFile -and ($prepared -ceq '{"cancelled":true}' -or [IO.File]::Exists($StopFile))) {
            return [pscustomobject]@{ cancelled = $true }
        }
        if ($LASTEXITCODE -ne 0 -or -not $prepared -or -not (Test-Path -LiteralPath $prepared -PathType Container)) {
            throw 'Could not prepare the archived client data.'
        }
        return $prepared
    }

    function Initialize-RecoveredData([string]$PythonExecutable) {
        $prepared = & $PythonExecutable -B (Join-Path $project 'tools\recover_revival_assets.py') --state-root $state --revival-apk $revivalApk
        if ($LASTEXITCODE -ne 0 -or -not $prepared -or -not (Test-Path -LiteralPath $prepared -PathType Container)) {
            throw 'Could not recover the game resources from the verified Revival APK.'
        }
        return $prepared
    }

    if ($prepareResources) {
        $manualResourceImport = [bool]($ResourceApk -or $ResourceFolder)
        if ($StopFile) { $StopFile = Get-ControlFilePath $StopFile }
        function Test-ResourcePreparationCancelled([switch]$WorkerCancelled) {
            if ($WorkerCancelled -or ($StopFile -and [IO.File]::Exists($StopFile))) {
                [Console]::Error.WriteLine('GRAVURE_RESOURCE_CANCELLED')
                return $true
            }
            return $false
        }

        if (Test-ResourcePreparationCancelled) { return }
        $python = & $pythonInstaller -StateRoot $state -SkipServerDependencies:($manualResourceImport -or $PrepareServerDataOnly)
        if (Test-ResourcePreparationCancelled) { return }
        $prepared = Resolve-GamePackages $python -NeedStock:(-not ($manualResourceImport -or $PrepareServerDataOnly)) `
            -NeedRevival:(-not $manualResourceImport) -RevivalImportOnly:($manualResourceImport -and $PrepareServerDataOnly) `
            -StartupEnglish:($PrepareDataOnly -and -not $manualResourceImport -and -not $ApkPath)
        if (Test-ResourcePreparationCancelled -WorkerCancelled:([bool]$prepared.cancelled)) { return }
        if ($PrepareServerDataOnly) {
            if (-not $prepared.revival) { throw 'Could not find the verified Revival v014 APK.' }
            Write-Output "APK Revival verificado en $($prepared.revival)"
            return
        }
        if ($manualResourceImport) {
            if ($prepared.stock) { Write-Output "APK original verificado en $($prepared.stock)" }
            if ($prepared.revival) { Write-Output "APK Revival verificado en $($prepared.revival)" }
            if ($prepared.resourceRoot) {
                Write-Output "Recursos disponibles $($prepared.resourcesPresent)/$($prepared.resourceTotal). Añadidos $($prepared.resourcesAdded)."
                Write-Output "Carpeta de recursos $($prepared.resourceRoot)"
            }
            return
        }
        $revivalApk = $prepared.revival
        try { Initialize-RecoveredData $python }
        catch {
            if (Test-ResourcePreparationCancelled) { return }
            throw
        }
        if (Test-ResourcePreparationCancelled) { return }
        if ($ResourceBaseUrl -and $ResourceBaseUrl.TrimEnd('/') -cnotmatch '/(resources/v1|releases/download/resources-v1)$') {
            # Older title-only mirrors may still offer the optional archival set.
            try { $titlePreparation = Initialize-LocalTitleData $python }
            catch {
                if (Test-ResourcePreparationCancelled) { return }
                Write-Warning 'The game files are ready. The download source did not provide the optional title screen files.'
            }
            if (Test-ResourcePreparationCancelled -WorkerCancelled:([bool]$titlePreparation.cancelled)) { return }
        }
        return
    }

    if ($ImportMenuAssets) {
        . (Join-Path $project 'tools\local_menu_assets.ps1')
        Import-LocalMenuAssets -SourceRoot $ImportMenuAssets -GameAssetsRoot (Join-Path $state 'data\game-assets')
        return
    }

    if ($ImportGameBackup) {
        . (Join-Path $project 'tools\local_menu_assets.ps1')
        $backup = Get-Item -LiteralPath $ImportGameBackup
        if ($backup.PSIsContainer -or $backup.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'Choose a local Android backup file.'
        }

        $dataRoot = Resolve-MenuImportDirectory (Join-Path $state 'data') -AllowMissing
        [void][IO.Directory]::CreateDirectory($dataRoot)
        $stage = Join-Path $dataRoot ('.game-backup-' + [guid]::NewGuid().ToString('N'))
        [void][IO.Directory]::CreateDirectory($stage)
        try {
            $python = & $pythonInstaller -StateRoot $state -SkipServerDependencies
            $summary = & $python -B (Join-Path $project 'tools\extract_local_game_backup.py') `
                --backup $backup.FullName --destination $stage
            if ($LASTEXITCODE -ne 0 -or -not $summary) { throw 'Could not recover the game files from the backup.' }
            $details = ConvertFrom-Json -InputObject $summary
            $menuPaths = @('menu/cycmn_data.lzs', 'menu/cyhome_data.lzs')
            foreach ($relative in $menuPaths) {
                $file = Get-Item -LiteralPath (Join-Path $stage $relative) -ErrorAction SilentlyContinue
                if ($file) { Assert-MenuArchive $file }
            }

            $destination = Resolve-MenuImportDirectory (Join-Path $dataRoot 'recovered-assets') -AllowMissing
            $gatePath = Join-Path $dataRoot '.game-backup.lock'
            $null = Get-MenuImportAttributes $gatePath
            $gate = [IO.File]::Open($gatePath, 'OpenOrCreate', 'ReadWrite', 'None')
            try {
                if (-not [IO.Directory]::Exists($destination)) {
                    [IO.Directory]::Move($stage, $destination)
                    $imported = $details.fileCount
                } else {
                    $pending = @(foreach ($source in (Get-ChildItem -LiteralPath $stage -Recurse -File -Force)) {
                        $relative = $source.FullName.Substring($stage.Length + 1)
                        $target = Join-Path $destination $relative
                        $parent = Resolve-MenuImportDirectory ([IO.Path]::GetDirectoryName($target)) -AllowMissing
                        $attributes = Get-MenuImportAttributes $target
                        if ($null -eq $attributes) {
                            [PSCustomObject]@{ Source = $source.FullName; Target = $target; Parent = $parent }
                        } elseif (($attributes -band [IO.FileAttributes]::Directory) -or
                            (Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $source.FullName).Hash) {
                            throw "The recovered folder already contains a different file at $relative. The existing file was kept."
                        }
                    })
                    foreach ($file in $pending) {
                        [void][IO.Directory]::CreateDirectory($file.Parent)
                        [IO.File]::Move($file.Source, $file.Target)
                    }
                    $imported = $pending.Count
                }
            } finally { $gate.Dispose() }

            Write-Output "Recursos examinados $($details.fileCount). Archivos agregados $imported."
            Write-Output "Copia recuperada en $destination"
            foreach ($relative in $menuPaths) {
                if (-not [IO.File]::Exists((Join-Path $destination $relative)) -and
                    -not [IO.File]::Exists((Join-Path (Join-Path $dataRoot 'game-assets') $relative))) {
                    Write-Output "Sigue faltando $relative"
                }
            }
        } finally {
            $resolvedStage = [IO.Path]::GetFullPath($stage)
            $stagePrefix = $dataRoot.TrimEnd('\') + '\.game-backup-'
            if ($resolvedStage.StartsWith($stagePrefix, [StringComparison]::OrdinalIgnoreCase) -and
                [IO.Directory]::Exists($resolvedStage)) {
                [IO.Directory]::Delete($resolvedStage, $true)
            }
        }
        return
    }

    function Publish-ReadyFile([string]$Path, [hashtable]$Payload) {
        $temporary = Join-Path ([IO.Path]::GetDirectoryName($Path)) ('.ready-' + [guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [IO.File]::WriteAllText($temporary, ($Payload | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
            # Publish only a complete document, and leave a pre-existing marker untouched.
            [IO.File]::Move($temporary, $Path)
        } finally {
            [IO.File]::Delete($temporary)
        }
    }

    if ($ReadyFile) {
        $ReadyFile = Get-ControlFilePath $ReadyFile
        if ([IO.File]::Exists($ReadyFile)) { throw "ReadyFile already exists: $ReadyFile" }
    }
    $sessionOwner = $null
    $ownerPid = if ($ClientOwnerPid) { $ClientOwnerPid } elseif ($ServerOwnerPid) { $ServerOwnerPid } else { $BrowserOwnerPid }
    if ($ownerPid) {
        $sessionOwner = Get-Process -Id $ownerPid -ErrorAction SilentlyContinue
        if (-not $sessionOwner) { return }
        # Open the handle before polling so the instance stays bound to this process.
        try {
            $null = $sessionOwner.Handle
            if ($clientSession -and ($sessionOwner.HasExited -or
                $sessionOwner.StartTime.ToUniversalTime().Ticks -ne $ClientOwnerStartTicks)) { return }
        } catch {
            if ($clientSession) { return }
            throw
        }
    }

    function Test-StopRequested {
        return ($StopFile -and [IO.File]::Exists($StopFile)) -or ($sessionOwner -and $sessionOwner.HasExited)
    }

    if ($StopFile) {
        $StopFile = Get-ControlFilePath $StopFile
        if ($StopFile -eq $ReadyFile) { throw 'ReadyFile and StopFile must be different paths.' }
        if (Test-StopRequested) { return }
    }

    $launcher = Join-Path $project 'tools\start_local_android.ps1'
    $deviceFolder = if ($Offline) { 'offline-device' } elseif ($LocalPlayerTwo) { 'player-two-device' } else { 'device' }
    $deviceState = Join-Path $state $deviceFolder
    $remoteDeviceId = $null
    if ($remoteConnection) {
        $remoteAddress = if ($RemoteServerUrl) { $RemoteServerUrl } else { "${RemoteServer}:$RemotePort" }
        if ($LocalCompanion) {
            if ($ClientOnly) {
                # Only a verified server published for this state may reuse its local Android identity.
                try {
                    $companionReady = [IO.File]::ReadAllText((Join-Path $state 'controller\server-ready.json')) | ConvertFrom-Json
                    $companionProcess = Get-Process -Id ([int]$companionReady.serverPid) -ErrorAction Stop
                    $companionTicks = $companionProcess.StartTime.ToUniversalTime().Ticks.ToString([Globalization.CultureInfo]::InvariantCulture)
                    $companionCa = [IO.Path]::GetFullPath((Join-Path $companionReady.certificateDir 'ca.pem'))
                    $companionLocale = if ($English) { 'en' } else { 'ja' }
                    if ($companionReady.listenAddress -cne $RemoteServer -or $companionReady.hostPort -ne $RemotePort -or
                        $companionReady.locale -cne $companionLocale -or $companionProcess.HasExited -or
                        $companionReady.serverStartTicks -cne $companionTicks -or
                        -not [string]::Equals($companionCa, [IO.Path]::GetFullPath($RemoteCaPath), [StringComparison]::OrdinalIgnoreCase) -or
                        -not (Get-NetTCPConnection -State Listen -LocalAddress $RemoteServer -LocalPort $RemotePort `
                            -OwningProcess $companionProcess.Id -ErrorAction SilentlyContinue)) {
                        throw 'The server does not match the active To Love Ru Admin settings.'
                    }
                } catch {
                    throw "Could not verify the local server at ${remoteAddress}: $($_.Exception.Message)"
                }
            }
        } else {
            $hasher = [Security.Cryptography.SHA256]::Create()
            try {
                $endpointBytes = [Text.Encoding]::ASCII.GetBytes($remoteAddress)
                $remoteDeviceId = [BitConverter]::ToString($hasher.ComputeHash($endpointBytes)).Replace('-', '').Substring(0, 32).ToLowerInvariant()
            } finally { $hasher.Dispose() }
            $deviceState = Join-Path $state "remote\$remoteDeviceId\$deviceFolder"
        }
    }
    if ($GuestSlot) {
        $GuestSlot = $GuestSlot.ToLowerInvariant()
        $deviceState = Join-Path $state "guests\$GuestSlot\device"
    }
    $deviceArgs = @{
        StateRoot = $deviceState
        GraphicsMode = $GraphicsMode
        HostPort = $HostPort
        EmulatorPort = $EmulatorPort
    }
    if ($Offline) { $deviceArgs.Offline = $true }
    if ($windowControl) {
        $deviceArgs.BrowserControlPort = $BrowserControlPort
        $deviceArgs.HideAndroidKeyboard = -not $browserSession
    }
    if ($LocalPlayerTwo) {
        $deviceArgs.LocalPlayerTwo = $true
        $deviceArgs.SharedStateRoot = $state
    }
    if ($remoteDeviceId) {
        $deviceArgs.SharedStateRoot = $state
        $deviceArgs.RemoteDeviceId = $remoteDeviceId
    }
    if ($GuestSlot) {
        $deviceArgs.SharedStateRoot = $state
        $deviceArgs.GuestSlot = $GuestSlot
    }
    if ($StopClient) {
        if ($Offline) {
            $snapshotPython = if ($portable) { Join-Path $portableRuntime 'python\python.exe' }
                else { Join-Path $state 'python\Scripts\python.exe' }
            if (Test-Path -LiteralPath $snapshotPython -PathType Leaf) { $deviceArgs.ProgressPython = $snapshotPython }
        }
        if (-not $SdkRoot) { throw 'No existing Android SDK was found for stopping the managed client.' }
        & $launcher @deviceArgs -SdkRoot $SdkRoot -Stop
        return
    }

    $fixedHostPort = $PSBoundParameters.ContainsKey('HostPort') -or [bool]$RemoteListenAddress
    if ($fixedHostPort -and -not ($ClientOnly -or $Offline) -and
        (Get-NetTCPConnection -State Listen -LocalPort $HostPort -ErrorAction SilentlyContinue | Where-Object {
            -not $RemoteListenAddress -or $_.LocalAddress -in @($RemoteListenAddress, '0.0.0.0', '::')
        })) {
        throw "Port $HostPort is already in use. Open the launcher or select another port with -HostPort."
    }
    if ($ClientOnly -and $remoteConnection) {
        if ($RemoteCaPath) {
            $RemoteCaPath = (Resolve-Path -LiteralPath $RemoteCaPath).ProviderPath
            $caFile = Get-Item -LiteralPath $RemoteCaPath
            if ($caFile.PSIsContainer -or $caFile.Length -gt 16384) { throw 'Select a single server CA PEM certificate.' }
        }
    } elseif ($ClientOnly) {
        if (-not $CertificateDir) { throw 'ClientOnly requires the local server CertificateDir.' }
        $CertificateDir = (Resolve-Path -LiteralPath $CertificateDir).ProviderPath
        if (-not (Test-Path -LiteralPath (Join-Path $CertificateDir 'ca.pem') -PathType Leaf)) {
            throw "Local server CA missing: $CertificateDir"
        }
        if (-not (Get-NetTCPConnection -State Listen -LocalAddress '127.0.0.1' -LocalPort $HostPort -ErrorAction SilentlyContinue)) {
            throw "Start the local HTTPS server on 127.0.0.1:$HostPort before launching the game."
        }
    }

    $restoreOfflineLanguage = $Offline -and (Test-Path -LiteralPath (Join-Path $deviceState 'english-assets.flag') -PathType Leaf)
    # A partial custom import can still use the verified login calendar archive.
    $needsRecovery = ($English -or $restoreOfflineLanguage -or -not ($Offline -or $ServerOnly))
    # Player one and two share the preparation tools and immutable data, then run independently.
    $preparationHash = [Security.Cryptography.SHA256]::Create()
    try {
        $preparationKey = [BitConverter]::ToString($preparationHash.ComputeHash(
            [Text.Encoding]::UTF8.GetBytes($state.TrimEnd('\').ToLowerInvariant())))
    } finally { $preparationHash.Dispose() }
    $preparationMutex = [Threading.Mutex]::new($false, "Local\GravurePreparation-$preparationKey")
    try {
        if ($clientSession) {
            $preparationDeadline = [datetime]::UtcNow.AddMinutes(10)
            do {
                if (Test-StopRequested) { return }
                $preparationHeld = $preparationMutex.WaitOne(250)
            } until ($preparationHeld -or [datetime]::UtcNow -ge $preparationDeadline)
        } else {
            $preparationHeld = $preparationMutex.WaitOne([TimeSpan]::FromMinutes(10))
        }
    }
    catch [Threading.AbandonedMutexException] { $preparationHeld = $true }
    if (-not $preparationHeld) { throw 'The other client is still preparing shared game files.' }
    if ($clientSession -and (Test-StopRequested)) { return }
    $python = & $pythonInstaller -StateRoot $state -RequireRemoteDependencies:([bool]$RemoteServerUrl) -RequireBrowserDependencies:$windowControl
    if ($clientSession -and (Test-StopRequested)) { return }
    $englishCatalog = Join-Path $englishRoot 'catalog.json'
    $requiredEnglish = @($englishCatalog, (Join-Path $englishRoot 'message\msg_System.lzs'),
        (Join-Path $englishRoot 'adv\Plot.lzs'))
    function Test-ServerEnglishPrepared {
        # A standalone server only consumes the catalog. Keep the two
        # companion archives required by ClientOnly, which also checks and
        # prepares its own menu and native files when first connecting.
        $digests = @(
            'f15d0830cffd527d3771e8e8f5d7276c026ed6a0f052a7385da720c1dd5bb549',
            'de93c3a6aef50bc7135dfb4e7f580ce6875508c7feed90761812d4afa959d56a',
            '20f04f382ddff2136f8c9d2f7132565a34e3e3f6b5aef481bdb6e781ca43a4e4'
        )
        for ($i = 0; $i -lt $requiredEnglish.Count; $i++) {
            $file = Get-Item -LiteralPath $requiredEnglish[$i] -ErrorAction SilentlyContinue
            if (-not $file -or $file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $digests[$i]) { return $false }
        }
        return $true
    }
    function Test-ConnectedEnglishPrepared {
        $stockRoot = Join-Path $state 'localization\stock'
        $connectedEnglishFiles = $requiredEnglish + @(
            (Join-Path $englishRoot 'built_in\title.lzs'), (Join-Path $stockRoot 'built_in\title.lzs'),
            (Join-Path $englishRoot 'built_in\built_in.lzs'), (Join-Path $stockRoot 'built_in\built_in.lzs'),
            (Join-Path $englishRoot 'bg\bg06.lzs'), (Join-Path $englishRoot 'menu\cycmn_data.lzs'),
            (Join-Path $englishRoot 'menu\cygacha_data.lzs'), (Join-Path $englishRoot 'native\stock\libspsys.so'),
            (Join-Path $stockRoot 'native\stock\libspsys.so')
        )
        $originalLogin = Join-Path $state 'data\recovered-assets\login\login.lzs'
        if ((Test-Path -LiteralPath $originalLogin -PathType Leaf) -and
            (Get-FileHash -LiteralPath $originalLogin -Algorithm SHA256).Hash -eq 'a12ca4e2cc7d7be01fafa69c9dbea626930e3818e99f31ab9b8ae0ce66a4e316') {
            $connectedEnglishFiles += Join-Path $englishRoot 'login\login.lzs'
        }
        foreach ($path in $connectedEnglishFiles) {
            $file = Get-Item -LiteralPath $path -ErrorAction SilentlyContinue
            if (-not $file -or $file.PSIsContainer -or $file.Length -le 0 -or
                ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                return $false
            }
        }
        return $true
    }

    $preferRecoveredAssets = $ClientOnly -and -not $RecoveredAssetsRoot -and
        (-not $English -or (Test-ConnectedEnglishPrepared))
    # Keep manual APK imports, servers and existing English installations independent of the optional downloads.
    $startupOnline = $ClientOnly -and -not ($RecoveredAssetsRoot -or $ApkPath)
    $startupEnglish = $English -and -not $ApkPath -and (
        ($startupOnline -and -not $preferRecoveredAssets) -or
        ($Offline -and (-not [IO.File]::Exists($englishCatalog) -or
            -not [IO.File]::Exists((Join-Path $state 'localization\offline-catalog\v24\cache-v2\english\libktsys.so')))))
    $packages = Resolve-GamePackages $python -NeedRevival -NeedStock:(-not ($Offline -or $ServerOnly)) `
        -PreferRecoveredAssets:$preferRecoveredAssets -StartupEnglish:$startupEnglish -StartupOnline:$startupOnline
    if ($packages.cancelled) { return }
    $revivalApk = $packages.revival
    if (-not $ServerOnly) { $ApkPath = if ($Offline) { $revivalApk } else { $packages.stock } }
    if (($browserSession -or $ServerOnly -or $clientSession) -and (Test-StopRequested)) { return }
    if ($remoteConnection) {
        $relayScript = Join-Path $project 'tools\remote_client.py'
        $locale = if ($English) { 'en' } else { 'ja' }
        $checkArgs = $remoteArgs + @('--locale', $locale)
        if ($RemoteCaPath) { $checkArgs += @('--ca', $RemoteCaPath) }
        & $python -B $relayScript @checkArgs
        if ($LASTEXITCODE -ne 0) { throw "Could not connect to $remoteAddress. See the server details above." }
    }
    function Confirm-GuestSlot([string]$LocalCertificateDir) {
        $slotCheck = @('-B', (Join-Path $project 'tools\game_transport.py'),
            '--certificate-dir', $LocalCertificateDir, '--port', $HostPort, '--guest-slot', $GuestSlot)
        & $python @slotCheck
        if ($LASTEXITCODE -ne 0) { throw 'The local server does not match the selected account.' }
    }
    if ($ClientOnly -and $GuestSlot) { Confirm-GuestSlot $CertificateDir }
    $offlineAssetsPrepared = $false
    $offlinePrepared = $false
    $preparedRoot = $packages.resourceRoot
    if ($Offline) {
        # A fresh Offline installation already needs Revival. Extract its pinned
        # resources before checking the prebuilt catalog so it can be reused now.
        if ($needsRecovery -and -not [IO.Directory]::Exists((Join-Path $state 'data\recovered-assets'))) {
            $preparedRoot = Initialize-RecoveredData $python
        }
        $cacheArgs = @('-B', (Join-Path $project 'tools\offline_launch_cache.py'), '--state-root', $state)
        if ($needsRecovery) { $cacheArgs += '--check-resources' }
        if ($English) { $cacheArgs += '--english' }
        if ($AnimateHomeCharacter) { $cacheArgs += '--animate-home' }
        if ($IncludeTrainingEvents) { $cacheArgs += '--include-training-events' }
        $cacheResult = & $python @cacheArgs
        $offlineAssetsPrepared = $LASTEXITCODE -eq 0 -and $cacheResult -cin @('ready', 'gameplay')
        $offlinePrepared = $LASTEXITCODE -eq 0 -and $cacheResult -ceq 'ready'
        if ($offlinePrepared) { Write-Host 'Reused the verified offline catalog and game files.' }
        elseif ($offlineAssetsPrepared) { Write-Host 'Reused the verified offline assets. Updating the game library.' }
    }
    $serverEnglishPrepared = $ServerOnly -and $English -and (Test-ServerEnglishPrepared)
    if ($serverEnglishPrepared) { Write-Host 'Reused the verified English server catalog.' }
    if ($needsRecovery -and -not ($offlineAssetsPrepared -or $serverEnglishPrepared)) {
        if (-not $preparedRoot) { $preparedRoot = Initialize-RecoveredData $python }
        if (-not $Offline -and -not $RecoveredAssetsRoot) { $RecoveredAssetsRoot = $preparedRoot }
    }
    if ($clientSession -and (Test-StopRequested)) { return }
    if ($English -and -not ($offlineAssetsPrepared -or $serverEnglishPrepared)) {
        if ($ClientOnly -and -not $remoteConnection -and ($requiredEnglish | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })) {
            throw 'Start the English local server to prepare the English game data.'
        }
        if (-not $ClientOnly) {
            Write-Host 'Preparing English catalog and message files...'
        }
        $prepareConnectedClient = $ClientOnly -and -not (Test-ConnectedEnglishPrepared)
        if ($prepareConnectedClient -and -not $revivalApk) {
            $donor = Resolve-GamePackages $python -NeedRevival
            if ($donor.cancelled) { return }
            $revivalApk = $donor.revival
        }
        if (-not $ClientOnly -or $prepareConnectedClient) {
            $translationArgs = @('-B', (Join-Path $project 'tools\revival_english.py'),
                '--state-root', $state, '--revival-apk', $revivalApk)
            if (-not ($ServerOnly -or $Offline)) { $translationArgs += @('--stock-apk', $ApkPath) }
            & $python @translationArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the English game data.' }
        }
        if ($requiredEnglish | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) }) {
            throw 'Start the English local server to prepare the English game data.'
        }
        if ($Offline) {
            & $python -B (Join-Path $project 'tools\revival_offline_catalog_native.py') --state-root $state --revival-apk $revivalApk --english-catalog $englishCatalog --with-help --with-quest-text
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the offline English catalog.' }
        }
    }
    if ($English) { $deviceArgs.English = $true }
    if ($AnimateHomeCharacter) { $deviceArgs.AnimateHomeCharacter = $true }
    # Only the owned launcher window supplies the desktop shop bridge.
    # BrowserControlPort is shared with browser sessions and is insufficient.
    if ($clientSession) { $deviceArgs.DesktopShop = $true }
    $shopEdition = if ($English) { 'english-' + (Split-Path -Leaf $englishRoot) } else { 'stock' }
    $shopRelease = if ($clientSession) { 'v3' } else { 'v2' }
    if ($Offline) {
        $shopMenu = Join-Path $state "localization\connected-item-shop\$shopRelease\$shopEdition\menu\cycmn_data.lzs"
        if (-not $offlineAssetsPrepared -or -not (Test-Path -LiteralPath $shopMenu -PathType Leaf)) {
            $itemShopArgs = @('-B', (Join-Path $project 'tools\revival_connected_item_shop.py'), '--state-root', $state)
            if ($clientSession) { $itemShopArgs += '--desktop-shop' }
            if (-not $English) { $itemShopArgs += @('--revival-apk', $revivalApk) }
            if ($English) { $itemShopArgs += @('--english-archive', (Join-Path $englishRoot 'menu\cycmn_data.lzs')) }
            & $python @itemShopArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Item Shop action.' }
        }
        if (-not $English -and -not $offlineAssetsPrepared) {
            & $python -B (Join-Path $project 'tools\revival_offline_catalog_native.py') --state-root $state --revival-apk $revivalApk --stock-cache
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the offline catalog cache.' }
        }
        $deviceArgs.ReuseOfflineCatalog = $true
        $gameplayArgs = @('-B', (Join-Path $project 'tools\revival_offline_gameplay_fix.py'),
            '--state-root', $state, '--revival-apk', $revivalApk)
        if ($AnimateHomeCharacter) { $gameplayArgs += '--animate-home' }
        if ($IncludeTrainingEvents) {
            $gameplayArgs += '--include-training-events'
            $deviceArgs.IncludeTrainingEvents = $true
        }
        if ($English) {
            $gameplayArgs += @('--english-library', (Join-Path $englishRoot 'native\offline\libspsys.so'),
                '--preview-catalog', $englishCatalog)
        }
        if (-not $offlinePrepared) {
            & $python @gameplayArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the offline gameplay fixes.' }
        }
        if ($OfflineFreeShotCamera -or $OfflinePanShotCamera) {
            # The optional camera builds on the verified cache even on first use.
            $shotArgs = @('-B', (Join-Path $project 'tools\offline_shot_camera.py'), '--state-root', $state)
            if ($English) { $shotArgs += '--english' }
            if ($AnimateHomeCharacter) { $shotArgs += '--animate-home' }
            if ($IncludeTrainingEvents) { $shotArgs += '--include-training-events' }
            if ($OfflinePanShotCamera) { $shotArgs += '--pan' }
            & $python @shotArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Offline Shot camera.' }
            if ($OfflinePanShotCamera) { $deviceArgs.OfflinePanShotCamera = $true }
            else { $deviceArgs.OfflineFreeShotCamera = $true }
        }
        $deviceArgs.FixOfflineTutorial = $true
        $deviceArgs.ProgressPython = $python
        if ($SkipTutorial -or $SkipGameplay -or $UnlockQuests) {
            $deviceArgs.SkipTutorial = [bool]$SkipTutorial
            $deviceArgs.SkipGameplay = [bool]$SkipGameplay
            $deviceArgs.UnlockQuests = [bool]$UnlockQuests
        }
    } elseif (-not $ServerOnly) {
        $connectedArgs = @('-B', (Join-Path $project 'tools\prepare_connected_client.py'),
            '--state-root', $state, '--stock-apk', $ApkPath)
        if ($AnimateHomeCharacter) { $connectedArgs += '--animate-home' }
        if ($clientSession) { $connectedArgs += '--desktop-shop' }
        if ($English) { $connectedArgs += @('--english-root', $englishRoot) }
        & $python @connectedArgs
        if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the connected game files.' }
        if ($English) { $deviceArgs.ProgressPython = $python }
        $deviceArgs.FixConnectedResults = $true
        $deviceArgs.FixConnectedRegistrationDate = $true
    }
    if ($BaseSuit -and -not $ServerOnly) {
        # Compose the clothing tile with the already selected language and shop layout.
        $suitCache = Join-Path $state 'localization\base-suit\v2'
        $suitMenu = Join-Path $state "localization\connected-item-shop\$shopRelease-suit-v2\$shopEdition\menu\cycmn_data.lzs"
        if (-not ([IO.File]::Exists($suitMenu) -and [IO.File]::Exists("$suitCache\active\co\co33.lzs") -and
                  [IO.File]::Exists("$suitCache\original\co\co33.lzs"))) {
            $suitArgs = @('-B', (Join-Path $project 'tools\base_suit.py'), '--state-root', $state, '--edition', $shopEdition)
            if ($clientSession) { $suitArgs += '--desktop-shop' }
            if ($revivalApk) { $suitArgs += @('--revival-apk', $revivalApk) }
            & $python @suitArgs
            if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Base suit.' }
        }
        $deviceArgs.BaseSuit = $true
    }
    if (-not $ServerOnly) {
        if ($clientSession -and (Test-StopRequested)) { return }
        $SdkRoot = & (Join-Path $project 'tools\install_android_tools.ps1') -StateRoot $state -SdkRoot $SdkRoot
        $deviceArgs.SdkRoot = $SdkRoot
        if ($TitleAssetsRoot) { $deviceArgs.TitleAssetsRoot = $TitleAssetsRoot }
        if ($GameAssetsRoot) { $deviceArgs.GameAssetsRoot = $GameAssetsRoot }
        if ($RecoveredAssetsRoot) { $deviceArgs.RecoveredAssetsRoot = $RecoveredAssetsRoot }
    }
    $preparationMutex.ReleaseMutex()
    $preparationHeld = $false

    function Stop-ManagedClient([Diagnostics.Process]$ExpectedProcess) {
        $stopArgs = @{}
        if ($Offline) { $stopArgs.ProgressPython = $python }
        foreach ($name in 'SdkRoot', 'StateRoot', 'EmulatorPort', 'HostPort', 'Offline', 'GuestSlot', 'RemoteDeviceId', 'SharedStateRoot', 'LocalPlayerTwo') {
            if ($deviceArgs.ContainsKey($name)) { $stopArgs[$name] = $deviceArgs[$name] }
        }
        if ($ExpectedProcess) {
            if ($ExpectedProcess.HasExited) { return }
            $stopArgs.ExpectedEmulatorPid = $ExpectedProcess.Id
        }
        & $launcher @stopArgs -Stop
    }

    function Get-ClientReadyPayload([int]$EmulatorProcessId) {
        $payload = @{ adbPath = (Join-Path $SdkRoot 'platform-tools\adb.exe'); serial = "emulator-$EmulatorPort" }
        if ($windowControl) {
            if (-not $EmulatorProcessId) {
                $consoleListener = Get-NetTCPConnection -State Listen -LocalPort $EmulatorPort -LocalAddress '127.0.0.1' |
                    Select-Object -First 1
                $EmulatorProcessId = $consoleListener.OwningProcess
            }
            $controlListener = Get-NetTCPConnection -State Listen -LocalPort $BrowserControlPort -LocalAddress '127.0.0.1' -ErrorAction SilentlyContinue |
                Where-Object OwningProcess -EQ $EmulatorProcessId
            if (-not $EmulatorProcessId -or -not $controlListener) {
                throw 'The managed Android process did not open its local window control port.'
            }
            $payload.locale = if ($English) { 'en' } else { 'ja' }
            $payload.offline = [bool]$Offline
            $payload.emulatorPid = $EmulatorProcessId
            $payload.controlPort = $BrowserControlPort
            $payload.pythonPath = $python
        }
        $payload
    }

    function Start-ManagedClient([string]$CaPath, [string]$ClientReadyFile, [ref]$DesktopEmulator) {
        $previousListener = Get-NetTCPConnection -State Listen -LocalPort $EmulatorPort -ErrorAction SilentlyContinue
        $process = $null
        try {
            & $launcher @deviceArgs -ApkPath $ApkPath -CaPath $CaPath -Headless:$Headless
            if ($DesktopEmulator) {
                $payload = Get-ClientReadyPayload
                $process = Get-Process -Id $payload.emulatorPid -ErrorAction SilentlyContinue
                if (-not $process) { throw 'The managed Android process stopped before window control was ready.' }
                $null = $process.Handle
                if ($process.HasExited) { throw 'The managed Android process stopped before window control was ready.' }
                $DesktopEmulator.Value = $process
            } elseif ($ClientReadyFile) {
                Publish-ReadyFile $ClientReadyFile (Get-ClientReadyPayload)
            }
        } catch {
            try {
                if (-not $previousListener -and (Get-NetTCPConnection -State Listen -LocalPort $EmulatorPort -ErrorAction SilentlyContinue)) {
                    try { Stop-ManagedClient $process } catch { Write-Warning ('Could not stop the partially launched client. ' + $_.Exception.Message) }
                }
            } finally {
                if ($process) { $process.Dispose() }
            }
            throw
        }
    }

    function Wait-DesktopClient([Diagnostics.Process]$DesktopEmulator) {
        $desktopReadyPublished = $false
        try {
            if ((Test-StopRequested) -or $DesktopEmulator.HasExited) { return }
            Publish-ReadyFile $ReadyFile (Get-ClientReadyPayload $DesktopEmulator.Id)
            $desktopReadyPublished = $true
            while (-not $DesktopEmulator.HasExited) {
                if (Test-StopRequested) { return }
                Start-Sleep -Milliseconds 250
            }
        } finally {
            try {
                if ($DesktopEmulator.HasExited -and -not (Test-StopRequested)) {
                    [Console]::Error.WriteLine('GRAVURE_GAME_EXITED')
                }
                Stop-ManagedClient $DesktopEmulator
            } finally {
                if ($desktopReadyPublished) { [IO.File]::Delete($ReadyFile) }
                $DesktopEmulator.Dispose()
            }
        }
    }

    if ($ClientOnly -and ($remoteConnection -or $LauncherBinding)) {
        if ($clientSession -and (Test-StopRequested)) { return }
        # A local bound session uses the same relay protocol as LAN and HTTPS.
        # Select this transport only after resolving the original local AVD,
        # so the launcher still opens the player's existing connected save.
        if (-not $remoteConnection) {
            $relayScript = Join-Path $project 'tools\remote_client.py'
            $remoteAddress = "127.0.0.1:$HostPort"
            $remoteArgs = @('--host', '127.0.0.1', '--port', $HostPort)
            $RemoteCaPath = Join-Path $CertificateDir 'ca.pem'
            $locale = if ($English) { 'en' } else { 'ja' }
        }
        $relayPrefix = Join-Path $launcherTemp ('remote-' + [guid]::NewGuid().ToString('N'))
        $relayReady = "$relayPrefix.json"
        $relayHandoff = "$relayPrefix.owner"
        $relayCa = "$relayPrefix.pem"
        $relayUnavailable = if ($clientSession -and $remoteConnection -and -not $LocalCompanion) {
            # Share the unique desktop ReadyFile stem without changing its payload.
            $statusPath = Get-ControlFilePath ([IO.Path]::ChangeExtension($ReadyFile, '.relay-unavailable'))
            if ($statusPath -eq $ReadyFile -or $statusPath -eq $StopFile -or [IO.File]::Exists($statusPath)) {
                throw 'The remote relay requires its own unused status file.'
            }
            $statusPath
        }
        $relay = $null
        $desktopEmulator = $null
        $remoteDeviceStarted = $false
        $relayAssigned = $false
        try {
            if ($RemoteCaPath) { [IO.File]::Copy($RemoteCaPath, $relayCa) }
            $relayArgs = @('-B', ('"{0}"' -f $relayScript)) + $remoteArgs + @(
                '--ca', ('"{0}"' -f $relayCa), '--locale', $locale, '--parent-pid', $PID,
                '--ready', ('"{0}"' -f $relayReady), '--handoff', ('"{0}"' -f $relayHandoff))
            if ($LauncherBinding) { $relayArgs += @('--binding', $LauncherBinding) }
            if ($relayUnavailable) {
                $relayArgs += @('--status-file', ('"{0}"' -f $relayUnavailable))
            }
            $relay = Start-Process -FilePath $python -ArgumentList $relayArgs -PassThru -WindowStyle Hidden `
                -WorkingDirectory $launcherTemp
            $deadline = [datetime]::UtcNow.AddSeconds(25)
            while (-not [IO.File]::Exists($relayReady)) {
                if ($clientSession -and (Test-StopRequested)) { return }
                if ($relay.HasExited -or [datetime]::UtcNow -gt $deadline) {
                    if ([IO.File]::Exists($relayReady)) { break }
                    throw "Could not reach $remoteAddress."
                }
                Start-Sleep -Milliseconds 100
            }
            $relayStatus = [IO.File]::ReadAllText($relayReady) | ConvertFrom-Json
            if ($relayStatus.error) { throw $relayStatus.error }
            $deviceArgs.HostPort = [int]$relayStatus.port
            if ($deviceArgs.HostPort -lt 1 -or $deviceArgs.HostPort -gt 65535) { throw 'The remote relay returned an invalid port.' }
            if ($clientSession) {
                if (Test-StopRequested) { return }
                Start-ManagedClient $relayCa -DesktopEmulator ([ref]$desktopEmulator)
            } else {
                Start-ManagedClient $relayCa
            }
            $remoteDeviceStarted = $true
            if ($clientSession -and (Test-StopRequested)) { return }
            if ($relay.HasExited) { throw 'The remote server relay stopped during startup.' }
            $relayEmulatorPid = if ($desktopEmulator) { $desktopEmulator.Id } else {
                Get-NetTCPConnection -State Listen -LocalPort $EmulatorPort -LocalAddress '127.0.0.1' |
                    Select-Object -First 1 -ExpandProperty OwningProcess
            }
            if (-not $relayEmulatorPid) { throw 'The managed Android process stopped before the relay was ready.' }
            [IO.File]::WriteAllText("$relayHandoff.tmp", [string]$relayEmulatorPid, [Text.Encoding]::ASCII)
            [IO.File]::Move("$relayHandoff.tmp", $relayHandoff)
            $deadline = [datetime]::UtcNow.AddSeconds(5)
            while ([IO.File]::Exists($relayReady) -and -not $relay.HasExited -and [datetime]::UtcNow -lt $deadline) {
                if ($clientSession -and (Test-StopRequested)) { return }
                Start-Sleep -Milliseconds 100
            }
            if ($relay.HasExited -or [IO.File]::Exists($relayReady)) { throw 'The remote server relay could not attach to the game.' }
            if ($ReadyFile -and -not $clientSession) {
                Publish-ReadyFile $ReadyFile (Get-ClientReadyPayload $relayEmulatorPid)
            }
            $relayAssigned = $true
        } finally {
            if ($remoteDeviceStarted -and -not $relayAssigned) {
                try { Stop-ManagedClient $desktopEmulator } catch { Write-Warning $_.Exception.Message }
                finally { if ($desktopEmulator) { $desktopEmulator.Dispose() } }
            }
            if (-not $relayAssigned -and $relay -and -not $relay.HasExited) {
                if (-not [IO.File]::Exists($relayHandoff)) {
                    [IO.File]::WriteAllText("$relayHandoff.tmp", '0', [Text.Encoding]::ASCII)
                    [IO.File]::Move("$relayHandoff.tmp", $relayHandoff)
                }
                [void]$relay.WaitForExit(6000)
                if (-not $relay.HasExited) {
                    Stop-Process -InputObject $relay -ErrorAction SilentlyContinue
                    $relayChild = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($relay.Id)" | Where-Object {
                        $_.CommandLine -and $_.CommandLine.Contains($relayScript) -and $_.CommandLine.Contains($relayReady)
                    } | Select-Object -First 1
                    if ($relayChild) { Stop-Process -Id $relayChild.ProcessId -ErrorAction SilentlyContinue }
                }
            }
            [IO.File]::Delete($relayCa)
            [IO.File]::Delete("$relayHandoff.tmp")
            if (-not $relayAssigned) {
                [IO.File]::Delete($relayReady)
                [IO.File]::Delete("$relayPrefix.tmp")
                [IO.File]::Delete($relayHandoff)
                if ($relayUnavailable) { [IO.File]::Delete($relayUnavailable) }
            }
        }
        if ($clientSession) {
            try { Wait-DesktopClient $desktopEmulator }
            finally {
                if ($relayUnavailable -and $relay.HasExited) {
                    [IO.File]::Delete($relayUnavailable)
                }
            }
        }
        return
    }
    if ($ClientOnly -or $Offline) {
        $caPath = if ($ClientOnly) { Join-Path $CertificateDir 'ca.pem' } else { '' }
        if ($clientSession) {
            if (Test-StopRequested) { return }
            $desktopEmulator = $null
            Start-ManagedClient $caPath -DesktopEmulator ([ref]$desktopEmulator)
            Wait-DesktopClient $desktopEmulator
        } else {
            Start-ManagedClient $caPath $ReadyFile
        }
        return
    }

    . (Join-Path $project 'tools\run_local_server.ps1')
} finally {
    if ($preparationHeld) { $preparationMutex.ReleaseMutex() }
    if ($preparationMutex) { $preparationMutex.Dispose() }
    if ($sessionOwner) { $sessionOwner.Dispose() }
    if ($browserLock) { $browserLock.Dispose() }
    [Environment]::SetEnvironmentVariable('TEMP', $callerTemp, 'Process')
    [Environment]::SetEnvironmentVariable('TMP', $callerTmp, 'Process')
}
