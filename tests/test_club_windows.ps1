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
function Select-ClubTool([string]$Title) {
    Wait-Ui { @($app.Windows | Where-Object Title -eq $Title).Count -eq 1 } $Title
    $tool = $app.Windows | Where-Object Title -eq $Title
    $script:web = $tool.Content
    Wait-Ui { $null -ne $web.CoreWebView2 } 'tool initialization'
    Wait-Ui { (Invoke-Page '!!document.body?.dataset.surface') -eq 'true' } 'standalone page'
    $null=Invoke-Page 'window.press = title=>[...document.querySelectorAll("button")].find(el=>el.textContent.trim()===title).click()'
    return $tool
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
    '{"progress":{"name":"Cloud","level":500,"cleared":3,"totalStages":304,"wins":1},"history":[{"stage":23,"kind":"battle","name":"Quest A","status":"cleared"}],"teams":[],"characters":[{"id":1,"name":"Player"},{"id":2,"name":"Second player"},{"id":3,"name":"Third player"},{"id":4,"name":"Fourth player"},{"id":5,"name":"Fifth player"},{"id":6,"name":"Sixth player"},{"id":7,"name":"Seventh player"},{"id":8,"name":"Eighth player"}],"cards":[],"gallery":[],"inventory":[],"inventoryVersion":"first","wallet":{"coins":999999994,"gems":2114,"points":1,"infiniteGems":false},"equipment":[{"id":40103301,"kind":1,"name":"Suit","count":1,"model":33,"color":1,"characterId":1,"rarity":4},{"id":40100200,"kind":1,"name":"Second","count":0,"model":2,"characterId":1},{"id":40203301,"kind":1,"name":"Suit 2","count":1,"model":33,"color":1,"characterId":2,"rarity":4},{"id":20013100,"kind":1,"name":"Uniform","count":1,"characterId":1,"model":1,"starter":true,"rarity":3},{"id":1,"kind":3,"name":"Standing","motion":1,"count":1},{"id":2,"kind":5,"name":"Classroom","count":1,"model":2},{"id":3,"kind":5,"name":"Beach","count":1,"model":3}]}'
}
$edits = [System.Collections.Generic.List[object]]::new()
if (!$OfflineFixture) {
    # One verified card, one scene without an image and a leftover native slot.
    # The viewer should expose only the first entry.
    $frame = [Windows.Media.Imaging.BitmapFrame]::Create([uri](Join-Path $PSScriptRoot '../tools/launcher/ToLoveRu.png'))
    $encoder = [Windows.Media.Imaging.JpegBitmapEncoder]::new()
    $encoder.Frames.Add($frame)
    $buffer = [IO.MemoryStream]::new()
    $encoder.Save($buffer)
    $sample = $buffer.ToArray()
    $buffer.Dispose()
    $sha = [Security.Cryptography.SHA256]::Create()
    $digest = [BitConverter]::ToString($sha.ComputeHash($sample)).Replace('-','').ToLowerInvariant()
    $sha.Dispose()
    [IO.File]::WriteAllBytes((Join-Path $work "$digest.jpg"),$sample)
    $offline = $offline.Replace('"cards":[],"gallery":[]', '"cards":[{"id":11,"name":"Saved","hasPhoto":true,"characterId":1,"outfit":20013100,"pose":1,"background":2,"scene":{"expression_motion":0,"pose_play_time":25,"costume_model":1,"camera_pos_x":0,"camera_pos_y":14,"camera_pos_z":29,"camera_target_x":0,"camera_target_y":14,"camera_target_z":0,"face_target_x":15,"face_target_y":14,"face_target_z":4,"eye_target_x":15,"eye_target_y":14,"eye_target_z":4}},{"id":12,"name":"Missing"}],"gallery":[{"id":-3,"name":"Orphan","hasPhoto":true}],"cachedPhotos":{"11":"' + $digest + '"}')
}
$walletEdits = [System.Collections.Generic.List[object]]::new()
$wallet = @{coins=999999994;gems=2114;points=1;infiniteGems=$false}
$activities=@{config=$null; actions=[System.Collections.Generic.List[string]]::new()}
$settings = [System.Collections.Generic.List[bool]]::new()
$requests = [System.Collections.Generic.List[string]]::new()
$read = [Func[string,string,Threading.Tasks.Task[string]]]{
    param($action,$body)
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    if ($action -eq 'inventory' -and !$OfflineFixture) {
        $change = $body | ConvertFrom-Json
        $edits.Add($change)
        $reply.SetResult((@{count=$change.count;inventoryVersion="edit$($edits.Count)"} | ConvertTo-Json -Compress))
    } elseif ($action -eq 'wallet' -and !$OfflineFixture) {
        $change = $body | ConvertFrom-Json
        $walletEdits.Add($change)
        $wallet[$change.currency] += $change.amount
        $reply.SetResult((@{wallet=$wallet;inventoryVersion="wallet$($walletEdits.Count)"} | ConvertTo-Json -Compress))
    } elseif ($action -eq 'offlineActivities') {
        $op = $body | ConvertFrom-Json
        if ($op.action -eq 'list' -and $activities.config) {
            $reply.SetResult((@{config=$activities.config;items=@(@{id=1001;name='Green egg'},@{id=1002;name='Red egg'});version='first';
                now=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds();revision='catalog2';progress=@{cards=1;cleared=3};
                entries=,@(11);claimed=@($false);ready=@(0);
                history=@(@{title='New gift 1';kind=0;id=1001;amount=1;time=1700000000})} | ConvertTo-Json -Compress -Depth 10))
        } elseif ($op.action -eq 'list') {
            $reply.SetResult('{"config":{"stock":null,"draws":[],"events":[],"contests":[]},"items":[{"id":1001,"name":"Green egg"},{"id":1002,"name":"Red egg"}],"revision":"catalog1","version":"first","progress":{"cleared":3,"cards":1}}')
        } elseif ($op.action -eq 'save' -and $op.revision -eq 'catalog1') {
            $config = $op.config
            if ($config.stock.Count -ne 1 -or $config.stock[0] -ne 1002 -or
                $config.draws[0].prizes.Count -ne 2 -or $config.draws[0].prizes[0].id -ne 1001 -or
                $config.draws[0].prizes[0].weight -ne 3 -or $config.draws[0].cost -ne 1 -or
                $config.events[0].goal -ne 'cleared' -or $config.contests[0].limit -ne 5 -or
                $config.offers[0].cooldown -ne 2 -or $config.gifts[0].repeat -ne 'manual' -or
                $config.news.Count -ne 1 -or $config.welcome -ne 'Welcome to Club') {
                throw 'Advanced lost a setting while switching categories.'
            }
            $activities.config=$op.config
            $reply.SetResult('{"revision":"catalog2"}')
        } elseif ($op.action -in 'gift','draw','claim','enter','buy' -and $op.revision -eq 'catalog2' -and $op.index -eq 0) {
            if ($op.action -eq 'enter' -and ($op.cards.Count -ne 1 -or $op.cards[0] -ne 11)) {
                throw 'Private contest did not keep its saved photo card.'
            }
            $activities.actions.Add($op.action)
            if ($op.action -eq 'enter') { $reply.SetResult('{"saved":true}') }
            else { $reply.SetResult('{"prize":{"kind":0,"id":1001,"amount":1},"inventoryVersion":"reward"}') }
        } else {throw 'Unexpected activity edit.'}
    } elseif ($action -eq 'unlockStory' -and $body -eq '2108001') {
        $reply.SetResult('{"scenes":[{"id":2108001,"title":"Extra","category":2,"completed":false,"lines":[{"character":0,"text":"Extra line","speaker":"","background":1}]}],"portraits":{},"backgrounds":{}}')
    } elseif ($action -eq 'library') {
        $reply.SetResult('{"scenes":[{"id":1100001,"title":"Introduction","category":1,"completed":true,"lines":[{"speaker":"Cloud","character":1,"text":"First"},{"speaker":"Rain","text":"Second"}]},{"id":5001001,"title":"Event","category":5,"completed":false,"lines":[{"speaker":"Cloud","text":"Available"}]}],"lockedScenes":[{"id":2108001,"title":"Extra","category":2,"completed":false,"locked":true}],"totalScenes":91,"portraits":{"1":["","",""]},"backgrounds":{}}')
    } elseif ($action -ne 'collection') { throw 'Unexpected offline operation.' }
    elseif ($body -and $OfflineFixture) {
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
        'profile' { '{"mine":true,"person":{"code":100000000,"name":"Cloud","online":true},"progress":{"name":"Cloud","level":44},"page":{"theme":"mint","bio":"Hello","stickers":[],"privacy":{"gallery":"private"}},"characters":[{"id":1,"name":"Player"}],"inventory":[],"equipment":[],"gallery":[],"photos":[{"id":73,"event":71,"caption":"Garden","created":1760000000,"likes":0,"liked":false,"count":0}],"cards":[{"id":3000000013,"characterId":4,"name":"Sky","hasPhoto":true,"outfit":20043100}],"photoCards":[3000000013],"gifts":[],"missions":[],"history":[],"teams":[]}' }
        'cardScene' {
            if ($command.params.id -ne 3000000013 -or $command.params.code) { throw 'Incorrect card request.' }
            '{"mine":true,"characters":[{"id":4,"name":"Player"}],"cards":[{"id":3000000013,"name":"Sky","characterId":4,"outfit":20043100,"pose":4006,"background":3,"scene":{"pose_play_time":27.5,"pose_play_rot_y":0,"expression_motion":0,"camera_pos_x":11.5,"camera_pos_y":9.7,"camera_pos_z":8.8,"camera_target_x":0,"camera_target_y":9.2,"camera_target_z":-0.4,"face_target_x":12,"face_target_y":11,"face_target_z":-1,"eye_target_x":11.5,"eye_target_y":9.7,"eye_target_z":8.8}}],"equipment":[{"id":20043100,"kind":1,"characterId":4,"model":1,"color":0,"count":1,"rarity":3,"name":"Uniform"},{"id":4006,"kind":3,"characterId":4,"motion":2002,"count":1,"name":"Special"},{"id":3,"kind":5,"model":3,"count":1,"name":"Sea"}]}'
        }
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
function Assert-ThemeSettings {
    $startWidth = $dialog.Width
    $dialog.Width = $dialog.MinWidth
    Wait-Ui { (Invoke-Page 'window.innerWidth <= 575 && document.querySelector("#navtoggle").offsetWidth > 0') -eq 'true' } "$mode compact menu"
    Assert-Page 'const bar=document.querySelector("header");return bar.scrollWidth<=bar.clientWidth && !bar.querySelector("#exit,#appearance,[aria-label=Close],[data-studio]")' 'compact header'
    $null=Invoke-Page 'document.querySelector("#navtoggle").click()'
    Wait-Ui { (Invoke-Page 'document.querySelector("#navtoggle").ariaExpanded==="true" && !document.querySelector("#shade").hidden') -eq 'true' } "$mode menu expanded"
    $null=Invoke-Page 'visit("settings")'
    Wait-Ui { (Invoke-Page 'document.querySelectorAll(".theme-choices button").length===2 && document.querySelector("#shade").hidden') -eq 'true' } "$mode Appearance"
    Assert-Page 'return document.body.classList.contains("studio") && document.querySelector(".theme-choices [data-studio=true]").ariaPressed==="true"' 'Studio default'
    $nativeStudio=$client.GetType("DesktopTheme").GetProperty("IsStudio")
    $null=Invoke-Page 'document.querySelector(".theme-choices [data-studio=false]").click()'
    Wait-Ui { (Invoke-Page '!document.body.classList.contains("studio") && document.querySelector(".theme-choices [data-studio=false]").ariaPressed==="true"') -eq 'true' } "$mode Sakura theme"
    if ($nativeStudio.GetValue($null)) { throw "$mode theme did not reach Windows." }
    $null=Invoke-Page 'document.querySelector(".theme-choices [data-studio=true]").click()'
    Wait-Ui { (Invoke-Page 'document.body.classList.contains("studio") && document.querySelector(".theme-choices [data-studio=true]").ariaPressed==="true"') -eq 'true' } "$mode Studio theme"
    if (!$nativeStudio.GetValue($null)) { throw "$mode theme did not return to Studio." }
    $dialog.Width = $startWidth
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
        $project = (Split-Path -Parent $PSScriptRoot)
        $hasModels = Test-Path -LiteralPath (Join-Path $project 'tologra-revival-v014.apk')
        $assets = [Activator]::CreateInstance($client.GetType("ClubScene"),$flags,$null,@($work.PSObject.BaseObject,$project.PSObject.BaseObject),$null)
        $shopType.GetProperty('SceneAssets',$flags).SetValue($view,$assets)
        if ($mode -eq 'offline') {
            $identityType = $client.GetType("ClubPortrait")
            $identity = $identityType.GetMethod("Load",$static).Invoke($null,@($work.PSObject.BaseObject))
            $shopType.GetProperty("OfflineIdentity",$flags).SetValue($view,$identity)
            if (!$OfflineFixture) {
                $shopType.GetProperty("OfflinePhotoFolder",$flags).SetValue($view,$work.PSObject.BaseObject)
                $identityType.GetField('pending',$flags).SetValue($identity,[Convert]::ToBase64String($sample))
                $change = [Collections.Generic.Dictionary[string,object]]::new()
                $change['name']='Cloud'; $change['bio']='Test'; $change['picture']='picked'; $change['theme']='night'
                $identityType.GetMethod('Save',$flags).Invoke($identity,@($change))
            }
        }
        $dialog = $shopType.GetField('dialog',$flags).GetValue($view)
        $web = $dialog.Content
        try {
            $dialog.ShowInTaskbar = $false
            $dialog.ShowActivated = $false
            $dialog.WindowStartupLocation = 'Manual'
            $dialog.Left = $dialog.Top = -20000
            $view.Show()
            if (!$game.IsEnabled -or !$launcher.IsEnabled -or $dialog.Owner) { throw 'Player Club blocked another window.' }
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
            Assert-Page 'return !document.querySelector("header #exit,header #appearance") && !!document.querySelector("nav [data-tab=settings]")' 'settings-only theme access'
            if ($mode -eq 'online') {
                Wait-Ui { (Invoke-Page "!!document.querySelector('.profile-feed .profile-blank')") -eq 'true' } 'profile feed'
                $null=Invoke-Page 'document.querySelector("[data-tab=characters]").click()'
            }
            Wait-Ui { (Invoke-Page "!!document.querySelector('.tile')") -eq 'true' } "$mode characters"
            Assert-Page 'return !document.querySelector("#account").innerText.includes("undefined") && document.querySelector("#account").innerText.includes("Lv.")' 'level'
            $null=Invoke-Page 'window.visit = id=>document.querySelector("nav [data-tab="+id+"]").click();window.press = title=>[...document.querySelectorAll("button")].find(el=>el.textContent.trim()===title).click()'
            if ($mode -eq 'offline') {
                Assert-Page 'return getComputedStyle(document.querySelector(".hero")).backgroundColor==="rgba(0, 0, 0, 0)"' 'no white profile band'
                Assert-Page 'return !document.querySelector("nav [data-tab=chat],nav [data-tab=shop],nav [data-tab=contests],.profile-feed")' 'isolation'
                if (!$OfflineFixture) {
                    # Advanced has its own WebView. Keep an unsaved name in Edit profile across the round trip.
                    $clubWeb=$web
                    $null=Invoke-Page 'press("Edit profile");const editor=document.querySelector("dialog[open] .local-editor");editor.querySelector("input").value="Local";[...editor.querySelectorAll("button")].find(b=>b.textContent.trim()==="Advanced").click()'
                    $manager=Select-ClubTool ("Advanced " + [char]0xB7 + " Offline session")
                    if ($manager.Owner -or !$dialog.IsEnabled -or !$game.IsEnabled) { throw 'Advanced blocked the player windows.' }
                    Wait-Ui { (Invoke-Page 'document.querySelector(".manager-nav [aria-current=page]")?.dataset.key==="draws"') -eq 'true' } 'default Advanced page'
                    $null=Invoke-Page 'window.panel=key=>document.querySelector(".manager-nav [data-key="+key+"]").click();window.fill=(label,value)=>{const a=[...document.querySelectorAll(".rule-body [aria-label]")].find(el=>el.ariaLabel===label);a.value=value;a.dispatchEvent(new Event("input",{bubbles:true}))}'
                    $null=Invoke-Page 'press("Add draw");press("Add prize");fill("Weight",3);fill("Cost per draw",1)'
                    Assert-Page 'return [...document.querySelectorAll(".rule-rate")].map(e=>e.textContent).join(",")==="75.00%,25.00%"' 'weighted prize chances'
                    $null=Invoke-Page 'panel("stock")'
                    Wait-Ui { (Invoke-Page 'document.querySelectorAll(".rule-item input").length===2') -eq 'true' } 'offline shop stock'
                    $null=Invoke-Page 'document.querySelector(".rule-item input").click();panel("events");press("Add event");panel("contests");press("Add contest")'
                    $null=Invoke-Page 'panel("offers");press("Add offer");fill("Cooldown (hours)",2);panel("welcome");fill("Welcome message","Welcome to Club");panel("news");press("Add notice");panel("gifts");press("Add gift")'
                    Assert-Page 'return document.querySelector(".send-gift").disabled && document.querySelector(".manager").innerText.includes("Unsaved changes")' 'no manual gifts before save'
                    $null=Invoke-Page 'press("Save changes")'
                    Wait-Ui { $activities.config -and (Invoke-Page 'document.querySelector(".manager").innerText.includes("Saved on this PC") && !document.querySelector(".send-gift").disabled') -eq 'true' } 'save all Advanced sections'
                    $null=Invoke-Page 'press("Send now");press("Send")'
                    Wait-Ui { $activities.actions.Contains('gift') -and (Invoke-Page '!document.querySelector("dialog[open]")') -eq 'true' } 'manual gift delivered'
                    $manager.Close()
                    $web=$clubWeb
                    Assert-Page 'return document.querySelector("dialog[open] .local-editor input")?.value==="Local"' 'profile draft survived Advanced'
                    $null=Invoke-Page 'press("Save profile")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".hero h1")?.textContent==="Local"') -eq 'true' } 'saved profile'
                    $stored = $identityType.GetMethod("Load",$static).Invoke($null,@($work.PSObject.BaseObject))
                    if ($stored.name -ne 'Local' -or !$stored.picture) { throw 'Offline profile did not persist.' }
                    Wait-Ui { (Invoke-Page 'document.querySelector("#account .avatar img")?.naturalWidth>0') -eq 'true' } 'saved portrait'
                    $null = Invoke-Page 'visit("gallery")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".album-grid img")?.naturalWidth>0') -eq 'true' } 'local photo cache'
                    Assert-Page 'return document.querySelectorAll(".album-grid button.photo").length===1' 'exclude unmatched shots'
                    $null = Invoke-Page 'document.querySelector(".album-grid button.photo").click()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".album-zoom")') -eq 'true' } 'private album viewer'
                    Assert-Page 'const zoom=document.querySelector(".album-zoom");zoom.click();return zoom.classList.contains("zoomed")' 'private album zoom'
                    $clubWeb=$web
                    if ($hasModels) {
                        $null = Invoke-Page 'press("View in 3D")'
                        $preview=Select-ClubTool '3D photo mode'
                        Wait-Ui { (Invoke-Page 'document.querySelector(".scene-canvas")?.dataset.triangles>1000') -eq 'true' } 'saved 3D card'
                        Assert-Page 'const c=document.querySelector("canvas");window.before=c.toDataURL();return before.length>10000 && c.dataset.view==="0.000,0.000,29.000,0.000,14.000,0.000"' 'card camera'
                        Assert-Page 'const c=document.querySelector("canvas");window.savedForward=c.dataset.headForward;return Number(savedForward.split(",")[0])>0.85' 'uniform portrait holds its saved sideways look past sixty degrees'
                        Assert-Page 'const c=document.querySelector("canvas");c.dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowRight"}));return before!==c.toDataURL() && c.dataset.headForward===savedForward && !c.dataset.view.startsWith("0.000,")' 'orbit 3D mesh'
                        $null=Invoke-Page 'press("Edit scene")'
                        $editor=Select-ClubTool 'Scene editor'
                        Wait-Ui { (Invoke-Page 'document.querySelector("input[type=range]")?.value==="25"') -eq 'true' } 'saved pose frame'
                        $null=Invoke-Page 'press("Restore card")'
                        $web=$preview.Content
                        Wait-Ui { (Invoke-Page 'document.querySelector(".scene-status").hidden && document.querySelector("canvas").dataset.view.startsWith("0.000,")') -eq 'true' } 'original camera'
                        Assert-Page 'return document.querySelector("canvas").dataset.headForward===savedForward' 'restored portrait direction'
                        $preview.Close()
                        if ($editor.IsVisible) { throw 'Closing the preview left its editor open.' }
                        $web=$clubWeb
                        Assert-Page 'return !!document.querySelector("dialog[open] .album-zoom")' 'album remains open'
                    }
                    $null=Invoke-Page 'document.querySelector("#dialog").close()'
                    $shopType.GetMethod('ShowSection',$flags).Invoke($view,@("story"))
                    $reader=Select-ClubTool 'Read story'
                    if ($reader.Owner -or !$dialog.IsEnabled) { throw 'Reader blocked the Club.' }
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".story-episode")') -eq 'true' } 'episode selector'
                    Assert-Page 'return !document.querySelector(".novel-text") && document.querySelectorAll(".story-groups button").length===3 && !!document.querySelector("[data-category=\"2\"]")' 'accessible story categories'
                    $null = Invoke-Page 'document.querySelector(".story-episode").click()'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".novel-text p")?.textContent==="First"') -eq 'true' } 'story route'
                    $null = Invoke-Page 'press("Next")'
                    Assert-Page 'return document.querySelector(".novel-text p").textContent==="Second"' 'next line'
                    $null = Invoke-Page 'press("Finish")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".story-shelf")') -eq 'true' } 'finish returns to selector'
                    Assert-Page 'document.querySelector(".story-groups [data-category=\"5\"]").click();return document.querySelector(".story-caption b").textContent==="Event"' 'choose unlocked event'
                    $null=Invoke-Page 'document.querySelector("[data-category=\"2\"]").click();document.querySelector(".story-episode.locked").dispatchEvent(new MouseEvent("contextmenu",{bubbles:true,cancelable:true}));press("Unlock")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".novel-text p")?.textContent==="Extra line"') -eq 'true' } 'reader only unlock by right click'
                    $web=$clubWeb
                    $null = Invoke-Page 'visit("studio")'
                    Wait-Ui { (Invoke-Page 'document.querySelectorAll(".actor-choice").length===8') -eq 'true' } 'choose character before opening 3D'
                    $null = Invoke-Page 'document.querySelector(".actor-choice").click()'
                    $preview=Select-ClubTool '3D photo mode'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".scene-canvas")') -eq 'true' } 'photo mode'
                    if ($hasModels) {
                        Wait-Ui { (Invoke-Page 'document.querySelector(".scene-canvas").dataset.triangles>1000') -eq 'true' } '3D character'
                        $null=Invoke-Page 'window.startModel=document.querySelector("canvas").dataset.triangles'
                    }
                    $null=Invoke-Page 'press("Edit scene")'
                    $editor=Select-ClubTool 'Scene editor'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".scene-pick")') -eq 'true' } 'editor fields'
                    if ($editor.Owner -ne $preview -or !$preview.IsEnabled -or !$dialog.IsEnabled -or !$reader.IsEnabled -or
                        $preview.ResizeMode -ne 'CanResize') { throw 'Independent 3D windows unavailable.' }
                    $preview.Width -= 75
                    Wait-Ui { [math]::Abs($preview.Left + $preview.ActualWidth - $editor.Left) -lt 3 } 'editor follows preview'
                    $null=Invoke-Page 'window.pickField=name=>document.querySelector(".scene-pick[data-field="+name+"]");window.choose=(name,id)=>{pickField(name).click();document.querySelector("[data-choice="+CSS.escape(String(id))+"]").click()};pickField("outfit").click()'
                    Assert-Page 'return document.querySelectorAll(".scene-option").length===3 && document.querySelector(".scene-option[aria-pressed=true]").innerText.includes("Uniform") && document.querySelector(".scene-option .rank-4").innerText==="SSR"' 'owned only, default outfit and rarity'
                    $null=Invoke-Page 'document.querySelector(".scene-option .rank-4").click()'
                    Wait-Ui { (Invoke-Page '!document.querySelector("dialog[open]") && !!pickField("outfit").querySelector(".rank-4")') -eq 'true' } 'switch outfit'
                    if ($hasModels) {
                        $web=$preview.Content
                        Wait-Ui { (Invoke-Page 'document.querySelector(".scene-status").hidden && document.querySelector("canvas").dataset.triangles!==startModel') -eq 'true' } 'switch outfit mesh'
                        $web=$editor.Content
                    }
                    foreach ($entry in @("background,3,Beach","pose,1,Standing","face,2,Expression 2","actor,2,Second player")) {
                        $key,$id,$expected=$entry.Split(',')
                        $null=Invoke-Page "choose('$key',$id)"
                        Wait-Ui { (Invoke-Page "!document.querySelector('dialog[open]') && pickField('$key').innerText.includes('$expected')") -eq 'true' } "selected $key"
                    }
                    Assert-Page 'return !!pickField("outfit").querySelector(".rank-4") && pickField("pose").innerText.includes("Standing") && pickField("background").innerText.includes("Beach") && pickField("face").innerText.includes("Expression 2")' 'keep compatible selections'
                    foreach ($key in 'outfit','background','pose','face') {
                        $null=Invoke-Page "choose('$key',0)"
                        Wait-Ui { (Invoke-Page "!document.querySelector('dialog[open]') && pickField('$key').innerText.includes('None')") -eq 'true' } "clear $key"
                    }
                    if ($hasModels) {
                        $web=$preview.Content
                        Wait-Ui { (Invoke-Page 'document.querySelector(".scene-status").hidden && document.querySelector("canvas").dataset.characterScale==="0.92"') -eq 'true' } 'gym uniform and neutral scene'
                        foreach ($shape in @('3,0.92,bs_sm','4,0.93,bs_sm','5,0.93,bs_sm','6,0.97,bs_la','7,0.98,bs_la','8,0.9,bs_sm','1,1,bs_la')) {
                            $actor,$scale,$cut=$shape.Split(',')
                            $web=$editor.Content
                            $null=Invoke-Page "choose('actor',$actor)"
                            Wait-Ui { (Invoke-Page '!document.querySelector("dialog[open]")') -eq 'true' } 'choose next character'
                            $web=$preview.Content
                            Wait-Ui { (Invoke-Page "document.querySelector('.scene-status').hidden && document.querySelector('canvas').dataset.actor==='$actor'") -eq 'true' } "character $actor rendered"
                            Assert-Page "const c=document.querySelector('canvas');return c.dataset.characterScale==='$scale' && c.dataset.costumeNode==='$cut' && c.dataset.triangles>1000" "character $actor scale and outfit variant"
                        }
                    }
                    $web=$clubWeb
                    $null=Invoke-Page 'visit("activity")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".local-log .log-record")?.innerText.includes("Quest A")') -eq 'true' } 'offline log while tools open'
                    Assert-Page 'const s=document.querySelector(".local-log select");s.value="failed";s.dispatchEvent(new Event("change"));return !!document.querySelector(".log-blank") && document.querySelector(".log-stats").innerText.includes("304")' 'filter quests'
                    Assert-Page 'document.querySelector(".log-tabs [data-tab=teams]").click();return document.querySelector(".log-blank").innerText.includes("No teams")' 'empty teams'
                    $preview.Close()
                    $reader.Close()
                }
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
                if (!$OfflineFixture) {
                    Assert-Page 'const filters=Array.from(document.querySelectorAll(".wardrobe-filters select"));return filters.length===3 && new Set(filters.map(s=>s.offsetTop)).size===1' 'ownership, rarity and order share one row'
                    $null=Invoke-Page 'window.manage=()=>document.querySelector(".tile").dispatchEvent(new MouseEvent("contextmenu",{bubbles:true,cancelable:true}));manage()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".piece-editor") && !document.querySelector(".collection-piece .overflow-actions")') -eq 'true' } 'offline wardrobe actions'
                    $null=Invoke-Page 'const amount=document.querySelector("#modal input");amount.value="3";amount.dispatchEvent(new Event("input"));press("Save quantity")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".tile").innerText.includes("3") && !document.querySelector("dialog[open]")') -eq 'true' } 'quantity update'
                    $null=Invoke-Page 'manage()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".piece-actions .remove")') -eq 'true' } 'remove action'
                    $null=Invoke-Page 'press("Remove");press("Remove")'
                    Wait-Ui { (Invoke-Page '!document.querySelector(".tile")') -eq 'true' } 'wardrobe removal'
                    $null=Invoke-Page 'const own=document.querySelector("select[aria-label=Ownership]");own.value="all";own.dispatchEvent(new Event("change"));manage()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".tile.locked") && !!document.querySelector(".piece-editor") && !document.querySelector(".collection-piece .overflow-actions")') -eq 'true' } 'show locked'
                    $null=Invoke-Page 'press("Unlock")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".tile:not(.locked)") && !document.querySelector("dialog[open]")') -eq 'true' } 'unlock'
                    if ($edits.Count -ne 3 -or $edits[0].id -ne 40103301 -or $edits[0].kind -ne 1 -or
                        $edits[0].count -ne 3 -or $edits[1].count -ne 0 -or $edits[2].count -ne 1 -or
                        $edits[0].version -ne 'first' -or $edits[2].version -ne 'edit2') {throw 'Unexpected wardrobe edit.'}

                    $null=Invoke-Page 'window.funds=key=>document.querySelector("#funds button."+key).click();window.setAmount=n=>{const a=document.querySelector(".wallet-edit input");a.value=n;a.dispatchEvent(new Event("input"))};funds("coins");setAmount(6)'
                    Assert-Page 'return document.querySelector(".wallet-edit .primary").disabled && document.querySelector(".wallet-edit input").max==="5"' 'prevent overflowing wallet'
                    $null=Invoke-Page 'press("Cancel");funds("coins");press("Max");press("Add coins")'
                    Wait-Ui { (Invoke-Page '!document.querySelector("dialog[open]") && document.querySelector("#funds .coins b").textContent==="999,999,999"') -eq 'true' } 'coin cap'
                    $null=Invoke-Page 'funds("coins")'
                    Assert-Page 'return document.querySelector(".wallet-edit").innerText.includes("maximum balance") && !document.querySelector(".wallet-edit input")' 'explain coin cap'
                    $null=Invoke-Page 'document.querySelector("dialog").close();funds("gems");setAmount(12)'
                    Assert-Page 'return document.querySelector(".wallet-result").textContent==="2,126 gems"' 'preview gems'
                    $null=Invoke-Page 'press("Add gems")'
                    Wait-Ui { (Invoke-Page '!document.querySelector("dialog[open]") && document.querySelector("#funds .gems b").textContent==="2,126"') -eq 'true' } 'add gems'
                    $null=Invoke-Page 'funds("points");setAmount(0)'
                    Assert-Page 'return document.querySelector(".wallet-edit .primary").disabled' 'no zero FP'
                    $null=Invoke-Page 'setAmount(89);document.querySelector(".wallet-edit input").dispatchEvent(new KeyboardEvent("keydown",{key:"Enter"}))'
                    Wait-Ui { (Invoke-Page '!document.querySelector("dialog[open]") && document.querySelector("#funds .points b").textContent==="90"') -eq 'true' } 'add FP'
                    if ($walletEdits.Count -ne 3 -or $walletEdits[0].version -ne 'edit3' -or
                        $walletEdits[1].version -ne 'wallet1' -or $walletEdits[2].version -ne 'wallet2' -or
                        $walletEdits[0].balance -ne 999999994 -or $walletEdits[1].balance -ne 2114 -or
                        $walletEdits[2].balance -ne 1) {throw 'Unexpected offline wallet edit.'}
                    $null=Invoke-Page 'manage()'
                    $null=Invoke-Page 'const updated=document.querySelector(".piece-editor input");updated.value="2";updated.dispatchEvent(new Event("input"));press("Save quantity")'
                    Wait-Ui { $edits.Count -eq 4 } 'wardrobe after wallet'
                    if ($edits[3].version -ne 'wallet3') {throw 'Stale wardrobe version after wallet update.'}
                    $null=Invoke-Page 'visit("localDraws")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".draws .activity-card .primary")') -eq 'true' } 'saved draw settings'
                    Assert-Page 'return document.querySelector(".draws .rate").textContent==="75.00%"' 'saved prize weights'
                    $null=Invoke-Page 'document.querySelector(".activity-card .primary").click()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector("dialog[open] .rule-reward")') -eq 'true' } 'offline gacha result'
                    $null=Invoke-Page 'press("Done");visit("localEvents")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".events .activity-card .primary:enabled")') -eq 'true' } 'event progress'
                    $null=Invoke-Page 'press("Claim reward")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector("dialog[open] .rule-reward")') -eq 'true' } 'offline event reward'
                    $null=Invoke-Page 'press("Done");visit("localContests")'
                    Wait-Ui { (Invoke-Page '!!document.querySelector(".contests .activity-card .primary:enabled")') -eq 'true' } 'saved contest'
                    $null=Invoke-Page 'press("Save entries")'
                    Wait-Ui { (Invoke-Page 'document.querySelector("#toast").textContent.includes("Contest entries saved")') -eq 'true' } 'personal offline contest'
                    $null=Invoke-Page 'visit("localShop")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".shop .activity-card")?.innerText.includes("2 h cooldown")') -eq 'true' } 'offline shop offer'
                    $null=Invoke-Page 'document.querySelector(".shop .activity-card .primary").click()'
                    Wait-Ui { (Invoke-Page '!!document.querySelector("dialog[open] .rule-reward")') -eq 'true' } 'offline pack purchase'
                    $null=Invoke-Page 'press("Done");visit("localGifts")'
                    Wait-Ui { (Invoke-Page 'document.querySelector(".inbox .receipt-row")?.innerText.includes("New gift 1")') -eq 'true' } 'gift history in Inbox'
                    Assert-Page 'const inbox=document.querySelector(".inbox");return inbox.innerText.includes("Welcome to Club") && inbox.innerText.includes("New notice 1")' 'welcome message and active notice'
                    if (($activities.actions -join ',') -ne 'gift,draw,claim,enter,buy') { throw 'Unexpected offline activity action.' }
                }
                Assert-ThemeSettings
                Wait-Ui { (Invoke-Page '!!document.querySelector(".chips button")') -eq 'true' } 'suit options'
                $null=Invoke-Page 'press("Original")'
                Wait-Ui { $settings.Count -gt 0 } 'suit change'
                if ($settings[0] -or $requests.Count) { throw 'Unexpected online request or suit setting.' }
            } else {
                Assert-Page 'return document.getElementById("counts").innerText==="1 player online" && document.querySelector("#funds .coins b").innerText==="1,200"' 'top bar'
                Assert-Page 'return !document.querySelector("#funds button[aria-haspopup=dialog]") && document.querySelector("#funds .gems").title==="Gem Shop"' 'online wallet stays online'
                Assert-ThemeSettings
                $null=Invoke-Page 'document.querySelector("#account").click()'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".profile-feed")') -eq 'true' } 'return to online profile'
                $null=Invoke-Page 'press("Edit profile");press("Add note");document.querySelector("#modal textarea").value="My note";press("Pin note")'
                Assert-Page 'return document.querySelector(".board-stage .banner .pinboard .note").innerText==="My note"' 'cover pins'
                $null=Invoke-Page 'document.querySelector("[aria-label=\"Undo pinboard change\"]").click()'
                Assert-Page 'return !document.querySelector(".piece.note")' 'undo pin'
                $null=Invoke-Page 'press("Cancel")'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".profile-feed")') -eq 'true' } 'discard edits'
                $null=Invoke-Page 'visit("contests")'
                Wait-Ui { (Invoke-Page 'document.querySelector(".ct-energy strong")?.textContent==="4 / 10"') -eq 'true' } 'contest vote energy'
                $null=$shopType.GetMethod("ShowGallery",$flags).Invoke($view,$null)
                Wait-Ui { (Invoke-Page '!!document.querySelector(".album-grid .photo")') -eq 'true' } 'private online album'
                $null=Invoke-Page 'document.querySelector(".album-grid .photo").click()'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".album-zoom")') -eq 'true' } 'online photo'
                $clubWeb=$web
                $null=Invoke-Page 'press("View in 3D")'
                $preview=Select-ClubTool '3D photo mode'
                Wait-Ui { (Invoke-Page '!!document.querySelector(".card-frame canvas")') -eq 'true' } 'online 3D viewer'
                Assert-Page 'return document.querySelector(".scene-caption").innerText.includes("3000000013") && !document.body.innerText.includes("Edit scene")' 'online read-only card'
                if ($hasModels) {
                    Wait-Ui { (Invoke-Page 'document.querySelector("canvas")?.dataset.triangles>1000') -eq 'true' } 'special animation'
                    Assert-Page 'const c=document.querySelector("canvas");return c.dataset.characterScale==="0.93" && c.dataset.costumeNode==="bs_sm" && c.dataset.hair==="transformed" && c.dataset.view.endsWith("0.000,9.200,-0.400") && Math.abs(c.clientWidth/c.clientHeight-9/16)<0.005' 'native scale, cut, hair animation and camera'
                    $null=Invoke-Page 'press("Full view")'
                    Assert-Page 'return !document.querySelector(".card-frame")' 'free viewport'
                }
                $preview.Close()
                $web=$clubWeb
                $null=Invoke-Page 'document.querySelector("#dialog").close();document.querySelector(".gallery-view [data-tab=photos]").click()'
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
'Player Club profile, scene viewer, wardrobe, wallet, themes, personal online cards and purchase passed.'
