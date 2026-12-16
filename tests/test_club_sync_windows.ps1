# Run after tools\launcher\Build.cmd. Uses an isolated social identity and
# in-memory server replies. No emulator, server credentials or game save.
param([string]$BuildDirectory = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName WindowsBase,PresentationCore,PresentationFramework,System.Xaml,System.Web.Extensions
$client = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Join-Path $BuildDirectory 'To Love Ru.exe')))
$app = [Windows.Application]::new()
$app.ShutdownMode = 'OnExplicitShutdown'
$flags = [Reflection.BindingFlags]'Public,NonPublic,Instance'
function Read-ClubsView([string]$Name) {
    $stream = $client.GetManifestResourceStream("$Name.xaml")
    try { [Windows.Markup.XamlReader]::Load($stream) }
    finally { $stream.Dispose() }
}
$app.Resources.MergedDictionaries.Add((Read-ClubsView 'Selectors'))
$launcher = Read-ClubsView 'Launcher'
$work = Join-Path ([IO.Path]::GetTempPath()) ('ClubSync-' + [guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory((Join-Path $work 'controller'))
$revisions = [Collections.Generic.Queue[string]]::new()
$events = [Collections.Generic.List[string]]::new()
$portraits = [Collections.Generic.List[string]]::new()
$icon = [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot '../tools/launcher/ToLoveRu.png')))
$transport = [Func[string,Threading.Tasks.Task[string]]]{
    param($request)
    $command = $request | ConvertFrom-Json
    $data = switch ($command.action) {
        'sync' { '{"me":{"code":100000000,"name":"Cloud"},"online":[],"friends":[],"messages":[],"purchaseRevision":"REV"}' }
        'club' {
            if ($command.op -eq 'welcome') {
                $portraits.Add('welcome')
                '{"me":{"code":100000000,"avatarId":21}}'
            } elseif ($command.op -eq 'media') {
                if (!$command.params.thumbnail) { throw 'Expected a profile thumbnail.' }
                $portraits.Add([string]$command.params.id)
                '{"data":"' + $icon + '"}'
            } else { '{"purchaseRevision":"REV"}' }
        }
        'buy_item' { '{"balance":10,"offers":[],"purchaseRevision":"REV"}' }
        default { throw 'Unexpected social request' }
    }
    $reply = [Threading.Tasks.TaskCompletionSource[string]]::new()
    if ($data.Contains('REV')) { $data = $data.Replace('REV', $revisions.Dequeue()) }
    $reply.SetResult($data)
    $reply.Task
}
$socialType = $client.GetType('SocialHub')
$social = [Activator]::CreateInstance($socialType,[object[]]@(
    $launcher.PSObject.BaseObject,$work.PSObject.BaseObject,'Mock','Club sync',
    $transport.PSObject.BaseObject,[Func[bool]]{$false}))
$social.add_InventoryChanged([Action]{$events.Add('refresh')})
$requestMethod = $socialType.GetMethod('Request', $flags)
$clubMethod = $socialType.GetMethod('Club', $flags)
function Assert-OrderSync([string]$Revision,[int]$Expected,[string]$Action='sync') {
    $revisions.Enqueue($Revision)
    $task = if ($Action -in 'sync','buy_item') {
        $requestMethod.Invoke($social, @($Action, $null))
    } else {
        $clubMethod.Invoke($social, @($Action, $null))
    }
    $reply = $task.GetAwaiter().GetResult()
    if ($Action -eq 'sync') { $socialType.GetMethod('Apply', $flags).Invoke($social, @($reply)) }
    if ($events.Count -ne $Expected) { throw "Unexpected number of inventory requests after $Action ($Revision)" }
}
try {
    Assert-OrderSync 'baseline' 0
    Assert-OrderSync 'baseline' 0
    Assert-OrderSync 'browser' 1
    Assert-OrderSync 'browser' 1
    Assert-OrderSync 'popup' 2 'buy'
    Assert-OrderSync 'popup' 2 'buy'
    Assert-OrderSync 'popup' 2
    Assert-OrderSync 'native' 2 'buy_item'
    Assert-OrderSync 'native' 2
    Assert-OrderSync 'gems' 3 'claim'
    Assert-OrderSync 'draw' 4 'draw'
    Assert-OrderSync 'draw' 4
    $picture = $socialType.GetMethod('AccountPicture',$flags)
    $initial = $picture.Invoke($social,@())
    if ($null -eq $initial -or ($portraits -join ',') -ne 'welcome,21') { throw 'Legacy profile portrait was not loaded.' }
    $person = $socialType.GetField('current',$flags).GetValue($social).me
    $person.avatarId = 25
    $person.avatarCrop = [Collections.Generic.Dictionary[string,int]]::new()
    $person.avatarCrop['zoom'] = 200
    $changed = $picture.Invoke($social,@())
    $null = $picture.Invoke($social,@())
    if ($changed.PixelWidth -ne [Math]::Floor($initial.PixelWidth / 2) -or ($portraits -join ',') -ne 'welcome,21,25') {
        throw 'Changed portrait, crop or thumbnail cache failed.'
    }
} finally {
    $social.Dispose()
    $app.Shutdown()
    $controller = Join-Path $work 'controller'
    $device = [IO.FileInfo]::new($socialType.GetField('path',$flags).GetValue($social))
    if ($device.DirectoryName -ne $controller -or $device.Name -notmatch '^device-[0-9A-F]{64}\.bin$') {
        throw 'Unexpected test identity path.'
    }
    $device.Delete()
    [IO.Directory]::Delete($controller)
    [IO.Directory]::Delete($work)
}
'Launcher purchase notifications and browser receipt synchronization passed.'
