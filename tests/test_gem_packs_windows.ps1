# Run in Windows PowerShell -STA after tools/launcher/Build.cmd. Fake data only.
param([string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot), [string]$PreviewDirectory)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName WindowsBase,PresentationCore,PresentationFramework,System.Xaml,System.Web.Extensions
$flags = [Reflection.BindingFlags]'Public,NonPublic,Instance'
$static = [Reflection.BindingFlags]'Public,NonPublic,Static'
$client = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Join-Path $BuildDirectory 'To Love Ru.exe')))
$app = [Windows.Application]::new()
$app.ShutdownMode = 'OnExplicitShutdown'
$stream = $client.GetManifestResourceStream('Selectors.xaml')
try { $app.Resources.MergedDictionaries.Add([Windows.Markup.XamlReader]::Load($stream)) }
finally { $stream.Dispose() }
$stream = $client.GetManifestResourceStream('Launcher.xaml')
try { $app.Resources.MergedDictionaries.Add([Windows.Markup.XamlReader]::Load($stream).Resources) }
finally { $stream.Dispose() }
$studio = $client.GetType("DesktopTheme").GetMethod("Apply",$static)
$client.GetType("DesktopTheme").GetField("app",$static).SetValue($null,$app)
$studio.Invoke($null,@($true))
function Wait-LayoutTick {
    $dialog.UpdateLayout()
    $dialog.Dispatcher.Invoke([Windows.Threading.DispatcherPriority]::ApplicationIdle,[Action]{})
}
function Save-View([string]$name) {
    if (-not $PreviewDirectory) { return }
    Wait-LayoutTick
    $control = $dialog.Content
    $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new([int]$control.ActualWidth, [int]$control.ActualHeight, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($control)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $output = [IO.File]::Create((Join-Path $PreviewDirectory "$name.png"))
    try { $encoder.Save($output) } finally { $output.Dispose() }
}
function Invoke-Click($Button) {
    $Button.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.Primitives.ButtonBase]::ClickEvent))
    Wait-LayoutTick
}
function Show-Offscreen($window) {
    $window.WindowStartupLocation = 'Manual'
    $window.Left = -20000
    $window.Top = -20000
    $window.ShowInTaskbar = $false
    $window.ShowActivated = $false
    $window.Show()
    $window.UpdateLayout()
}
$owner = [Activator]::CreateInstance($client.GetType('GameWindow'), [object[]]@('UI test'))
$shop = $client.GetType('ShopWindow')
$json = [Web.Script.Serialization.JavaScriptSerializer]::new()
try {
    Show-Offscreen $owner
    $message = $json.Deserialize('{"action":"online-shop","token":"test","balance":25}', $client.GetType('ShopWindow+Event'))
    $instance = [Activator]::CreateInstance($shop, [object[]]@($owner,$message,$null))
    $dialog = $shop.GetField('dialog', $flags).GetValue($instance)
    Show-Offscreen $dialog
    $values = @{balance=2048;remaining=120;limit=200;period='day';enabled=$true;coins_enabled=$true
        pack_currency='EUR';reset=1811700000;gem_packs=@(
            @{gems=5;cents=129},@{gems=25;cents=499},@{gems=50;cents=899},
            @{gems=100;cents=1499},@{gems=150;cents=2499},@{gems=250;cents=3999}
        )}
    $apply = $shop.GetMethod('Apply',$flags)
    $apply.Invoke($instance,@($json.Deserialize(($values|ConvertTo-Json -Depth 4),$client.GetType('SocialHub+GemBalance'))))
    $dialog.FindName('Feedback').Text=''
    $dialog.FindName('Quantity').Text='10'
    $confirm = $dialog.FindName('Confirm')
    if (-not $confirm.IsEnabled) {throw 'Expected free claim.'}
    Save-View 'free'
    Invoke-Click $dialog.FindName('PacksTab')
    $offers = $dialog.FindName('Offers')
    if ($offers.Children.Count -ne 6 -or $confirm.IsEnabled -or $confirm.IsDefault) { throw 'Incorrect preview.' }
    Save-View 'gems'
    $policy = $dialog.FindName('PaymentPolicy').Text
    if ($policy -notmatch 'does not accept payments and never will' -or
        $policy -notmatch 'recreate the original game') {throw 'Missing payment policy.'}
    foreach ($offer in $offers.Children) {
        if (-not [Windows.Automation.AutomationProperties]::GetName($offer)) { throw 'Pack label missing.' }
        Invoke-Click $offer
        if (!$dialog.FindName('PackNotice').IsVisible -or $dialog.FindName('ShopBody').IsEnabled -or
            !$dialog.FindName('DismissPack').IsDefault -or !$dialog.FindName('PackSummary').Text.Contains($offer.Content.Amount)) {
            throw 'Pack details did not open.'
        }
        if ($offer -eq $offers.Children[2]) { Save-View 'notice' }
        if ($offer -eq $offers.Children[0]) {
            $event = [Windows.Input.KeyEventArgs]::new(
                [Windows.Input.Keyboard]::PrimaryDevice, [Windows.PresentationSource]::FromVisual($dialog),
                0, [Windows.Input.Key]::Escape)
            $event.RoutedEvent = [Windows.Input.Keyboard]::PreviewKeyDownEvent
            $dialog.RaiseEvent($event)
            if (!$event.Handled) { throw 'Escape should dismiss the notice.' }
        } else { Invoke-Click $dialog.FindName('DismissPack') }
        if ($dialog.FindName('PackNotice').IsVisible -or !$dialog.FindName('ShopBody').IsEnabled -or
            $confirm.IsEnabled -or $dialog.FindName('Feedback').Text) {throw 'Unexpected action.'}
    }
    $studio.Invoke($null,@($false))
    Save-View 'gems-night'
    $dialog.Width=395
    $dialog.Height=360
    $values.gem_packs = @(@{gems=999999;cents=9999999})
    $apply.Invoke($instance,@($json.Deserialize(($values|ConvertTo-Json -Depth 4),$client.GetType('SocialHub+GemBalance'))))
    Wait-LayoutTick
    if ($offers.Columns -ne 1) {throw 'Narrow layout failed.'}
    Save-View 'gems-small'
    Invoke-Click $offers.Children[0]
    Save-View 'notice-small'
    Invoke-Click $dialog.FindName('DismissPack')
    Invoke-Click $dialog.FindName('FreeTab')
    if (-not $confirm.IsEnabled -or !$confirm.IsDefault -or $dialog.FindName('Quantity').Text -ne '10') {
        throw 'Free gem claim state changed.'
    }
    $values.gem_packs = @()
    $values.remaining = 0
    $apply.Invoke($instance,@($json.Deserialize(($values|ConvertTo-Json -Depth 4),$client.GetType('SocialHub+GemBalance'))))
    if ($dialog.FindName('Tabs').IsVisible -or $confirm.IsEnabled) {throw 'Empty shop incorrect.'}
    $dialog.Close()
    $entry = $json.Deserialize('{"action":"offline-shop","token":"test","balance":25}', $client.GetType('ShopWindow+Event'))
    $instance = [Activator]::CreateInstance($shop, [object[]]@($owner,$entry,$null))
    $dialog = $shop.GetField('dialog', $flags).GetValue($instance)
    Show-Offscreen $dialog
    Wait-LayoutTick
    Save-View 'offline-gems'
    $options = $dialog.FindName('OfflineOptions')
    if (!$options.IsVisible -or $dialog.FindName('Infinite').IsVisible -or !$dialog.FindName('Coins').IsVisible -or
        $dialog.FindName('Ten') -or $dialog.FindName('Hundred') -or !$dialog.FindName('PackScene').IsVisible -or
        !$dialog.FindName('PackScene').Source) {throw 'Unexpected offline controls.'}
    $studio.Invoke($null,@($true))
    Save-View 'offline-gems-studio'
    Invoke-Click $dialog.FindName('PacksTab')
    Save-View 'offline-packs'
    if ($options.IsVisible -or !$dialog.FindName('PackScene').IsVisible) {throw 'Wrong pack controls.'}
    Invoke-Click $dialog.FindName('Offers').Children[2]
    if ($dialog.FindName('Quantity').Text -ne '100' -or !$dialog.FindName('Confirm').IsVisible) {throw 'Pack amount missing.'}
    $options.IsChecked = $true
    Wait-LayoutTick
    if (!$dialog.FindName('Infinite').IsVisible -or $dialog.FindName('Projected').Text -ne '125') {throw 'Offline options or projection failed.'}
    Save-View 'offline-options'
    Invoke-Click $dialog.FindName('Infinite')
    $reply = $json.Deserialize('{"action":"gems","token":"test","id":5,"count":999999999,"infinite":true}', $client.GetType('ShopWindow+Event'))
    $instance.Receive($reply)
    Wait-LayoutTick
    Save-View 'offline-infinite'
    if (!$entry.infinite -or $dialog.FindName('Confirm').IsVisible -or !$dialog.FindName('Infinite').IsEnabled) {throw 'Infinite gem state failed.'}
    Invoke-Click $dialog.FindName('Infinite')
    $reply.count = 25
    $reply.infinite = $false
    $instance.Receive($reply)
    Wait-LayoutTick
    if ($entry.infinite -or $entry.balance -ne 25 -or !$dialog.FindName('Confirm').IsEnabled) {throw 'Restore failed.'}
    $options.IsChecked = $false
    $dialog.Width = $dialog.MinWidth
    $dialog.Height = $dialog.MinHeight
    $dialog.FindName('Quantity').Text = '999999974'
    Wait-LayoutTick
    $dialog.FindName('ShopScroll').ScrollToHome()
    Save-View 'offline-gems-small'
    $dialog.FindName('ShopScroll').ScrollToEnd()
    Save-View 'offline-gems-small-order'
    if ($dialog.FindName('ShopScroll').ScrollableWidth -gt 0 -or
        $dialog.FindName('Projected').Text -ne (999999999).ToString('N0') -or
        !$dialog.FindName('Confirm').IsEnabled -or $dialog.FindName('Infinite').IsVisible) {throw 'Narrow quantity or balance incorrect.'}
    if ($dialog.FindName('Plus').IsEnabled) {throw 'Can increase a full balance.'}
    $dialog.FindName('Quantity').Text = '999999975'
    if ($dialog.FindName('Confirm').IsEnabled) {throw 'Accepted a balance above the cap.'}
    Invoke-Click $dialog.FindName('Coins')
    $reply = $json.Deserialize('{"action":"offline-items","token":"test","counts":{"1":1234}}', $client.GetType('ShopWindow+Event'))
    $instance.Receive($reply)
    if (!$shop.GetProperty('OpenCoins',$flags).GetValue($instance,$null) -or $entry.action -ne 'offline-items' -or
        $entry.counts['1'] -ne 1234) {throw 'Offline switch failed.'}
    'Gem packs, payment notice, free allowance, offline infinite gems and responsive layout passed.'
} finally {
    if ($dialog) { $dialog.Close() }
    $owner.Close()
    $app.Shutdown()
}
