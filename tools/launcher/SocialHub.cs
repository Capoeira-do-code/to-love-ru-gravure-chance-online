using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using Forms = System.Windows.Forms;

// A hub belongs to one HTTPS origin and trust anchor for its entire lifetime.
internal sealed class SocialHub : IDisposable
{
    internal sealed class Person
    {
        public int code { get; set; }
        public int level { get; set; }
        public long playSeconds { get; set; }
        public string photoRevision { get; set; }
        public int avatarId { get; set; }
        public Dictionary<string, int> avatarCrop { get; set; }
        public string leaderIcon { get; set; }
        public string name { get; set; }
        public bool admin { get; set; }
        public bool online { get; set; }
        public int Unread { get; set; }
        public string Preview { get; set; }
        public bool Pinned { get; set; }
        public long Recent { get; set; }
        public string ChatName { get { return (Pinned ? "★  " : "") + name; } }
        public string Snippet { get { return Preview ?? Detail; } }
        public Brush Avatar { get {
            var colors = new[] { Color.FromRgb(116,65,112), Color.FromRgb(51,97,103), Color.FromRgb(83,73,137),
                                 Color.FromRgb(126,68,85), Color.FromRgb(65,84,132) };
            return new SolidColorBrush(colors[(code & int.MaxValue) % colors.Length]);
        } }
        public string Label { get { return name + " · " + code; } }
        public string Initial { get { return string.IsNullOrEmpty(name) ? "?" : System.Globalization.StringInfo.GetNextTextElement(name).ToUpperInvariant(); } }
        public string Detail { get { return (online ? "Online" : "Offline") + "  ·  " + code; } }
        public Visibility Badge { get { return Unread > 0 ? Visibility.Visible : Visibility.Collapsed; } }
        public Brush Presence { get { return online ? Brushes.MediumAquamarine : Brushes.Gray; } }
    }

    private sealed class Message
    {
        public long id { get; set; }
        public int from { get; set; }
        public int to { get; set; }
        public string text { get; set; }
        public long time { get; set; }
    }

    internal sealed class GemPack
    {
        public int gems { get; set; }
        public int cents { get; set; }
    }

    internal class GemBalance
    {
        public GemPack[] gem_packs { get; set; }
        public string pack_currency { get; set; }
        public int balance { get; set; }
        public int remaining { get; set; }
        public bool coins_enabled { get; set; }
        public int limit { get; set; }
        public string period { get; set; }
        public long reset { get; set; }
        public bool enabled { get; set; }
    }

    public async Task<GemBalance> Gems(int quantity, string receipt)
    {
        if (nonce == null || disposed) throw new InvalidOperationException("Connect to your game server first.");
        if (quantity == 0) return await Request("gems");
        return await Request("buy_gems", new Dictionary<string, object> { { "amount", quantity }, { "receipt", receipt } });
    }

    internal sealed class CoinOffer
    {
        public int id { get; set; }
        public string name { get; set; }
        public int count { get; set; }
        public int price { get; set; }
        public int offer { get; set; }
    }

    internal class CoinCatalog : GemBalance
    {
        public CoinOffer[] offers { get; set; }
    }

    public async Task<CoinCatalog> Coins(int offer = 0, int quantity = 0, string receipt = null)
    {
        if (nonce == null || disposed) throw new InvalidOperationException("Connect to your game server first.");
        if (offer == 0) return await Request("coin_shop");
        return await Request("buy_item", new Dictionary<string, object> {
            { "offer", offer }, { "quantity", quantity }, { "receipt", receipt }
        });
    }

    // Only the native session and Share window invoke this. Do not expose it through
    // Club(), whose operation and parameters are supplied by web content.
    internal Task SavePhotoCard(byte[] jpeg)
    {
        return SaveNativeShot(jpeg, null);
    }

    internal async Task SaveNativeShot(byte[] jpeg, string revision)
    {
        if (nonce == null || current == null || disposed)
            throw new InvalidOperationException("Connect to your online game before saving a card.");
        if (revision != null && revision != photoRevision) return;
        var payload = new Dictionary<string, object> {
            { "nonce", nonce }, { "jpeg", Convert.ToBase64String(jpeg) }
        };
        if (revision != null) payload["revision"] = revision;
        await Request("game_photo", payload);
    }

    private sealed class Reply : CoinCatalog
    {
        public string purchaseRevision { get; set; }
        public long photo { get; set; }
        public string error { get; set; }
        public bool unregistered { get; set; }
        public bool invalid_key { get; set; }
        public int count { get; set; }
        public Person me { get; set; }
        public Person[] online { get; set; }
        public Person[] friends { get; set; }
        public Message[] messages { get; set; }
        public PlayerRecord[] accounts { get; set; }
        public int max_experience { get; set; }
    }

