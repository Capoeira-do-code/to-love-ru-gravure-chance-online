# Run in a fresh Windows PowerShell -STA after tools\launcher\Build.cmd.
# StateRoot optionally supplies read-only thumbnails. No credentials or real accounts are used.
param(
    [string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot),
    [string]$StateRoot,
    [string]$OfflineFixture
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
$work = Join-Path ([IO.Path]::GetTempPath()) ('PlayerClubUI-' + [guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory((Join-Path $work 'controller'))
$previousThemeDirectory = $env:TLR_THEME_DIRECTORY
$env:TLR_THEME_DIRECTORY = $work
$runtime.GetField('Root',$static).SetValue($null,$work)
$runtime.GetField('Profile',$static).SetValue($null,(Join-Path $work 'WebView'))
if ($StateRoot) { $client.GetType('ItemIcons').GetMethod('Configure',$static).Invoke($null,@($StateRoot)) }

$app = [Windows.Application]::new()
$app.ShutdownMode = 'OnExplicitShutdown'
$shopType = $client.GetType('ClubWindow')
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
    "Player Club preview $path"
}

$offline = if ($OfflineFixture) { [IO.File]::ReadAllText($OfflineFixture) } else {
    '{"progress":{"name":"Cloud","level":500},"characters":[{"id":1,"name":"Player"}],"cards":[],"gallery":[],"inventory":[],"equipment":[{"id":40103301,"kind":1,"name":"Suit"}]}'
}
$settings = [System.Collections.Generic.List[bool]]::new()
$requests = [System.Collections.Generic.List[string]]::new()
$read = [Func[string,string,Threading.Tasks.Task[string]]]{
    param($action,$body)
    if ($action -ne 'collection') { throw 'Unexpected offline operation.' }
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    if ($body -and $OfflineFixture) {
        $reply.SetResult([IO.File]::ReadAllText((Join-Path (Split-Path -Parent $OfflineFixture) 'qa-image.json')))
    } else { $reply.SetResult($offline) }
    $reply.Task
}
$transport = [Func[string,Threading.Tasks.Task[string]]]{
    param($request)
    $command = $request | ConvertFrom-Json
    if ($command.action -ne 'club' -or -not $command.key -or $command.nonce) { throw 'Expected an authenticated, out-of-game call.' }
    $requests.Add($command.op)
    $result = switch ($command.op) {
        'welcome' { '{"me":{"code":100000000,"name":"Cloud","level":44},"online":1,"players":2,"wallet":{"coins":1200,"gems":10,"points":400}}' }
        'feed' {
            if ($command.params.code -ne 100000000) { throw 'Profile needs the owner filter.' }
            '{"events":[],"more":false}'
        }
        'contests' { '{"title":"Test contest","active":true,"season":102,"now":1700000000,"maxEnergy":10,"energy":4,"pair":[],"count":0,"entered":0,"wins":0}' }
        'gems' { '{"enabled":true,"limit":2,"remaining":1,"period":"day","reset":1760000000,"pack_currency":"EUR","gem_packs":[{"gems":32,"cents":499}]}' }
        'profile' { '{"mine":true,"person":{"code":100000000,"name":"Cloud","online":true},"progress":{"name":"Cloud","level":44},"page":{"theme":"mint","bio":"Hello","stickers":[],"privacy":{"gallery":"private"}},"characters":[{"id":1,"name":"Player"}],"inventory":[],"equipment":[],"gallery":[],"photos":[{"id":73,"event":71,"caption":"Garden","created":1760000000,"likes":0,"liked":false,"count":0}],"cards":[],"gifts":[],"missions":[],"history":[],"teams":[]}' }
        'media' { '{"data":"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="}' }
        'photo' {
            if ($command.params.id -ne 73) { throw 'Incorrect gallery photo.' }
            '{"id":71,"photo":73,"author":{"name":"Cloud","code":100000000},"caption":"Garden","time":1760000000,"mine":true,"listed":true,"comments":[],"count":0,"liked":false,"likes":0}'
        }
        'react' {
            if ($command.params.event -ne 71 -or !$command.params.liked) { throw 'Incorrect reaction.' }
            '{"liked":true,"likes":1}'
        }
        'comment' {
            if ($command.params.event -ne 71 -or $command.params.text -ne 'Great shot') { throw 'Incorrect photo discussion.' }
            '{"count":1,"comments":[{"id":2,"author":{"name":"Cloud","code":100000000},"text":"Great shot","time":1760000001,"canDelete":true,"liked":false,"likes":0}]}'
        }
        'gachas' { '{"gachas":[{"id":4,"type":"friend","name":"Friend Gacha","description":"Example draw.","currencyId":2,"currency":"FP","cost":20,"balance":400,"max":10,"maxAffordable":10,"prizes":[{"kind":0,"id":1001,"name":"Egg","quantity":1,"weight":1,"chance":100,"owned":3,"description":"Adds 100 XP."}]}]}' }
        'trades' { '{"offers":[],"incoming":[],"outgoing":[]}' }
        'friends' { '{"friends":[{"code":100000001,"name":"Rain","relation":"friend","online":true}],"messages":[{"id":11,"from":100000001,"to":100000000,"text":"Welcome","time":1000000}]}' }
        'shop' { '{"balance":1200,"enabled":true,"offers":[{"name":"Egg","offer":123,"id":1001,"price":300,"count":3,"maxQuantity":4,"category":"Card XP","description":"Adds 100 XP."}]}' }
        'buy' { if ($command.params.offer -ne 123 -or $command.params.quantity -ne 1 -or $command.params.receipt -notmatch '^[a-f0-9]{32}$') { throw 'Bad purchase.' }; '{"balance":900}' }
        'purchaseHistory' { '{"rows":[{"id":47,"time":1760000000,"action":"Coin shop","category":"shop","name":"Egg","quantity":1,"itemId":1001,"cost":300,"balance":900}],"hasMore":false}' }
        'gameLog' { '{"rows":[{"id":48,"time":1760000100,"action":"Quest cleared","category":"quest","detail":"Stage 2"}],"hasMore":false}' }
        'icons' { '{"icons":{}}' }
        default { throw 'Unsupported fixture operation' }
    }
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    $reply.SetResult($result)
    $reply.Task
}
function Read-View([string]$name) {
    $stream = $client.GetManifestResourceStream("$name.xaml")
    try { [Windows.Markup.XamlReader]::Load($stream) }
    finally { $stream.Dispose() }
}
function Assert-Page([string]$Code,[string]$Step) {
    if ((Invoke-Page "(() => { $Code })()") -cne 'true') { throw "Player Club $mode failed $Step." }
}

$app.Resources.MergedDictionaries.Add((Read-View 'Selectors'))
$client.GetType("DesktopTheme").GetMethod('Initialize').Invoke($null,@($app))
$launcher = Read-View 'Launcher'
$socialType = $client.GetType('SocialHub')
$social = [Activator]::CreateInstance($socialType,[object[]]@(
    $launcher.PSObject.BaseObject,$work.PSObject.BaseObject,'Mock','Player Club UI',
    $transport.PSObject.BaseObject,[Func[bool]]{$false}))
$replyType = $client.GetType('SocialHub+Reply')
$socialType.GetField('current',$flags).SetValue($social, $json.Deserialize('{"me":{"name":"Cloud","code":100000000,"level":44}}',$replyType))
$game = [Activator]::CreateInstance($client.GetType('GameWindow'),[object[]]@('Player Club UI test'))
$null = [Windows.Interop.WindowInteropHelper]::new($game).EnsureHandle()
try {
    foreach ($mode in 'offline','online','messages') {
        $hub = if ($mode -ne 'offline') { $social.PSObject.BaseObject } else { $null }
        $view = [Activator]::CreateInstance($shopType,$flags,$null,@(
            $game.PSObject.BaseObject,$hub,$read,$false,$true,[Action[bool]]{param($enabled) $settings.Add($enabled)},[Action[string]]{param($label)}),$null)
        if ($mode -eq 'messages') { $shopType.GetProperty('OpenMessages',$flags).SetValue($view,$true) }
        $dialog = $shopType.GetField('dialog',$flags).GetValue($view)
        $web = $dialog.Content
        try {
            $dialog.ShowInTaskbar = $false
            $dialog.ShowActivated = $false
            $dialog.WindowStartupLocation = 'Manual'
            $dialog.Left = $dialog.Top = -20000
            $dialog.Show()
            Wait-Ui { $null -ne $web.CoreWebView2 } 'WebView2 initialization'
            if ($mode -eq 'messages') {
                Wait-Ui { (Invoke-Page "document.querySelector('.message')?.innerText.includes('Welcome')") -eq 'true' } 'direct web chat'
                Assert-Page 'return !document.querySelector(".chatlist").innerText.includes("null")' 'no placeholder pin'
                $null=Invoke-Page 'document.querySelector(".message .more").click()'
                Wait-Ui { (Invoke-Page '!!document.querySelector("dialog[open]")') -eq 'true' } 'message menu'
                continue
            }
            Wait-Ui { (Invoke-Page "!!document.querySelector('.hero')") -eq 'true' } "$mode player profile"
            Wait-Ui { (Invoke-Page 'document.querySelector("#brand img")?.naturalWidth > 0') -eq 'true' } 'embedded logo'
            if ($mode -eq 'online') {
                Wait-Ui { (Invoke-Page "!!document.querySelector('.profile-feed .profile-blank')") -eq 'true' } 'profile feed'
                $null=Invoke-Page 'document.querySelector("[data-tab=characters]").click()'
            }
            Wait-Ui { (Invoke-Page "!!document.querySelector('.tile')") -eq 'true' } "$mode characters"
            Assert-Page 'return !document.querySelector("#account").innerText.includes("undefined") && document.querySelector("#account").innerText.includes("Lv.")' 'level'
            $null=Invoke-Page 'window.visit = id=>document.querySelector("nav [data-tab="+id+"]").click();window.press = title=>[...document.querySelectorAll("button")].find(el=>el.textContent.trim()===title).click()'
            if ($mode -eq 'offline') {
                Assert-Page 'return !document.querySelector("nav [data-tab=chat],nav [data-tab=shop],nav [data-tab=contests],.profile-feed")' 'isolation'
                if ($OfflineFixture) {
                    Wait-Ui { (Invoke-Page 'document.querySelectorAll(".tile img").length>0') -eq 'true' } 'character icons'
                    Save-Preview 'offline'
                    $null=Invoke-Page 'visit("gallery")'
                    Wait-Ui { (Invoke-Page 'document.querySelector("button.photo img")?.naturalWidth>0') -eq 'true' } 'offline picture'
                }
                $null=Invoke-Page 'visit("inventory")'
                Wait-Ui { (Invoke-Page '!!document.querySelector("input[type=search]")') -eq 'true' } 'inventory'
                $null=Invoke-Page 'Array.from(document.querySelectorAll(".chips button")).find(b=>b.textContent.includes("Wardrobe")).click();const s=document.querySelector("input[type=search]");s.value="40103301";s.dispatchEvent(new Event("input"))'
                Wait-Ui { (Invoke-Page 'document.querySelector(".tile img")?.naturalWidth>0 && document.querySelector(".tile").innerText.includes("Base suit")') -eq 'true' } 'base suit'
                $null=Invoke-Page 'visit("settings")'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".chips button")') -eq 'true' } 'suit options'
                $null=Invoke-Page 'press("Original")'
                Wait-Ui { $settings.Count -gt 0 } 'suit change'
                if ($settings[0] -or $requests.Count) { throw 'Unexpected online request or suit setting.' }
            } else {
                Assert-Page 'return document.getElementById("counts").innerText==="1 player online" && document.querySelector("#funds .coins b").innerText==="1,200"' 'top bar'
                Wait-Ui { (Invoke-Page 'document.body.classList.contains("studio")') -eq 'true' } 'Studio default'
                $null=Invoke-Page 'document.querySelector("#appearance").click()'
                Wait-Ui { (Invoke-Page 'document.body.classList.contains("studio")') -eq 'false' } 'Sakura theme'
                $null=Invoke-Page 'document.querySelector("#appearance").click()'
                Wait-Ui { (Invoke-Page 'document.body.classList.contains("studio")') -eq 'true' } 'Studio theme'
                $null=Invoke-Page 'press("Edit profile");press("Add note");document.querySelector("#modal textarea").value="My note";press("Pin note")'
                Assert-Page 'return document.querySelector(".board-stage .banner .pinboard .note").innerText==="My note"' 'cover pins'
                $null=Invoke-Page 'document.querySelector("[aria-label=\"Undo pinboard change\"]").click()'
                Assert-Page 'return !document.querySelector(".piece.note")' 'undo pin'
                $null=Invoke-Page 'press("Cancel")'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".profile-feed")') -eq 'true' } 'discard edits'
                $null=Invoke-Page 'visit("contests")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".ct-energy strong")?.textContent==="4 / 10"') -eq 'true' } 'contest vote energy'
                $null=$shopType.GetMethod("ShowGallery",$flags).Invoke($view,$null)
                Wait-Ui { (Invoke-Page 'document.querySelector("main").innerText.includes("In-game photos save automatically.")') -eq 'true' } 'game gallery'
                Assert-Page 'return !document.querySelector("input[type=file]") && !document.querySelector("dialog").open' 'automatic gallery without uploads'
                $null=Invoke-Page 'document.querySelector(".photo-open").click()'
                Wait-Ui { (Invoke-Page 'document.querySelector(".photo-stage img")?.naturalWidth > 0') -eq 'true' } 'individual photo'
                $null=Invoke-Page 'document.querySelector(".reactbar .like").click()'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".reactbar .liked")') -eq 'true' } 'photo like'
                $null=Invoke-Page '(()=>{const t=document.querySelector(".write input"); t.value="Great shot"; t.dispatchEvent(new Event("input")); document.querySelector(".write button").click()})()'
                Wait-Ui { (Invoke-Page 'document.querySelector(".response-text")?.innerText==="Great shot"') -eq 'true' } 'photo comment'
                $null=Invoke-Page 'document.querySelector(".overflow-actions").click()'
                Wait-Ui { (Invoke-Page 'document.body.innerText.includes("Delete photo")') -eq 'true' } 'photo menu'
                $null=Invoke-Page 'visit("gacha")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".prize-rate")?.textContent==="100%"') -eq 'true' } 'gacha rates'
                $null=Invoke-Page 'press("Drop rates")'
                Assert-Page 'return document.querySelector(".rate-table")?.innerText.includes("Adds 100 XP.")' 'reward information'
                $null=Invoke-Page 'document.querySelector("dialog .close").click(); visit("shop")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".tile b")?.textContent==="Egg"') -eq 'true' } 'linked launcher shop'
                $null=Invoke-Page 'document.querySelector(".tile").click()'
                Assert-Page 'return document.querySelector(".order-detail").innerText.includes("Adds 100 XP.") && document.querySelector(".order-summary").innerText.includes("900")' 'purchase details'
                $null=Invoke-Page 'press("Review purchase");press("Buy")'
                Wait-Ui { $requests.Contains('buy') } 'out-of-game purchase'
                if (($requests | Where-Object { $_ -eq 'buy' } | Measure-Object).Count -ne 1) { throw 'Unexpected number of orders.' }
                Wait-Ui { (Invoke-Page '!document.querySelector("dialog").open') -eq 'true' } 'receipt closed'
                $null=Invoke-Page 'press("Purchase history")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".log-entry")?.innerText.includes("900")') -eq 'true' } 'purchase history'
                $null=Invoke-Page 'press("Gem Shop")'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".gem-pack")') -eq 'true' } 'gem pack previews'
                $null=Invoke-Page 'document.querySelector(".gem-pack").click()'
                Assert-Page 'return document.querySelector("dialog[open]").innerText.includes("never will")' 'pack notice'
                $null=Invoke-Page 'press("Got it")'
                if ($requests.Contains('claim')) { throw 'Display packs cannot grant gems.' }
                $null=Invoke-Page 'visit("activity")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".log-entry")?.innerText.includes("Stage 2")') -eq 'true' } 'game log'
                Assert-Page 'return document.querySelector(".log-tabs button.on")?.innerText==="All"' 'all activity selected'
                $null=Invoke-Page 'press("Dates")'
                Assert-Page 'return document.querySelector(".journal-day .log-date") && !document.querySelector(".log-dates").hidden' 'journal filters'
            }
        } catch {
            if ($web.CoreWebView2) { Write-Output (Invoke-Page 'document.body.innerText.slice(0,400)') }
            throw
        } finally { $dialog.Close() }
    }
} finally {
    $env:TLR_THEME_DIRECTORY = $previousThemeDirectory
    $social.Dispose()
    $game.Close()
    $app.Shutdown()
}
'Player Club offline profile, base suit, linked account and out-of-game purchase passed.'
