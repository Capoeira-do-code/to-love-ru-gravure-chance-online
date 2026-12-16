@echo off
setlocal
set "framework=%SystemRoot%\Microsoft.NET\Framework\v4.0.30319"
set "gameIcon=%~dp0ToLoveRu.ico"
set "channel=%~dp0ClientChannel.json"
if not "%~2"=="" set "channel=%~f2"
if not exist "%channel%" exit /b 1
for %%P in ("%~dp0..\..") do set "root=%%~fP"
set "output=%root%\To Love Ru.exe"
if not "%~1"=="" set "output=%~f1"
for %%P in ("%output%") do set "admin=%%~dpPTo Love Ru Admin.exe"
if /i "%output%"=="%admin%" (
    echo El nombre To Love Ru Admin.exe esta reservado para el servidor.
    exit /b 1
)
if not exist "%framework%\csc.exe" (
    echo Falta el compilador de .NET Framework de Windows.
    exit /b 1
)
rem Use the same channel for the launcher, release checks and Windows file properties.
rem Separate cmd processes started together can produce identical RANDOM sequences.
set "versionSource="
for /f %%G in ('powershell.exe -NoProfile -NonInteractive -Command "[Guid]::NewGuid().ToString()"') do set "versionSource=%TEMP%\TLR-version-%%G.cs"
if not defined versionSource exit /b 1
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $v=(Get-Content -LiteralPath $env:channel -Raw -Encoding UTF8 | ConvertFrom-Json).version; if ($v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+$') {exit 1}; $q=[char]34; $src='[assembly:System.Reflection.AssemblyFileVersion('+$q+$v+'.0'+$q+')] [assembly:System.Reflection.AssemblyInformationalVersion('+$q+$v+$q+')]'; $s=[IO.File]::Open($env:versionSource,'CreateNew','Write'); try {$s.Write([Text.Encoding]::ASCII.GetBytes($src),0,$src.Length)} finally {$s.Dispose()}"
if errorlevel 1 exit /b 1
rem Resolve the channel and output above from the caller's directory. Keep
rem compiler inputs relative to stay below cmd's 8191-character limit.
pushd "%~dp0" || (
    del /q "%versionSource%"
    exit /b 1
)
"%framework%\csc.exe" /nologo /codepage:65001 /target:winexe /platform:anycpu /optimize+ /out:"%output%" ^
    "%versionSource%" ^
    /win32icon:"%gameIcon%" /win32manifest:".\Display.manifest" ".\Display.cs" ".\DesktopTheme.cs" ^
    /reference:"%framework%\WPF\WindowsBase.dll" /reference:"%framework%\WPF\PresentationFramework.dll" ^
    /reference:"%framework%\WPF\PresentationCore.dll" /reference:"%framework%\System.Xaml.dll" ^
    /resource:".\Selectors.xaml",Selectors.xaml /resource:".\Panorama.png",Panorama.png ^
    /resource:".\PlayerEditor.xaml",PlayerEditor.xaml ".\PlayerEditor.cs" ".\ItemIcons.cs" ^
    /reference:"%framework%\System.Web.Extensions.dll" /reference:"%framework%\System.Windows.Forms.dll" ^
    /reference:"%framework%\System.IO.Compression.dll" /reference:"%framework%\System.Security.dll" ^
    /reference:"%framework%\System.Drawing.dll" /resource:".\SocialWindow.xaml",SocialWindow.xaml ".\SocialHub.cs" ^
    /resource:".\ShopWindow.xaml",ShopWindow.xaml ".\ShopWindow.cs" ^
    /reference:".\WebView2\Microsoft.Web.WebView2.Core.dll" /reference:".\WebView2\Microsoft.Web.WebView2.Wpf.dll" ^
    /resource:".\WebView2\Microsoft.Web.WebView2.Core.dll",Microsoft.Web.WebView2.Core.dll ^
    /resource:".\WebView2\Microsoft.Web.WebView2.Wpf.dll",Microsoft.Web.WebView2.Wpf.dll ^
    /resource:".\WebView2\x64.dll",loader.x64 /resource:".\WebView2\x86.dll",loader.x86 /resource:".\WebView2\arm64.dll",loader.arm64 ^
    /resource:".\WebView2\LICENSE.txt",WebView2.LICENSE.txt /resource:".\WebView2\NOTICE.txt",WebView2.NOTICE.txt ^
    /resource:".\..\player_club.html",player_club.html /resource:".\..\player_club.css",player_club.css ^
    /resource:".\..\player_club.js",player_club.js ".\ClubWindow.cs" ".\ClubPortrait.cs" ".\ClubLibrary.cs" ^
    /resource:".\..\fixtures\base-suit\badge.png",BaseSuit.png ^
    /resource:".\..\fixtures\base-suit\fabric.png",SuitFabric.png /resource:".\..\fixtures\base-suit\collar.png",SuitCollar.png ^
    /resource:".\..\player_club_local.js",player_club.local.js ^
    /resource:".\..\revival-resource-manifest.txt",SceneResources.txt /resource:".\..\player_club_3d.js",player_club.3d.js ".\ClubScene.cs" ^
    /resource:".\CoinShop.html",CoinShop.html ".\ShopRuntime.cs" ".\CoinShopWindow.cs" ^
    /resource:".\CardShareWindow.xaml",CardShareWindow.xaml ".\CardShareWindow.cs" ^
    /resource:"%channel%",ClientChannel.json ".\ClientUpdates.cs" ^
    /resource:".\GameClose.xaml",GameClose.xaml /resource:".\GameDocument.xaml",GameDocument.xaml ^
    /resource:".\OfflineProfile.xaml",OfflineProfile.xaml ".\OfflineProfile.cs" ".\OfflineSave.cs" ^
    /resource:".\Launcher.xaml",Launcher.xaml /resource:".\LauncherSettings.xaml",LauncherSettings.xaml ^
    /resource:".\ClientInfo.xaml",ClientInfo.xaml ^
    /resource:".\GravureChanceLogo.png",GravureChanceLogo.png ^
    /resource:".\Twilight.png",Twilight.png ^
    /resource:".\Meguro.jpg",Meguro.jpg /resource:".\ToLoveRu.png",ToLoveRu.png ^
    ".\Launcher.cs" ".\LauncherArtwork.cs" ".\LauncherSettings.cs" ".\GameWindow.cs" ".\WindowFrames.cs" ".\FolderPicker.cs"
set "compilerResult=%errorlevel%"
popd
del /q "%versionSource%"
if not "%compilerResult%"=="0" exit /b %compilerResult%
exit /b 0