    public readonly string Identity;
    private readonly Window owner;
    private readonly string server;
    private readonly string path;
    private readonly byte[] entropy;
    private readonly Func<string, Task<string>> transport;
    private readonly Func<bool> notifications;
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private readonly SemaphoreSlim gate = new SemaphoreSlim(1);
    private readonly Dictionary<int, int> unread = new Dictionary<int, int>();
    private Window dialog;
    private Forms.NotifyIcon icon;
    private System.Drawing.Icon appIcon;
    private readonly string key;
    private string nonce;
    private bool needsRegistration;
    private Reply current;
    private bool disposed, polling, working, selecting;
    private DateTime next;
    private long? last;
    private int? selected, notificationSender;
    private int version;
    private string historyKey;
    private string detail;
    private bool connectionError;
    private DateTime verified;
    public string Account
    {
        get { return !disposed && !connectionError && current != null && DateTime.UtcNow < verified.AddSeconds(15)
            ? current.me.name + (current.me.level > 0 ? "  ·  Lv. " + current.me.level : "") : null; }
    }
    public long OnlinePlaySeconds { get { return current == null ? 0 : current.me.playSeconds; } }
    public bool IsAdmin { get { return Account != null && current.me.admin; } }
    internal bool ConnectionFailed { get { return connectionError; } }
    internal bool NeedsRegistration { get { return needsRegistration; } }
    internal System.Windows.Media.Imaging.BitmapSource Portrait { get; private set; }
    private string portraitKey;
    private DateTime portraitCheck;

    internal System.Windows.Media.Imaging.BitmapSource AccountPicture()
    {
        if (Account != null) RefreshPortrait(current.me);
        return Portrait;
    }

    private async void RefreshPortrait(Person person)
    {
        string id = json.Serialize(new { person.code, person.avatarId, person.avatarCrop, person.leaderIcon });
        bool legacy = string.IsNullOrEmpty(person.leaderIcon) && person.avatarId == 0;
        if (portraitKey == id && DateTime.UtcNow < portraitCheck) return;
        if (portraitKey != id) Portrait = null;
        portraitKey = id;
        portraitCheck = legacy ? DateTime.UtcNow.AddSeconds(45) : DateTime.MaxValue;
        try
        {
            object data;
            // Older servers only include the portrait in Player Club's welcome.
            if (legacy)
            {
                var welcome = await Club("welcome", new { });
                if (portraitKey != id || !welcome.TryGetValue("me", out data) || data == null) return;
                var fallback = json.ConvertToType<Person>(data);
                if (fallback.code != person.code) return;
                person = fallback;
            }
            int character;
            string icon = person.leaderIcon ?? "";
            if (!icon.StartsWith("-1:", StringComparison.Ordinal) || !int.TryParse(icon.Substring(3), out character))
                character = 0;
            var leader = character > 0 ? ItemIcons.Lookup(-1, character) : null;
            if (person.avatarId > 0)
            {
                var photo = await Club("media", new { id = person.avatarId, thumbnail = true });
                if (portraitKey == id && photo.TryGetValue("data", out data))
                    Portrait = ClubPortrait.Decode(data as string, person.avatarCrop);
            }
            else if (leader == null && character > 0)
            {
                var reply = await Club("icons", new { keys = new[] { icon } });
                if (portraitKey == id && reply.TryGetValue("icons", out data) && data is Dictionary<string, object> &&
                    ((Dictionary<string, object>)data).TryGetValue(icon, out data))
                    Portrait = ClubPortrait.Decode(data as string, null);
            }
            else Portrait = leader;
            if (portraitKey == id && Portrait == null) portraitCheck = DateTime.UtcNow.AddSeconds(15);
        }
        catch (Exception error)
        {
            System.Diagnostics.Trace.WriteLine(error);
            if (portraitKey == id) portraitCheck = DateTime.UtcNow.AddSeconds(10);
        }
    }

    public event Action InventoryChanged;
    public event Action PhotoCreated;
    private string photoRevision;
    internal string PendingShot { get { return photoRevision; } }

    private void ObservePhoto(Person me)
    {
        Guid revision;
        if (nonce == null || me == null || string.IsNullOrEmpty(me.photoRevision) || photoRevision == me.photoRevision
            || !Guid.TryParseExact(me.photoRevision, "N", out revision)) return;
        // The server emits this short-lived revision only for a confirmed shot
        // in a live game. It may appear on several successive five-second polls.
        photoRevision = me.photoRevision;
        if (PhotoCreated != null) PhotoCreated();
    }

    private string purchaseRevision;

    // Both paths run inside the request gate. The first sync is a baseline.
    // Later browser orders invalidate it, while the two native shop popups
    // already request their own refresh when a sale completes.
    private void ObservePurchase(string revision, bool fromClub = false)
    {
        if (revision != null && revision == purchaseRevision) return;
        bool changed = revision != null && purchaseRevision != null;
        if (revision != null) purchaseRevision = revision;
        if ((changed || fromClub) && InventoryChanged != null)
            InventoryChanged();
    }

    // A linked desktop can use the player service while the emulator is off.
    // Never pass the launcher key, native binding or account operations to the page.
    internal async Task<Dictionary<string, object>> Club(string op, object parameters)
    {
        if (disposed || current == null) throw new InvalidOperationException("Sign in to the game once to link this launcher.");
        int generation = version;
        var body = json.Serialize(new { action = "club", key = key, op = op, @params = parameters });
        await gate.WaitAsync();
        try
        {
            if (disposed || generation != version) throw new OperationCanceledException();
            var response = await transport(body);
            if (disposed || generation != version) throw new OperationCanceledException();
            var reply = json.Deserialize<Dictionary<string, object>>(response);
            if (reply == null) throw new InvalidDataException("This server needs an update to run Player Club.");
            if (reply.ContainsKey("invalid_key")) ClearAccount();
            else if (!reply.ContainsKey("error") && (op == "buy" || op == "claim" || op == "draw" ||
                op == "marketList" || op == "marketBuy" || op == "marketWithdraw" || op == "tradeAccept" || op == "coinExchange"))
            {
                object revision;
                reply.TryGetValue("purchaseRevision", out revision);
                ObservePurchase(revision as string, fromClub: true);
            }
            return reply;
        }
        finally { gate.Release(); }
    }

