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
$file = (Get-Item -LiteralPath (Join-Path $BuildDirectory 'To Love Ru.exe')).VersionInfo
$channel = $assembly.GetType("ClientUpdates").GetProperty("CurrentVersion",$static).GetValue($null)
if ($file.ProductVersion -ne $channel -or $file.FileVersion -ne "$channel.0") { throw "Windows version does not match the client channel." }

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
    foreach ($section in 'LatestRelease','ReleaseDetails','OlderReleases','CreditsSection') {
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
$more = $notes.FindName('MoreNotes')
$topics = $notes.FindName('CurrentChanges')
$links = @($notes.FindName('LatestRelease').Children | Where-Object { $_ -ne $more })
if (!$more -or $more.ActualWidth -lt 500 -or $links.Count -lt 6 -or $links.Count -ne $topics.Children.Count) {
    throw 'Latest release needs full notes and clickable topic summaries.'
}
foreach ($link in $links) {
    Invoke-NoteLink $link.Name
    Assert-NotesPage 'ReleaseDetails'
    $visible = @($topics.Children | Where-Object { $_.Visibility -eq 'Visible' })
    if ($visible.Count -ne 1 -or $visible[0].Name -cne $link.Tag -or $visible[0].Children.Count -lt 5) {
        throw "Missing or incorrect details for $($link.Name)."
    }
    Save-LauncherView $notes $link.Name 638 599
    Invoke-NoteLink 'BackToLatest'
    Assert-NotesPage 'LatestRelease'
}
Invoke-NoteLink 'MoreNotes'
Assert-NotesPage 'ReleaseDetails'
if (!$notes.FindName('NotesTitle').Text.EndsWith("v$channel") -or
        @($topics.Children | Where-Object { $_.Visibility -ne 'Visible' }).Count) {
    throw 'The detail page should show all current topics and identify the installed version.'
}
Save-LauncherView $notes 'details' 638 599
$theme.GetMethod('SetStudio', $static).Invoke($null, @($false))
Invoke-NoteLink 'BackToLatest'
Assert-NotesPage 'LatestRelease'
Save-LauncherView $notes 'latest-small' 404 321
$scroll = $notes.FindName('NotesScroll')
$scroll.ScrollToVerticalOffset(92)
Save-LauncherView $notes 'latest-scrolled' 404 321
$position = $scroll.VerticalOffset
if ($position -le 0 -or $notes.FindName('CloseNotes').ActualHeight -gt 42) { throw 'Compact release navigation does not fit.' }
Invoke-NoteLink 'MoreNotes'
Save-LauncherView $notes 'details-small' 404 321
if ($scroll.VerticalOffset -ne 0 -or $scroll.ScrollableHeight -le 0) { throw 'Compact details should start at the top and allow scrolling.' }
Invoke-NoteLink 'BackToLatest'
Save-LauncherView $notes 'latest-restored' 404 321
if ($scroll.VerticalOffset -ne $position -or $more.Visibility -ne 'Visible') { throw 'Lost the latest notes reading position.' }
$theme.GetMethod('SetStudio', $static).Invoke($null, @($true))
Invoke-NoteLink 'OlderNotes'
Assert-NotesPage 'OlderReleases'
$entries = $notes.FindName('OlderReleases').Children
$versions = @($entries | ForEach-Object { $_.CommandParameter })
if ($versions -join ',' -cne 'v1.0.6,v1.0.5,v1.0.4,v1.0.3,v1.0.2,v1.0.1' -or
    $versions -contains $notes.FindName('ReleaseVersion').Text) {
    throw 'Keep all earlier releases in descending order and exclude the installed version.'
}
Save-LauncherView $notes 'archive' 638 599
$scroll.ScrollToVerticalOffset(92)
Save-LauncherView $notes 'archive-small' 404 321
$position = $scroll.VerticalOffset
if ($position -le 0) { throw 'Expected a scrollable history in compact windows.' }
foreach ($entry in $entries) {
    $caption = $entry.Content.Children[2].Children[1].Text
    if (!$caption -or $caption.Length -gt 100) { throw 'History links should have a short description.' }
    Invoke-NoteLink $entry.Name
    Assert-NotesPage 'ReleaseDetails'
    $visible = @($notes.FindName('ReleaseDetails').Children | Where-Object { $_.Visibility -eq 'Visible' })
    if ($visible.Count -ne 1 -or $visible[0].Name -cne $entry.Tag -or $visible[0].Children.Count -lt 5 -or
        !$notes.FindName('NotesTitle').Text.EndsWith($entry.CommandParameter)) {
        throw "Incorrect release detail for $($entry.Name)."
    }
    Save-LauncherView $notes $entry.Name 638 599
    if ($scroll.VerticalOffset -ne 0) { throw 'Previous release did not open at the beginning.' }
    Invoke-NoteLink 'BackToArchive'
    Assert-NotesPage 'OlderReleases'
    Save-LauncherView $notes 'archive-restored' 404 321
    if ($scroll.VerticalOffset -ne $position) { throw 'Lost the archive reading position.' }
}
Invoke-NoteLink 'BackToLatest'
Assert-NotesPage 'LatestRelease'
Invoke-NoteLink 'Credits'
Assert-NotesPage 'CreditsSection'
Save-LauncherView $notes 'credits' 638 599
Invoke-NoteLink 'BackToLatest'
Assert-NotesPage 'LatestRelease'
Invoke-NoteLink 'CloseNotes'

$settings = Read-LauncherView 'LauncherSettings'
$settings.FindName('DesktopTheme').SelectedIndex = 1
$settings.FindName('SettingsVersion').Content = $window.FindName('VersionNumber').Text
$settings.FindName('SettingsTabs').SelectedIndex = 2
$camera = $settings.FindName('OfflineFreeShotCamera')
$pan = $settings.FindName('OfflinePanShotCamera')
$json = [Web.Script.Serialization.JavaScriptSerializer]::new()
[string]$file = Join-Path $OutputDirectory 'test-settings.json'
[IO.File]::WriteAllText($file, '{"GameVolume":50}')
$read = $settingsType.GetMethod('Read', $static)
$saved = $read.Invoke($null, @($file, $json))
if (!$camera -or !$pan -or $camera.IsChecked -or $pan.IsChecked -or $saved.OfflineFreeShotCamera -or
    $saved.OfflinePanShotCamera -or !$settings.FindName('OfflineStandardCamera').IsChecked) {
    throw 'Offline camera overrides must be opt-in.'
}
$saved.OfflineFreeShotCamera = $true
$saved.Write($file, $json)
if (!$read.Invoke($null, @($file, $json)).OfflineFreeShotCamera) { throw 'The Shot rotation setting did not persist.' }
$pan.IsChecked = $true
Save-LauncherView $settings 'gameplay' 708 653
if ($settings.FindName('OfflineStandardCamera').IsChecked -or $camera.IsChecked) {
    throw 'Offline camera modes must be mutually exclusive.'
}

# Show only an isolated, offscreen editor. The owner has no active services.
$createEditor = $settingsType.GetMethod('CreateEditor', $static)
$save = [Action[object,bool]]{ param($draft,$retry) $draft.Write($file, $json) }
$editor = $createEditor.Invoke($null, @($window,$saved,$save,$null,$null,$null,$null,$null,2,'Ready',$false))
$editor.WindowStartupLocation = 'Manual'
$editor.Left = $editor.Top = -20000
$editor.ShowInTaskbar = $editor.ShowActivated = $false
try {
    $editor.Show()
    if (!$window.IsEnabled -or !$editor.FindName('OfflineFreeShotCamera').IsChecked) {
        throw 'Modeless settings must retain the previous camera mode.'
    }
    $editor.FindName('OfflinePanShotCamera').IsChecked = $true
    $settingsType.GetMethod('ShowRecovery', $static).Invoke($null, @($editor,'Missing files'))
    if (!$editor.FindName('RetryLaunch').IsDefault -or $editor.FindName('SettingsTabs').SelectedIndex -ne 1) {
        throw 'Missing game files should reopen the current editor on Game files.'
    }
    $editor.FindName('SettingsTabs').SelectedIndex = 2
    if (!$editor.FindName('SaveSettings').IsDefault -or $editor.FindName('RetryLaunch').IsDefault) {
        throw 'A gameplay edit should never trigger a launch retry.'
    }
    # A game or Player Club can still update these after Settings is opened.
    $saved.GameVolume = 42
    $saved.BaseSuit = $false
    $saved.ControlsPinned = $true
    $editor.FindName('SaveSettings').RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Primitives.ButtonBase]::ClickEvent))
    if ($editor.IsVisible) { throw $editor.FindName('SettingsError').Text }
    $updated = $read.Invoke($null, @($file, $json))
    if (!$updated.OfflinePanShotCamera -or $updated.OfflineFreeShotCamera -or $updated.GameVolume -ne 42 -or
        $updated.BaseSuit -or !$updated.ControlsPinned) { throw 'Settings lost changes made from another window.' }
} finally {
    if ($editor.IsVisible) { $editor.Close() }
}
$panGesture = $assembly.GetType('GameWindow').GetMethod('PanGesture', $static)
foreach ($width in 540,720,1080) {
    $span = $width - 1
    foreach ($x in 0,.1,.33,.68,.9,1) {
        $packet = $panGesture.Invoke($null, @('move',[Windows.Point]::new($x,.75),$width))
        $left = [Math]::Round(($packet.x - $packet.radius) * $span)
        $right = [Math]::Round(($packet.x + $packet.radius) * $span)
        if ($packet.type -ne 'pinch' -or $packet.y -ne .75 -or $left -lt 0 -or $right -gt $span -or
            ($right - $left) -ne 2 * [Math]::Round($span/8)) { throw 'Panning changed the touch span.' }
    }
}
$gameType = $assembly.GetType('GameWindow')
$game = [Activator]::CreateInstance($gameType, [object[]]@('Offline notices'))
$game.WindowStartupLocation = 'Manual'
$game.Left = $game.Top = -20000
$game.ShowInTaskbar = $game.ShowActivated = $false
$game.Width = 440
$game.Height = 424
$showDocument = $gameType.GetMethod('ShowDocument', $instance)
$document = $gameType.GetField('document', $instance)
$viewport = $gameType.GetField('viewport', $instance).GetValue($game)
$confirmation = $gameType.GetField('confirmation', $instance).GetValue($game)
function Invoke-OverlayButton($Panel, [string]$Name) {
    $Panel.FindName($Name).RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Primitives.ButtonBase]::ClickEvent))
    $game.UpdateLayout()
}
try {
    $game.Show()
    $notice = 'Transfer Data is available only when playing on a server. Your offline save stays on this PC.'
    $showDocument.Invoke($game, @('Transfer Data', $notice))
    $game.UpdateLayout()
    $panel = $document.GetValue($game)
    if (!$window.IsEnabled -or $viewport.IsEnabled -or !$panel.FindName('OfflineLabel').IsVisible -or
        $panel.FindName('ReaderControls').IsVisible -or $panel.FindName('Document').Text -cne $notice -or
        $panel.FindName('Sheet').ActualHeight -gt 285) { throw 'Incorrect compact transfer notice.' }
    Save-LauncherView $game 'transfer' 424 385
    Invoke-OverlayButton $panel 'Dismiss'
    if (!$viewport.IsEnabled -or $document.GetValue($game)) { throw 'Transfer notice did not release input.' }
    $body = ("A local document with plain text and <markup> characters." + [Environment]::NewLine) * 100
    $showDocument.Invoke($game, @('Terms of Use', $body))
    $game.UpdateLayout()
    $panel = $document.GetValue($game)
    $reader = $panel.FindName('Document')
    if (!$reader.IsReadOnly -or !$panel.FindName('ReaderControls').IsVisible -or $reader.Text -cne $body -or
        $reader.ExtentHeight -le $reader.ViewportHeight) { throw 'Document is truncated or inaccessible.' }
    Invoke-OverlayButton $panel 'Larger'
    if ($reader.FontSize -ne 17 -or !$panel.FindName('Dismiss').IsVisible) { throw 'Could not enlarge the text.' }
    $reader.ScrollToEnd()
    $game.UpdateLayout()
    $game.Close()
    $game.UpdateLayout()
    if (!$confirmation.IsVisible -or $panel.IsEnabled) { throw 'The reader received input under the close prompt.' }
    if (!$confirmation.FindName('KeepPlaying').IsDefault) { throw 'Keep playing should remain the default.' }
    foreach ($actionName in 'CloseGame','KeepPlaying') {
        $command = $confirmation.FindName($actionName)
        if ($command.Template -ne $window.FindResource('ActionSurface') -or $command.ActualWidth -lt 126 -or
            !$command.Template.FindName('Surface',$command)) { throw "Invalid close prompt action $actionName." }
    }
    Save-LauncherView $game 'game-close' 424 385
    Invoke-OverlayButton $confirmation 'KeepPlaying'
    if (!$panel.IsEnabled -or $viewport.IsEnabled -or $reader.VerticalOffset -le 0) { throw 'Lost reading position.' }
    Invoke-OverlayButton $panel 'Start'
    if ($reader.VerticalOffset -ne 0) { throw 'Back to top failed.' }
    Invoke-OverlayButton $panel 'Dismiss'
    if (!$viewport.IsEnabled -or $document.GetValue($game)) { throw 'Document retained input.' }
} finally {
    $gameType.GetMethod('CloseFromLauncher', $instance).Invoke($game, @())
}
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
