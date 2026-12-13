# In a fresh powershell.exe -STA process, exercise only the embedded views.
# Never show the launcher window. Its Loaded handler would initialize real services.
param(
    [string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot),
    [string]$OutputDirectory = (Join-Path $env:TEMP ('TLR-LauncherUI-' + [Guid]::NewGuid().ToString('N')))
)
$ErrorActionPreference = 'Stop'
$null = [IO.Directory]::CreateDirectory($OutputDirectory)
$env:TLR_THEME_DIRECTORY = Join-Path $OutputDirectory 'theme'
$env:TLR_DISABLE_UPDATES = '1'
Add-Type -AssemblyName WindowsBase,PresentationCore,PresentationFramework,System.Web.Extensions
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Join-Path $BuildDirectory 'To Love Ru.exe')))
$app = [Windows.Application]::new()
$app.ShutdownMode = 'OnExplicitShutdown'
$instance = [Reflection.BindingFlags]'Instance,NonPublic,Public'
$static = [Reflection.BindingFlags]'Static,NonPublic,Public'

function Read-LauncherView([string]$Name) {
    $stream = $assembly.GetManifestResourceStream("$Name.xaml")
    try { return [Windows.Markup.XamlReader]::Load($stream) }
    finally { $stream.Dispose() }
}
function Save-LauncherView($Window, [string]$Name, [int]$Width, [int]$Height) {
    $visual = $Window.Content
    $visual.Background = $Window.Background
    $visual.Measure([Windows.Size]::new($Width, $Height))
    $visual.Arrange([Windows.Rect]::new(0, 0, $Width, $Height))
    $visual.UpdateLayout()
    $null = $visual.Dispatcher.Invoke([Windows.Threading.DispatcherPriority]::ApplicationIdle, [Action]{})
    $visual.UpdateLayout()
    $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($Width, $Height, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($visual)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $stream = [IO.File]::Create((Join-Path $OutputDirectory "$Name.png"))
    try { $encoder.Save($stream) } finally { $stream.Dispose() }
}
function Invoke-NoteLink([string]$Name) {
    $button = $notes.FindName($Name)
    if ($button.Visibility -ne 'Visible') { throw "Missing $Name" }
    $button.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Primitives.ButtonBase]::ClickEvent))
}
function Assert-NotesPage([string]$Name) {
    foreach ($section in 'LatestRelease','OlderReleases','CreditsSection') {
        $expected = if ($section -eq $Name) { 'Visible' } else { 'Collapsed' }
        if ($notes.FindName($section).Visibility -ne $expected) {
            throw "Unexpected visibility of $section on $Name."
        }
    }
}

$app.Resources.MergedDictionaries.Add((Read-LauncherView 'Selectors'))
$theme = $assembly.GetType('DesktopTheme')
$theme.GetMethod('Initialize', $static).Invoke($null, @($app))
$theme.GetMethod('SetStudio', $static).Invoke($null, @($true))
$window = Read-LauncherView 'Launcher'
$app.Resources.MergedDictionaries.Add($window.Resources)
$type = $assembly.GetType('Launcher')
$launcher = [Activator]::CreateInstance($type, @($window, [string[]]@('-PlayOffline','-StateRoot',$OutputDirectory,'-HostPort','20222')))
$arguments = $type.GetField('restartArguments', $instance).GetValue($launcher)
if ($arguments -contains '-PlayOffline' -or $arguments -notcontains $OutputDirectory -or $arguments -notcontains '20222') {
    throw 'Updating must preserve launcher preferences and return to Home without starting a game.'
}
$action = $window.FindName('ClientUpdate')
if ($action.Visibility -ne 'Collapsed') { throw 'Unexpected update without a newer release.' }
$type.GetField('initialized', $instance).SetValue($launcher, $true)
$refresh = $type.GetMethod('RefreshUpdateAction', $instance)
$assembly.GetType('ClientUpdates').GetField('availableVersion', $static).SetValue($null, '1.2.3')
$refresh.Invoke($launcher, @())
if (!$action.IsEnabled -or $action.Visibility -ne 'Visible' -or $window.FindName('UpdateLabel').Text -ne 'Update') {
    throw 'Missing update action for an available package.'
}
$type.GetField('readyVersion', $instance).SetValue($launcher, '1.2.3')
$online = $type.GetField('online', $instance).GetValue($launcher)
$online.Owned = $true
$refresh.Invoke($launcher, @())
if ($action.IsEnabled) { throw 'An update must never close a running session.' }
$online.Owned = $false
$refresh.Invoke($launcher, @())
if (!$action.IsEnabled -or $window.FindName('UpdateLabel').Text -ne 'Restart & update') {
    throw 'A verified client must offer a launcher restart.'
}