    public void OpenManagement()
    {
        if (!IsAdmin) return;
        Open();
        if (IsAdmin) Run(Manage);
    }

    public SocialHub(Window owner, string state, string server, string identity, Func<string, Task<string>> transport, Func<bool> notifications)
    {
        this.owner = owner;
        this.server = server;
        this.transport = transport;
        this.notifications = notifications;
        Identity = identity;
        using (var hash = SHA256.Create()) entropy = hash.ComputeHash(Encoding.UTF8.GetBytes(identity));
        path = Path.Combine(state, "controller", "device-" + BitConverter.ToString(entropy).Replace("-", "") + ".bin");
        try
        {
            if (File.Exists(path) && new FileInfo(path).Length < 8192)
                key = Encoding.ASCII.GetString(ProtectedData.Unprotect(File.ReadAllBytes(path), entropy, DataProtectionScope.CurrentUser));
        }
        catch (CryptographicException) { }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        if (key == null || !System.Text.RegularExpressions.Regex.IsMatch(key, "^[0-9a-f]{32}$"))
        {
            key = RandomHex();
            File.WriteAllBytes(path, ProtectedData.Protect(Encoding.ASCII.GetBytes(key), entropy, DataProtectionScope.CurrentUser));
        }
        Summary("Connecting…", server, false);
    }

    private static string Hex(byte[] value)
    {
        return BitConverter.ToString(value).Replace("-", "").ToLowerInvariant();
    }

    private static string RandomHex()
    {
        var bytes = new byte[16];
        using (var random = RandomNumberGenerator.Create()) random.GetBytes(bytes);
        return Hex(bytes);
    }

    public string BeginLaunch()
    {
        version++;
        nonce = RandomHex();
        needsRegistration = false;
        ClearAccount();
        Status(null);
        next = DateTime.MinValue;
        using (var hash = SHA256.Create())
            return Hex(hash.ComputeHash(Encoding.ASCII.GetBytes(key + ":" + nonce)));
    }

    public void EndLaunch()
    {
        if (nonce == null) return;
        version++;
        nonce = null;
        next = DateTime.MinValue;
    }

    public void Tick()
    {
        if (!disposed && dialog != null && !IsAdmin) Button("Edit").Visibility = Visibility.Collapsed;
        if (!disposed && !polling && !working && DateTime.UtcNow >= next) Poll();
    }

    private async void Poll()
    {
        polling = true;
        var generation = version;
        try
        {
            var reply = await Request("sync");
            if (generation != version || disposed) return;
            if (connectionError) { Status(null); connectionError = false; }
            Apply(reply);
            ObservePhoto(reply.me);
        }
        catch (Exception error)
        {
            if (generation == version && !disposed)
            {
                connectionError = true;
                Render();
                Summary("Server unavailable", server, false);
                Status(error.Message);
            }
        }
        finally
        {
            next = DateTime.UtcNow.AddSeconds(nonce != null && current == null ? 2 : 5);
            polling = false;
        }
    }

    private async Task<Reply> Request(string action, Dictionary<string, object> edit = null)
    {
        var generation = version;
        var request = edit ?? new Dictionary<string, object>();
        request["action"] = action;
        request["key"] = key;
        bool coins = action == "coin_shop" || action == "buy_item";
        if ((action == "sync" || action == "gems" || action == "buy_gems" || coins) && nonce != null) request["nonce"] = nonce;
        await gate.WaitAsync();
        try
        {
            if (disposed || generation != version) throw new OperationCanceledException();
            var response = await transport(json.Serialize(request));
            if (disposed || generation != version) throw new OperationCanceledException();
            var result = json.Deserialize<Reply>(response);
            if (result == null) throw new InvalidDataException("Invalid server response.");
            if (result.invalid_key) ClearAccount();
            if (action == "sync" && result.unregistered) return result;
            if (!string.IsNullOrEmpty(result.error)) throw new InvalidOperationException(result.error);
            if (coins)
            {
                if (result.offers == null || result.offers.Length > 140 || result.balance < 0 ||
                    result.balance > 999999999 || result.offers.Select(i => i == null ? 0 : i.id).Distinct().Count() != result.offers.Length ||
                    result.offers.Any(i => i == null || i.id <= 5 || i.offer <= 0 || i.price <= 0 || i.price > 999999 ||
                    i.count < 0 || i.count > 999999999 || string.IsNullOrWhiteSpace(i.name) || i.name.Length > 160))
                    throw new InvalidDataException("This server did not return a valid Coin Shop catalog.");
            }
            else if (action == "gems" || action == "buy_gems")
            {
                if (result.gem_packs != null && (result.gem_packs.Length > 12 ||
                    !new[] { "EUR", "USD", "GBP", "CAD", "AUD", "MXN", "BRL", "CHF" }.Contains(result.pack_currency) ||
                    result.gem_packs.Any(p => p == null || p.gems < 1 || p.gems > 999999 || p.cents < 1 || p.cents > 9999999)))
                    throw new InvalidDataException("This server did not return valid gem packs.");
                if (result.period != "day" && result.period != "week" && result.period != "month" ||
                    result.balance < 0 || result.remaining < 0 || result.remaining > result.limit || result.reset <= 0)
                    throw new InvalidDataException("This server did not return a valid gem allowance.");
            }
            else if (action == "game_photo")
            {
                if (result.photo <= 0) throw new InvalidDataException("The game did not confirm the photo.");
            }
            else if (action == "users" || action == "save")
            {
                if (result.accounts == null) throw new InvalidDataException("Invalid account list.");
            }
            else if (action != "presence" && (result.me == null || result.friends == null ||
                result.online == null || result.messages == null))
                throw new InvalidDataException("The server returned an incomplete friends list.");
            if (action == "sync") ObservePurchase(result.purchaseRevision);
            else if (action == "buy_item" || action == "buy_gems")
                purchaseRevision = result.purchaseRevision;
            return result;
        }
        finally { gate.Release(); }
    }

