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
"%framework%\csc.exe" /nologo /codepage:65001 /target:winexe /platform:anycpu /optimize+ /out:"%output%" ^
    /win32icon:"%gameIcon%" /win32manifest:"%~dp0Display.manifest" "%~dp0Display.cs" "%~dp0DesktopTheme.cs" ^
    /reference:"%framework%\WPF\WindowsBase.dll" /reference:"%framework%\WPF\PresentationFramework.dll" ^
    /reference:"%framework%\WPF\PresentationCore.dll" /reference:"%framework%\System.Xaml.dll" ^
    /resource:"%~dp0Selectors.xaml",Selectors.xaml /resource:"%~dp0Panorama.png",Panorama.png ^
    /resource:"%~dp0PlayerEditor.xaml",PlayerEditor.xaml "%~dp0PlayerEditor.cs" "%~dp0ItemIcons.cs" ^
    /reference:"%framework%\System.Web.Extensions.dll" /reference:"%framework%\System.Windows.Forms.dll" ^
    /reference:"%framework%\System.IO.Compression.dll" /reference:"%framework%\System.Security.dll" ^
    /reference:"%framework%\System.Drawing.dll" /resource:"%~dp0SocialWindow.xaml",SocialWindow.xaml "%~dp0SocialHub.cs" ^
    /resource:"%~dp0ShopWindow.xaml",ShopWindow.xaml "%~dp0ShopWindow.cs" ^
    /reference:"%~dp0WebView2\Microsoft.Web.WebView2.Core.dll" /reference:"%~dp0WebView2\Microsoft.Web.WebView2.Wpf.dll" ^
    /resource:"%~dp0WebView2\Microsoft.Web.WebView2.Core.dll",Microsoft.Web.WebView2.Core.dll ^
    /resource:"%~dp0WebView2\Microsoft.Web.WebView2.Wpf.dll",Microsoft.Web.WebView2.Wpf.dll ^
    /resource:"%~dp0WebView2\x64.dll",loader.x64 /resource:"%~dp0WebView2\x86.dll",loader.x86 /resource:"%~dp0WebView2\arm64.dll",loader.arm64 ^
    /resource:"%~dp0WebView2\LICENSE.txt",WebView2.LICENSE.txt /resource:"%~dp0WebView2\NOTICE.txt",WebView2.NOTICE.txt ^
    /resource:"%~dp0..\player_club.html",player_club.html /resource:"%~dp0..\player_club.css",player_club.css ^
    /resource:"%~dp0..\player_club.js",player_club.js "%~dp0ClubWindow.cs" ^
    /resource:"%~dp0..\fixtures\base-suit\badge.png",BaseSuit.png ^
    /resource:"%~dp0CoinShop.html",CoinShop.html "%~dp0ShopRuntime.cs" "%~dp0CoinShopWindow.cs" ^
    /resource:"%~dp0CardShareWindow.xaml",CardShareWindow.xaml "%~dp0CardShareWindow.cs" ^
    /resource:"%channel%",ClientChannel.json "%~dp0ClientUpdates.cs" ^
    /resource:"%~dp0GameClose.xaml",GameClose.xaml /resource:"%~dp0GameDocument.xaml",GameDocument.xaml ^
    /resource:"%~dp0OfflineProfile.xaml",OfflineProfile.xaml "%~dp0OfflineProfile.cs" ^
    /resource:"%~dp0Launcher.xaml",Launcher.xaml /resource:"%~dp0LauncherSettings.xaml",LauncherSettings.xaml ^
    /resource:"%~dp0ClientInfo.xaml",ClientInfo.xaml ^
    /resource:"%~dp0GravureChanceLogo.png",GravureChanceLogo.png ^
    /resource:"%~dp0Twilight.png",Twilight.png ^
    /resource:"%~dp0Meguro.jpg",Meguro.jpg /resource:"%~dp0ToLoveRu.png",ToLoveRu.png ^
    "%~dp0Launcher.cs" "%~dp0LauncherArtwork.cs" "%~dp0LauncherSettings.cs" "%~dp0GameWindow.cs" "%~dp0WindowFrames.cs" "%~dp0FolderPicker.cs"
if errorlevel 1 exit /b %errorlevel%
exit /b 0
