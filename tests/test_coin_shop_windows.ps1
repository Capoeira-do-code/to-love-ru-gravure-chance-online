# Run in a fresh Windows PowerShell -STA after tools\launcher\Build.cmd.
# StateRoot optionally supplies read-only item thumbnails. Both shops use fake inventories.
param(
    [string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot),
    [string]$StateRoot
)
$ErrorActionPreference = 'Stop'
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') { throw 'Run this test in Windows PowerShell -STA.' }
Add-Type -AssemblyName WindowsBase,PresentationCore,PresentationFramework,System.Xaml,System.Web.Extensions
$flags = [Reflection.BindingFlags]'Public,NonPublic,Instance'
$static = [Reflection.BindingFlags]'Public,NonPublic,Static'
$client = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Join-Path $BuildDirectory 'To Love Ru.exe')))
$runtime = $client.GetType('ShopRuntime')
$runtime.GetMethod('Register',$static).Invoke($null,$null)

# Keep the embedded loader, browser profile and synthetic account away from launcher data.
$work = Join-Path ([IO.Path]::GetTempPath()) ('CoinShopUI-' + [guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory((Join-Path $work 'controller'))
$runtime.GetField('Root',$static).SetValue($null,$work)
$runtime.GetField('Profile',$static).SetValue($null,(Join-Path $work 'WebView'))
if ($StateRoot) { $client.GetType('ItemIcons').GetMethod('Configure',$static).Invoke($null,@($StateRoot)) }

$app = [Windows.Application]::new()
$app.ShutdownMode = 'OnExplicitShutdown'
$shopType = $client.GetType('CoinShopWindow')
$eventType = $client.GetType('ShopWindow+Event')
$json = [Web.Script.Serialization.JavaScriptSerializer]::new()
function Wait-Ui([scriptblock]$Ready,[string]$Step) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    while (-not (& $Ready)) {
        if ($clock.Elapsed.TotalSeconds -gt 20) { throw "Timeout waiting for $Step." }
        $frame = [Windows.Threading.DispatcherFrame]::new()
        $timer = [Windows.Threading.DispatcherTimer]::new()
        $timer.Interval = [TimeSpan]::FromMilliseconds(35)
        $timer.add_Tick({ $timer.Stop(); $frame.Continue = $false })
        $timer.Start()
        [Windows.Threading.Dispatcher]::PushFrame($frame)
    }
}
function Invoke-Page([string]$Code) {
    $scriptTask = $web.CoreWebView2.ExecuteScriptAsync($Code)
    Wait-Ui { $scriptTask.IsCompleted } 'WebView script'
    $scriptTask.GetAwaiter().GetResult()
}
function Save-Preview([string]$Name) {
    $path = Join-Path $work "$Name.png"
    $output = [IO.File]::Create($path)
    try {
        $capture = $web.CoreWebView2.CapturePreviewAsync('Png',$output)
        Wait-Ui { $capture.IsCompleted } 'WebView preview'
        $null = $capture.GetAwaiter().GetResult()
    } finally { $output.Dispose() }
    "Coin Shop preview $path"
}

$items = @(
    @{id=1001; name='Red Egg'; count=5; price=120}
    @{id=1002; name='Blue Egg'; count=2; price=150}
    @{id=1003; name='Green Egg'; count=4; price=150}
    @{id=2001; name='Red Skill Seed'; count=6; price=300}
    @{id=3001; name='Miracle Ball'; count=4; price=50}
    @{id=4001; name='Energy Charge 10'; count=1; price=400}
    @{id=5001; name='Taiyaki'; count=0; price=990}
    @{id=6001; name='Small Red Flash'; count=0; price=1800}
    @{id=7001; name='Single Draw Ticket'; count=2; price=450}
    @{id=7002; name='Guaranteed SSR Ticket'; count=1; price=2500}
    @{id=8001; name='Memory Film'; count=15; price=80}
    @{id=9001; name='Sweet Cookies'; count=3; price=300}
)
$counts = @{ '1'=4250 }
foreach ($item in $items) {
    $counts[[string]$item.id] = $item.count
    $item.offer = 10000 + $item.id
}
$counts['1999'] = 1
$offlineCatalog = @{items=($items + @(@{id=1999;name='Excluded item';count=1}));storeStock=@($items.id)} | ConvertTo-Json -Compress
$read = [Func[string,string,Threading.Tasks.Task[string]]]{
    param($action,$body)
    if ($action -ne 'list' -or $body) { throw "Unexpected profile operation $action" }
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    $reply.SetResult($offlineCatalog)
    $reply.Task
}

# Exercise SocialHub.Coins using a fake transport. No request goes to a network endpoint.
$orders = [Collections.Generic.List[object]]::new()
$transport = [Func[string,Threading.Tasks.Task[string]]]{
    param($request)
    $command = $request | ConvertFrom-Json
    $balance = 4250
    if ($command.action -eq 'buy_item') {
        $orders.Add($command)
        $offer = $items | Where-Object { $_.offer -eq $command.offer }
        if (-not $offer) { throw 'Unknown offer.' }
        $balance -= $command.quantity * $offer.price
        $offer.count += $command.quantity
    } elseif ($command.action -ne 'coin_shop') { throw 'Unexpected social request.' }
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    $reply.SetResult((@{enabled=$true;balance=$balance;offers=$items} | ConvertTo-Json -Compress))
    $reply.Task
}
function Read-View([string]$name) {
    $stream = $client.GetManifestResourceStream("$name.xaml")
    try { [Windows.Markup.XamlReader]::Load($stream) }
    finally { $stream.Dispose() }
}
function Assert-Page([string]$Code,[string]$Step) {
    if ((Invoke-Page "(() => { $Code })()") -cne 'true') { throw "Coin Shop $mode failed $Step." }
}

$app.Resources.MergedDictionaries.Add((Read-View 'Selectors'))
$env:TLR_THEME_DIRECTORY = $work
$desktop = $client.GetType('DesktopTheme')
$desktop.GetMethod('Initialize').Invoke($null,@($app))
if (-not $desktop.GetProperty('IsStudio').GetValue($null)) { throw 'Expected Studio by default.' }
$desktop.GetMethod('SetStudio').Invoke($null,@($false))
$launcher = Read-View 'Launcher'
$socialType = $client.GetType('SocialHub')
$social = [Activator]::CreateInstance($socialType,[object[]]@(
    $launcher.PSObject.BaseObject,$work.PSObject.BaseObject,'Mock','Coin Shop UI',
    $transport.PSObject.BaseObject,[Func[bool]]{$false}))
$socialType.GetField('nonce',$flags).SetValue($social,'test')
$game = [Activator]::CreateInstance($client.GetType('GameWindow'),[object[]]@('Coin Shop UI test'))
$null = [Windows.Interop.WindowInteropHelper]::new($game).EnsureHandle()
try {
    foreach ($mode in 'offline','online') {
        $eventData = @{action="$mode-items"; token='test-shop'; counts=$counts} | ConvertTo-Json -Compress
        $entry = $json.Deserialize($eventData,$eventType)
        $shop = [Activator]::CreateInstance($shopType,$flags,$null,@(
            $game.PSObject.BaseObject,$entry.PSObject.BaseObject,$read,$social.PSObject.BaseObject),$null)
        $dialog = $shopType.GetField('dialog',$flags).GetValue($shop)
        $web = $dialog.Content
        try {
            $dialog.ShowInTaskbar = $false
            $dialog.ShowActivated = $false
            $dialog.WindowStartupLocation = 'Manual'
            $dialog.Left = $dialog.Top = -20000
            $dialog.Show()
            Wait-Ui { $null -ne $web.CoreWebView2 } 'WebView2 initialization'
            Wait-Ui { (Invoke-Page "document.querySelectorAll('#grid button').length") -eq $items.Count } "$mode catalog"
            Wait-Ui { (Invoke-Page 'Array.from(document.images).every(i => i.complete)') -eq 'true' } 'item thumbnails'
            Assert-Page "return document.getElementById('mode').textContent.toLowerCase() === '$mode' && document.getElementById('balance').textContent === '4,250'" 'mode or opening balance'
            if ($StateRoot) {
                Assert-Page 'return document.querySelector("#art img")?.naturalWidth > 0' 'item thumbnail'
            }
            Save-Preview $mode
            $desktop.GetMethod('SetStudio').Invoke($null,@($true))
            Wait-Ui { (Invoke-Page "document.documentElement.dataset.theme") -eq '"studio"' } 'theme change'
            Assert-Page 'return document.getElementById("grid").classList.contains("list")' 'Studio list default'
            if ($mode -eq 'online') { Save-Preview 'studio' } else { Save-Preview 'offline-studio' }
            $dialog.Width = $dialog.MinWidth
            $dialog.Height = $dialog.MinHeight
            Wait-Ui { (Invoke-Page 'window.innerWidth <= 540') -eq 'true' } 'narrow shop'
            if ($mode -eq 'online') { Save-Preview 'narrow' } else { Save-Preview 'offline-narrow' }
            Assert-Page 'return [...document.querySelectorAll("body,main,aside,#grid,.step,.tile")].every(el => el.scrollWidth <= el.clientWidth)' 'narrow layout'

            Assert-Page -Step 'filter, ID search, name search or selection' -Code @'
const el = id => document.getElementById(id);
const eggs = Array.from(el('filters').children).find(b => b.textContent === 'Eggs');
el('filters').value=eggs.value;
el('filters').dispatchEvent(new Event('change'));
el('rows').click();
if (!el('grid').classList.contains('list')) return false;
el('tiles').click();
if (el('grid').classList.contains('list')) return false;
if (el('gems').hidden || el('shortcuts').hidden !== (el('mode').textContent !== 'OFFLINE')) return false;
if (el('mode').textContent === 'OFFLINE') {
  if (el('shortcuts').open || el('price').textContent !== 'Free') return false;
  el('shortcuts').querySelector('summary').click();
  if (!el('shortcuts').open) return false;
  el('quick').querySelector('[value="10"]').click();
  if (el('qty').value !== '10' || el('left').textContent !== '15' || !document.querySelector('.price.free')) return false;
}
if (el('grid').children.length !== 3) return false;
const search = query => { el('search').value=query; el('search').dispatchEvent(new Event('input')) };
search('#1002');
if (el('grid').children.length !== 1 || el('title').textContent !== 'Blue Egg') return false;
search('rEd');
if (el('grid').children.length !== 1 || el('title').textContent !== 'Red Egg') return false;
search('eGg');
el('grid').querySelector('[data-id="1002"]').click();
return el('grid').children.length === 3 && el('title').textContent === 'Blue Egg' && el('owned').textContent === '2';
'@

            Assert-Page -Step 'limits, quantity, preview or cancellation' -Code @'
const el = id => document.getElementById(id);
const offline = el('mode').textContent === 'OFFLINE';
if (el('unit').hidden || el('price').classList.contains('free') !== offline) return false;
el('qty').value = offline ? '999999999' : '29';
el('qty').dispatchEvent(new Event('input'));
if (!el('buy').disabled) return false;
el('qty').value = '1';
el('qty').dispatchEvent(new Event('input'));
el('plus').click();
if (el('left').textContent !== (offline ? '4' : '3,950')) return false;
el('buy').click();
if (el('cancel').hidden || !el('qty').disabled || !el('search').disabled || !el('shortcuts').hidden) return false;
el('cancel').click();
return el('cancel').hidden && !el('qty').disabled && !el('buy').disabled;
'@

            $desktop.GetMethod('SetStudio').Invoke($null,@($false))
            Wait-Ui { (Invoke-Page "document.documentElement.dataset.theme") -eq '"sakura"' } 'switch to Sakura'
            $waiting = $shopType.GetField('waiting',$flags)
            if ($waiting.GetValue($shop) -or $orders.Count) { throw 'Purchase sent before confirmation.' }
            $null = Invoke-Page "document.getElementById('buy').click(); document.getElementById('buy').click()"
            if ($mode -eq 'offline') {
                Wait-Ui { $null -ne $waiting.GetValue($shop) } 'offline purchase'
                $receive = $shopType.GetMethod('Receive',$flags)
                $reply = $json.Deserialize('{"token":"wrong","action":"purchased","id":1002,"count":4,"added":2}',$eventType)
                $pending = $waiting.GetValue($shop)
                $receive.Invoke($shop,@($reply))
                if ($pending.Task.IsCompleted) { throw 'Accepted another shop token.' }
                $reply.token = $entry.token
                $receive.Invoke($shop,@($reply))
                $balance = '4,250'
            } else {
                Wait-Ui { $orders.Count -gt 0 } 'online order'
                if ($orders.Count -ne 1 -or $orders[0].offer -ne 11002 -or $orders[0].quantity -ne 2 -or
                    $orders[0].receipt -cnotmatch '^[a-f0-9]{32}$') { throw 'Incorrect online order or missing receipt.' }
                $balance = '3,950'
            }
            Wait-Ui { (Invoke-Page "document.getElementById('owned').textContent") -eq '"4"' } "$mode inventory update"
            Assert-Page "return document.getElementById('balance').textContent === '$balance' && !document.getElementById('buy').disabled" 'closing balance'
            if ($mode -eq 'offline') {
                $null = Invoke-Page "document.getElementById('gems').click()"
                Wait-Ui { $null -ne $waiting.GetValue($shop) } 'offline switch request'
                $reply = $json.Deserialize('{"token":"test-shop","action":"offline-shop","balance":999999999,"infinite":true}', $eventType)
                $receive.Invoke($shop,@($reply))
                Wait-Ui { !$dialog.IsVisible } 'switch to Gem Shop'
                if (!$shop.OpenGems -or $entry.action -ne 'offline-shop' -or !$entry.infinite -or $entry.balance -ne 999999999) {
                    throw 'Lost offline gem balance on shop switch.'
                }
            }
        } finally { $dialog.Close() }
    }
} finally {
    $social.Dispose()
    $game.Close()
    $launcher.Close()
    $app.Shutdown()
}
'Coin Shop offline and online catalog, filters, confirmation, purchase and balance passed.'