    private void Summary(string title, string description, bool connected)
    {
        ((TextBlock)owner.FindName("SocialTitle")).Text = title;
        ((TextBlock)owner.FindName("SocialDetail")).Text = description;
        ((TextBlock)owner.FindName("SocialDetail")).ToolTip = description;
        ((System.Windows.Shapes.Ellipse)owner.FindName("PresenceDot")).Fill = DesktopTheme.Brush(connected ? "UiOk" : "UiMuted");
        int n = unread.Values.Sum();
        ((TextBlock)owner.FindName("SocialLabel")).Text = n > 0 ? "Messages (" + n + ")" : "Friends and messages";
    }

    private void Apply(Reply reply)
    {
        if (reply.me == null)
        {
            needsRegistration = true;
            ClearAccount();
            Summary(OnlineSummary(reply.count), "Select Play online to sign in or create a profile.", true);
            return;
        }
        needsRegistration = false;
        if (current != null && current.me.code != reply.me.code) ClearAccount();
        bool fresh = current == null;
        current = reply;
        if (fresh) LoadPins();
        if (pins.RemoveWhere(id => !reply.friends.Any(p => p.code == id)) > 0) SavePins();
        foreach (var id in drafts.Keys.Where(id => !reply.friends.Any(p => p.code == id)).ToArray()) drafts.Remove(id);
        verified = DateTime.UtcNow;
        foreach (var id in unread.Keys.Where(id => !reply.friends.Any(p => p.code == id)).ToArray()) unread.Remove(id);
        foreach (var message in reply.messages)
        {
            if (last.HasValue && message.id > last.Value && message.to == reply.me.code &&
                !(ReadingChat() && selected == message.from))
            {
                var sender = reply.friends.FirstOrDefault(p => p.code == message.from);
                if (sender != null)
                {
                    int count;
                    unread.TryGetValue(message.from, out count);
                    unread[message.from] = count + 1;
                    if (notifications()) Notify(sender);
                }
            }
        }
        last = Math.Max(last ?? 0, reply.messages.Length > 0 ? reply.messages.Max(m => m.id) : 0);
        Render();
    }

    private void Notify(Person sender)
    {
        try
        {
            if (icon == null)
            {
                appIcon = System.Drawing.Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
                icon = new Forms.NotifyIcon { Text = "To Love Ru", Icon = appIcon, Visible = true };
                icon.BalloonTipClicked += delegate { owner.Dispatcher.BeginInvoke(new Action(OpenMessages)); };
                icon.DoubleClick += delegate { owner.Dispatcher.BeginInvoke(new Action(OpenMessages)); };
            }
            notificationSender = sender.code;
            icon.ShowBalloonTip(5000, "To Love Ru", sender.name + " sent you a private message.", Forms.ToolTipIcon.Info);
        }
        catch (System.ComponentModel.Win32Exception) { }
        catch (ArgumentException) { }
    }

    private T Find<T>(string name) where T : class { return (T)dialog.FindName(name); }
    private Button Button(string name) { return Find<Button>(name); }
    private void Status(string text)
    {
        detail = text;
        if (dialog != null) Find<TextBlock>("Status").Text = text ?? "";
    }

    private readonly Dictionary<int, string> drafts = new Dictionary<int, string>();
    private readonly HashSet<int> pins = new HashSet<int>();

    private string PinPath()
    {
        return Path.ChangeExtension(path, current.me.code.ToString(System.Globalization.CultureInfo.InvariantCulture) + ".pinned");
    }