# Fixture text and art all come from the assembly or these synthetic values.
foreach ($name in 'ClubOpen','ClubBrowse','ClubShop','OnlineStart','OfflineStart','SocialOpen','ProfileOpen','FilesOpen','SettingsOpen','GameplayOpen') {
    $window.FindName($name).IsEnabled = $true
}
$window.FindName('OnlineStart').Tag = 'Preferred'
$window.FindName('OfflineStart').Tag = $null
$window.FindName('ClubBrowse').Content = 'Profile'
$window.FindName('ClubShop').Visibility = 'Visible'
$window.FindName('SocialGlyph').Text = [char]0xE8BD
$window.FindName('SocialTitle').Text = 'Sakura'
$window.FindName('SocialDetail').Text = '1 player online   /   11 min played'
$window.FindName('Account').Text = 'Sakura   /   Lv. 1'
$window.FindName('OnlineDescription').Text = 'toloveru.fitnessapp.win'
$window.FindName('RecoveryStatus').Text = 'Game files imported'
$window.FindName('FooterStatus').Text = 'Version 1.2.3 is ready.'
Save-LauncherView $window 'studio' 1042 713
if ($window.FindName('OfflineStart').ActualWidth -lt 150 -or $action.ActualWidth -lt 95 -or
    $action.ActualWidth -gt 220 -or $action.ActualHeight -gt 44 -or $window.FindName('Cover').ActualHeight -lt 400) {
    throw 'Play or update button is clipped.'
}
$layout = $type.GetMethod('LayoutHome', $instance)
$online.Owned = $true
$layout.Invoke($launcher, @())
$refresh.Invoke($launcher, @())
$window.FindName('OnlineCaption').Text = 'Resume _online'
$window.FindName('OnlineStatus').Text = 'In game'
$window.FindName('OnlineStop').IsEnabled = $true
$window.FindName('FooterStatus').Text = 'Playing online'
Save-LauncherView $window 'active' 1042 713
if ($window.FindName('OnlineSession').ActualHeight -lt 45 -or $action.IsEnabled -or !$action.ToolTip) {
    throw 'Keep the session and explain why an update cannot restart yet.'
}
$online.Owned = $false
$layout.Invoke($launcher, @())
$refresh.Invoke($launcher, @())
$window.FindName('FooterStatus').Text = 'Version 1.2.3 is ready.'

$settingsType = $assembly.GetType('LauncherSettings')
$notes = Read-LauncherView 'ClientInfo'
$settingsType.GetMethod('ConfigureReleaseNotes', $static).Invoke($null, @($notes))
Assert-NotesPage 'LatestRelease'
if ($notes.FindName('ReleaseVersion').Text -cne $window.FindName('VersionNumber').Text) {
    throw 'The latest release notes must match the installed launcher version.'
}
Save-LauncherView $notes 'latest' 638 599
Invoke-NoteLink 'OlderNotes'
Assert-NotesPage 'OlderReleases'
$versions = $notes.FindName('OlderReleases').Children | Where-Object { $_ -is [Windows.Controls.DockPanel] } |
    ForEach-Object { $_.Children[0].Text }
if ($versions -notcontains 'v1.0.5' -or $versions -contains $notes.FindName('ReleaseVersion').Text) {
    throw 'The archive should retain 1.0.5 and exclude the latest version.'
}
Save-LauncherView $notes 'archive' 638 599
Invoke-NoteLink 'BackToLatest'
Assert-NotesPage 'LatestRelease'
Invoke-NoteLink 'Credits'
Assert-NotesPage 'CreditsSection'
Save-LauncherView $notes 'credits' 638 599
Invoke-NoteLink 'BackToLatest'
Assert-NotesPage 'LatestRelease'

$settings = Read-LauncherView 'LauncherSettings'
$settings.FindName('DesktopTheme').SelectedIndex = 1
$settings.FindName('SettingsVersion').Content = $window.FindName('VersionNumber').Text
$settings.FindName('SettingsTabs').SelectedIndex = 2
$camera = $settings.FindName('OfflineFreeShotCamera')
$json = [Web.Script.Serialization.JavaScriptSerializer]::new()
[string]$file = Join-Path $OutputDirectory 'test-settings.json'
[IO.File]::WriteAllText($file, '{"GameVolume":50}')
$read = $settingsType.GetMethod('Read', $static)
$saved = $read.Invoke($null, @($file, $json))
if (!$camera -or $camera.IsChecked -or $saved.OfflineFreeShotCamera) { throw 'Free Shot rotation must be opt-in.' }
$saved.OfflineFreeShotCamera = $true
$saved.Write($file, $json)
if (!$read.Invoke($null, @($file, $json)).OfflineFreeShotCamera) { throw 'The Shot rotation setting did not persist.' }
Save-LauncherView $settings 'gameplay' 708 653
$theme.GetMethod('SetStudio', $static).Invoke($null, @($false))
Save-LauncherView $window 'sakura' 1042 713
$window.Width = $window.MinWidth
$window.Height = $window.MinHeight
$layout.Invoke($launcher, @())
Save-LauncherView $window 'compact' 546 423
if ($window.FindName('RecoveryStatus').Visibility -ne 'Collapsed' -or $action.ActualWidth -lt 95) {
    throw 'The compact footer should keep its update action.'
}
Write-Output "Launcher UI checks passed. Rendered views in $OutputDirectory"