    private void LoadPins()
    {
        try
        {
            var file = new FileInfo(PinPath());
            if (!file.Exists || file.Length > 8192) return;
            foreach (var entry in File.ReadAllLines(file.FullName))
            {
                int id;
                if (int.TryParse(entry, out id)) pins.Add(id);
            }
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private void SavePins()
    {
        try
        {
            File.WriteAllLines(PinPath(), pins.Select(id => id.ToString(System.Globalization.CultureInfo.InvariantCulture)));
        }
        catch (IOException) { Status("Could not save your pinned chats on this PC."); }
        catch (UnauthorizedAccessException) { Status("Could not save your pinned chats on this PC."); }
    }

    private void ContactPage(bool online)
    {
        foreach (var group in new[] { "Friends", "Online" })
        {
            bool active = online == (group == "Online");
            Find<Grid>(group + "Panel").Visibility = active ? Visibility.Visible : Visibility.Collapsed;
            Button(group + "Button").Background = active ? DesktopTheme.Brush("UiTint") : Brushes.Transparent;
            Button(group + "Button").BorderBrush = active ? DesktopTheme.Brush("UiAccent") : Brushes.Transparent;
        }
    }

    private void Copy(string value, string what)
    {
        try { Clipboard.SetText(value); Status(what + " copied."); }
        catch (System.Runtime.InteropServices.ExternalException) { Status("Clipboard busy. Try again."); }
    }

    private ContextMenu Menu()
    {
        return new ContextMenu { Style = (Style)dialog.FindResource("ChatMenu") };
    }

    private void Option(ContextMenu menu, string title, string glyph, Action action, bool warning = false)
    {
        int? account = current == null ? (int?)null : current.me.code;
        var item = new MenuItem { Header = title, Tag = glyph, Style = (Style)dialog.FindResource("Choice") };
        if (warning) item.SetResourceReference(MenuItem.ForegroundProperty, "UiDanger");
        item.Click += delegate { if (!working && !disposed && current != null && current.me.code == account) action(); };
        menu.Items.Add(item);
    }

    private void ShowPerson(FrameworkElement anchor, Person person, bool pointer)
    {
        if (current == null || person == null || working) return;
        var menu = Menu();
        bool friend = current.friends.Any(f => f.code == person.code);
        if (friend)
        {
            Option(menu, "Message", "\uE8BD", delegate {
                Select(person.code);
                ContactPage(false);
                Find<TextBox>("Filter").Clear();
                Render();
                Find<TextBox>("Message").Focus();
            });
            Option(menu, pins.Contains(person.code) ? "Unpin chat" : "Pin chat", "\uE718", delegate {
                if (!current.friends.Any(p => p.code == person.code)) return;
                if (!pins.Add(person.code)) pins.Remove(person.code);
                SavePins();
                Render();
            });
        }
        Option(menu, "Copy friend code", "\uE8C8", () => Copy(person.code.ToString(), "Friend code"));
        Option(menu, "Copy name", "\uE77B", () => Copy(person.name, "Name"));
        if (friend) Option(menu, "Remove friend", "\uE74D", () => Run(() => Remove(person.code)), true);
        menu.PlacementTarget = anchor;
        menu.Placement = pointer ? System.Windows.Controls.Primitives.PlacementMode.MousePoint
            : System.Windows.Controls.Primitives.PlacementMode.Bottom;
        menu.IsOpen = true;
    }

    private void SetupContacts(string name)
    {
        var list = Find<ListBox>(name);
        list.PreviewMouseRightButtonUp += (sender, e) => {
            var row = ItemsControl.ContainerFromElement(list, e.OriginalSource as DependencyObject) as ListBoxItem;
            if (row == null) return;
            e.Handled = true;
            ShowPerson(row, row.DataContext as Person, true);
        };
        list.PreviewKeyDown += (sender, e) => {
            if (e.Key != Key.Apps && !(e.Key == Key.F10 && Keyboard.Modifiers == ModifierKeys.Shift)) return;
            if (list.SelectedItem == null) return;
            var row = list.ItemContainerGenerator.ContainerFromItem(list.SelectedItem) as ListBoxItem;
            if (row != null) { e.Handled = true; ShowPerson(row, row.DataContext as Person, false); }
        };
    }

    private void Quote(Message message)
    {
        int peer = message.from == current.me.code ? message.to : message.from;
        if (selected != peer) return;
        var field = Find<TextBox>("Message");
        string text = message.text.Replace('\n',' ').Replace('\r',' ').Trim();
        if (text.Length > 90) text = text.Substring(0, char.IsHighSurrogate(text[89]) ? 89 : 90) + "…";
        string answer = "“" + text + "”" + Environment.NewLine + field.Text;
        if (answer.Length > field.MaxLength) { Status("Shorten the message before adding a quote."); return; }
        field.Text = answer;
        field.CaretIndex = answer.Length;
        field.Focus();
    }

    private Border MessageBubble(Message message, DateTime at, bool outgoing)
    {
        var body = new StackPanel();
        var text = message.text;
        var lineEnd = text.IndexOf('\n');
        if (lineEnd > 2 && lineEnd < text.Length - 1 && text[0] == '“' && text.Substring(0, lineEnd).TrimEnd('\r').EndsWith("”", StringComparison.Ordinal))
        {
            var quote = new TextBlock {
                Text = text.Substring(0, lineEnd).TrimEnd('\r'), FontSize = 13, TextWrapping = TextWrapping.Wrap,
                Foreground = DesktopTheme.Brush("UiSecondary")
            };
            body.Children.Add(new Border {
                BorderThickness = new Thickness(3,0,0,0), BorderBrush = DesktopTheme.Brush("UiAccent"),
                Background = DesktopTheme.Brush("UiField"), Child = quote,
                Padding = new Thickness(10,6,9,6), Margin = new Thickness(0,0,0,7)
            });
            text = text.Substring(lineEnd + 1);
        }
        var content = new DockPanel();
        var time = new TextBlock { Text = at.ToString("t"), FontSize = 11, Margin = new Thickness(14,3,0,0),
            VerticalAlignment = VerticalAlignment.Bottom, Foreground = DesktopTheme.Brush("UiMuted") };
        DockPanel.SetDock(time, Dock.Right);
        content.Children.Add(time);
        content.Children.Add(new TextBlock { Text = text, Foreground = DesktopTheme.Brush("UiText"), TextWrapping = TextWrapping.Wrap, LineHeight = 21 });
        body.Children.Add(content);
        var bubble = new Border {
            Child = body, Margin = outgoing ? new Thickness(58,5,0,5) : new Thickness(0,5,58,5),
            Padding = new Thickness(14,11,12,11), CornerRadius = outgoing ? new CornerRadius(14,14,3,14) : new CornerRadius(14,14,14,3),
            HorizontalAlignment = outgoing ? HorizontalAlignment.Right : HorizontalAlignment.Left,
            Background = DesktopTheme.Brush(outgoing ? "UiTint" : "UiSoft"),
            ToolTip = at.ToString("f")
        };
        bubble.ContextMenu = Menu();
        Option(bubble.ContextMenu, "Quote reply", "\uE97A", () => Quote(message));
        Option(bubble.ContextMenu, "Copy message", "\uE8C8", () => Copy(message.text, "Message"));
        Option(bubble.ContextMenu, "Copy with date", "\uE787", () => Copy(at.ToString("g") + "   " + message.text, "Message"));
        return bubble;
    }

    public void Open(int? friend = null)
    {
        if (disposed) return;
        if (dialog == null)
        {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("SocialWindow.xaml"))
                dialog = (Window)XamlReader.Load(stream);
            dialog.Owner = owner;
            Display.Fit(dialog);
            SetupContacts("Friends");
            SetupContacts("Online");
            Button("FriendsButton").Click += delegate { ContactPage(false); };
            Button("OnlineButton").Click += delegate { ContactPage(true); };
            dialog.Icon = owner.Icon;
            dialog.Closing += (sender, args) =>
            {
                if (disposed) return;
                args.Cancel = true;
                dialog.Hide();
            };
            dialog.Activated += delegate { MarkRead(); };
            dialog.StateChanged += delegate { MarkRead(); };
            Button("RefreshAccount").Click += delegate { next = DateTime.MinValue; Tick(); };
            Button("CopyCode").Click += delegate
            {
                if (current == null) return;
                try { Clipboard.SetText(current.me.code.ToString()); Status("Friend code copied."); }
                catch (System.Runtime.InteropServices.ExternalException) { Status("Clipboard busy. Try again."); }
            };
            Find<TextBox>("Filter").TextChanged += delegate { Render(); };
            Button("Remove").Click += delegate {
                if (current != null) ShowPerson(Button("Remove"), current.friends.FirstOrDefault(p => p.code == selected), false);
            };
            Button("Send").Click += delegate { Run(Send); };
            Button("Edit").Click += delegate { Run(Manage); };
            Find<TextBox>("Message").TextChanged += delegate { Buttons(); };
            Find<TextBox>("Message").PreviewKeyDown += (sender, args) =>
            {
                if (args.Key == Key.Enter && Keyboard.Modifiers != ModifierKeys.Shift)
                {
                    args.Handled = true;
                    if (!args.IsRepeat && Button("Send").IsEnabled) Run(Send);
                }
            };
            Find<ListBox>("Friends").SelectionChanged += delegate
            {
                var person = Find<ListBox>("Friends").SelectedItem as Person;
                if (selecting || person == null || current == null) return;
                Select(person.code);
                Render();
            };
            Find<ListBox>("Online").SelectionChanged += delegate
            {
                var person = Find<ListBox>("Online").SelectedItem as Person;
                if (selecting || person == null || current == null) return;
                if (current.friends.Any(f => f.code == person.code))
                {
                    Select(person.code);
                    Render();
                }
                else Status(person.Label + " · Add friends in the game with their friend code.");
            };
        }
        if (friend.HasValue && current != null) { Select(friend); ContactPage(false); }
        Render();
        dialog.Show();
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
        MarkRead();
        next = DateTime.MinValue;
        Tick();
    }

    private void Select(int? code)
    {
        if (selected == code)
        {
            if (code.HasValue) unread.Remove(code.Value);
            return;
        }
        if (selected.HasValue && dialog != null && current != null && current.friends.Any(p => p.code == selected))
        {
            var text = Find<TextBox>("Message").Text;
            if (text.Length == 0) drafts.Remove(selected.Value);
            else drafts[selected.Value] = text;
        }
        selected = code;
        historyKey = null;
        if (dialog != null)
        {
            string draft;
            Find<TextBox>("Message").Text = code.HasValue && drafts.TryGetValue(code.Value, out draft) ? draft : "";
        }
        if (code.HasValue) unread.Remove(code.Value);
    }

    private bool ReadingChat()
    {
        // WPF can leave IsActive set on a hidden owned window.
        return dialog != null && dialog.IsVisible && dialog.IsActive && dialog.WindowState != WindowState.Minimized;
    }

    public event Action<int> MessageRequested;

    private void OpenMessages()
    {
        if (!disposed && MessageRequested != null) MessageRequested(notificationSender ?? UnreadClubPeer);
    }

    internal int[] ClubPins { get { return pins.ToArray(); } }

    internal void SetClubPin(int code, bool pinned)
    {
        if (disposed || current == null || !current.friends.Any(p => p.code == code))
            throw new InvalidOperationException("Refresh your friends before pinning this chat.");
        if (pinned ? pins.Add(code) : pins.Remove(code)) SavePins();
    }

    internal int UnreadClubPeer
    {
        get { return unread.Keys.FirstOrDefault(); }
    }

    internal void MarkClubRead(int code)
    {
        if (!disposed && current != null && unread.Remove(code)) Render();
    }

    private void MarkRead()
    {
        if (ReadingChat() && selected.HasValue && unread.Remove(selected.Value)) Render();
    }

    private void Buttons()
    {
        if (dialog == null) return;
        Button("Edit").IsEnabled = IsAdmin && !working;
        Find<TextBlock>("MessageHint").Visibility = Find<TextBox>("Message").Text.Length == 0 ? Visibility.Visible : Visibility.Collapsed;
        int length = Find<TextBox>("Message").Text.Length;
        Find<TextBlock>("Characters").Text = length >= 400 ? (500 - length).ToString() : "";
        Button("Remove").IsEnabled = selected.HasValue && !working;
        Find<TextBox>("Message").IsReadOnly = working;
        Button("Send").IsEnabled = selected.HasValue && !working && !string.IsNullOrWhiteSpace(Find<TextBox>("Message").Text);
        Find<ListBox>("Friends").IsEnabled = Find<ListBox>("Online").IsEnabled = !working;
    }

    private static void RefreshList(ListBox list, Person[] rows)
    {
        // Keep keyboard focus, scroll position and selection on regular heartbeats.
        var old = list.ItemsSource as Person[];
        if (old == null || old.Length != rows.Length || old.Where((p, index) =>
            p.code != rows[index].code || p.name != rows[index].name ||
            p.online != rows[index].online || p.Unread != rows[index].Unread || p.Pinned != rows[index].Pinned || p.Preview != rows[index].Preview).Any())
            list.ItemsSource = rows;
    }

    private static string OnlineSummary(int count)
    {
        return count == 1 ? "1 player online" : count + " players online";
    }

    private void Render()
    {
        if (current != null && !connectionError)
        {
            var names = string.Join(", ", current.online.Select(person => person.name));
            Summary(current.me.name, OnlineSummary(current.count) + "   ·   " +
                DesktopTheme.PlayTime(OnlinePlaySeconds), true);
            ((TextBlock)owner.FindName("SocialDetail")).ToolTip = names.Length == 0 ? server : names;
        }
        if (dialog == null) return;
        bool linked = current != null;
        Find<Border>("LinkPanel").Visibility = linked ? Visibility.Collapsed : Visibility.Visible;
        Find<Grid>("Connected").Visibility = linked ? Visibility.Visible : Visibility.Collapsed;
        Find<TextBlock>("RegistrationTitle").Text = needsRegistration ? "Register in the game first" : "Checking your game account…";
        Find<TextBlock>("RegistrationHint").Text = needsRegistration
            ? "Select Play online. Once you sign in or create a profile, your friends will appear here."
            : "Your friends will appear here when you sign in.";
        Button("Edit").Visibility = IsAdmin ? Visibility.Visible : Visibility.Collapsed;
        Button("CopyCode").Visibility = linked ? Visibility.Visible : Visibility.Collapsed;
        Find<TextBlock>("Code").Text = linked ? current.me.code.ToString() : "";
        Find<TextBlock>("Identity").Text = (linked ? current.me.name + "  ·  " : "") + server;
        Find<TextBlock>("Status").Text = detail ?? (linked ? "Right-click a player or message for options.   ·   Shift + Enter for a new line." : "");
        Buttons();
        if (!linked) return;

        var peer = current.friends.FirstOrDefault(p => p.code == selected);
        if (peer == null) Select(null);
        var recent = current.messages.GroupBy(m => m.from == current.me.code ? m.to : m.from)
            .ToDictionary(g => g.Key, g => g.Last());
        var people = current.friends.Select(f => {
            Message m;
            recent.TryGetValue(f.code, out m);
            return new Person {
                code = f.code, name = f.name, online = f.online, Unread = unread.ContainsKey(f.code) ? unread[f.code] : 0,
                Pinned = pins.Contains(f.code), Recent = m == null ? 0 : m.id,
                Preview = m == null ? null : (m.from == current.me.code ? "You · " : "") + m.text.Replace('\r', ' ').Replace('\n', ' ')
            };
        });
        string filter = Find<TextBox>("Filter").Text.Trim();
        Func<Person, bool> matches = p => p.Label.IndexOf(filter, StringComparison.OrdinalIgnoreCase) >= 0;
        var friends = people.Where(matches).OrderByDescending(f => f.Pinned).ThenByDescending(f => f.Unread > 0).ThenByDescending(f => f.Recent).ThenByDescending(f => f.online).ThenBy(f => f.name).ToArray();
        var online = current.online.Where(matches).Select(p => new Person { code = p.code, name = p.name, online = true }).ToArray();
        Find<TextBlock>("SearchHint").Visibility = filter.Length == 0 ? Visibility.Visible : Visibility.Collapsed;
        Find<TextBlock>("FriendsEmpty").Text = friends.Length > 0 ? "" : filter.Length > 0 ? "No matching friends." : "No friends yet.";
        Find<TextBlock>("OnlineEmpty").Text = online.Length > 0 ? "" : filter.Length > 0 ? "No matching players." : "No other players online.";
        var list = Find<ListBox>("Friends");
        Find<TextBlock>("FriendsTitle").Text = "Friends · " + current.friends.Length;
        Find<TextBlock>("OnlineTitle").Text = "Online · " + current.count;
        selecting = true;
        try
        {
            RefreshList(list, friends);
            list.SelectedItem = list.Items.Cast<Person>().FirstOrDefault(p => p.code == selected);
            RefreshList(Find<ListBox>("Online"), online);
        }
        finally { selecting = false; }
        Find<DockPanel>("Chat").Visibility = peer != null ? Visibility.Visible : Visibility.Collapsed;
        var empty = Find<TextBlock>("Empty");
        Find<StackPanel>("ChatHint").Visibility = peer == null ? Visibility.Visible : Visibility.Collapsed;
        empty.Text = current.friends.Length > 0 ? "Choose a friend to see your messages."
            : "Add a friend in the game to start a conversation. Your friend code is " + current.me.code + ".";
        var messages = Find<StackPanel>("Messages");
        if (peer == null) { messages.Children.Clear(); return; }
        Find<TextBlock>("PeerLetter").Text = peer.Initial;
        Find<System.Windows.Shapes.Ellipse>("PeerAvatar").Fill = peer.Avatar;
        Find<TextBlock>("Recipient").Text = peer.name;
        Find<TextBlock>("PeerStatus").Text = peer.Detail;
        Find<TextBlock>("PeerStatus").Foreground = DesktopTheme.Brush(peer.online ? "UiOk" : "UiMuted");
        var chat = current.messages.Where(m => (m.from == peer.code && m.to == current.me.code)
            || (m.to == peer.code && m.from == current.me.code)).ToArray();
        string signature = peer.code + ":" + string.Join(",", chat.Select(m => m.id));
        if (signature == historyKey) return;
        var scroll = Find<ScrollViewer>("History");
        bool atBottom = historyKey == null || scroll.ScrollableHeight - scroll.VerticalOffset < 24;
        historyKey = signature;
        messages.Children.Clear();
        if (chat.Length == 0)
            messages.Children.Add(new TextBlock { Text = "Start a private conversation with " + peer.name + ".",
                TextWrapping = TextWrapping.Wrap, HorizontalAlignment = HorizontalAlignment.Center,
                Foreground = DesktopTheme.Brush("UiMuted"), FontSize = 14, Margin = new Thickness(12, 42, 12, 0) });
        DateTime day = DateTime.MinValue;
        foreach (var message in chat)
        {
            var at = DateTimeOffset.FromUnixTimeSeconds(message.time).LocalDateTime;
            if (at.Date != day)
            {
                day = at.Date;
                messages.Children.Add(new TextBlock { Text = day == DateTime.Today ? "Today" : day.ToString("D"),
                    HorizontalAlignment = HorizontalAlignment.Center, Foreground = DesktopTheme.Brush("UiMuted"), FontSize = 12,
                    Margin = new Thickness(0, 15, 0, 13) });
            }
            bool outgoing = message.from == current.me.code;
            messages.Children.Add(MessageBubble(message, at, outgoing));
        }
        if (atBottom) scroll.ScrollToEnd();
    }

    private async void Run(Func<Task> action)
    {
        if (working || disposed) return;
        working = true;
        Buttons();
        Status("");
        try { await action(); }
        catch (Exception error) { if (!disposed) Status(error.Message); }
        finally
        {
            working = false;
            if (!disposed) Buttons();
        }
    }

    private void ClearAccount()
    {
        portraitKey = null;
        Portrait = null;
        current = null;
        purchaseRevision = null;
        photoRevision = null;
        last = null;
        unread.Clear();
        drafts.Clear(); pins.Clear();
        Select(null);
        notificationSender = null;
        if (dialog != null)
        {
            Find<ListBox>("Friends").ItemsSource = Find<ListBox>("Online").ItemsSource = null;
            Find<StackPanel>("Messages").Children.Clear();
        }
        Summary("Server", server, false);
        Render();
    }

    private async Task Send()
    {
        var field = Find<TextBox>("Message");
        if (!selected.HasValue || string.IsNullOrWhiteSpace(field.Text)) return;
        var result = await Request("send", new Dictionary<string, object> { { "code", selected.Value }, { "text", field.Text.Trim() } });
        if (selected.HasValue) drafts.Remove(selected.Value);
        field.Clear();
        Apply(result);
        field.Focus();
        Find<ScrollViewer>("History").ScrollToEnd();
    }

    private async Task Remove(int code)
    {
        var peer = current.friends.FirstOrDefault(f => f.code == code);
        if (peer == null || MessageBox.Show(dialog,
            "Remove " + peer.Label + " from your friends in the game? You will no longer be able to exchange messages.",
            "Remove friend", MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) != MessageBoxResult.Yes) return;
        Apply(await Request("remove", new Dictionary<string, object> { { "code", peer.code } }));
        Status("Friend removed. Reopen the friends list in the game to refresh it.");
    }

    private async Task Manage()
    {
        if (!IsAdmin) return;
        var result = await Request("users");
        var changes = PlayerEditor.Edit(dialog, result.accounts, result.max_experience, false);
        if (changes == null || disposed) return;
        await Request("save", changes);
        Status("Changes saved on the server.");
        next = DateTime.MinValue;
    }

    public void Dispose()
    {
        disposed = true;
        version++;
        if (dialog != null) dialog.Close();
        if (icon != null) icon.Dispose();
        if (appIcon != null) appIcon.Dispose();
    }
}
