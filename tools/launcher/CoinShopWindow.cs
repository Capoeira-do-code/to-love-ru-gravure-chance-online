using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

// The page only receives catalog data. Authentication, order receipts and
// communication with the running client stay in the launcher.
internal sealed class CoinShopWindow
{
    private sealed class OfflineCatalog
    {
        public OfflineProfile.Item[] items { get; set; }
        public int[] storeStock { get; set; }
    }
    private sealed class Command
    {
        public string action { get; set; }
        public int id { get; set; }
        public int quantity { get; set; }
    }

    private readonly Window dialog;
    private readonly GameWindow owner;
    private readonly WebView2 web;
    private readonly ShopWindow.Event entry;
    private readonly SocialHub social;
    private readonly Func<string, string, Task<string>> read;
    private readonly bool offline;
    private readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 16 * 1024 * 1024 };
    private SocialHub.CoinCatalog catalog;
    private TaskCompletionSource<ShopWindow.Event> waiting;
    private bool closed, busy, ordering;
    public bool OpenGems { get; private set; }
    private string receipt;
    private int lastOffer, lastQuantity;
    private readonly HashSet<int> sentIcons = new HashSet<int>();

    internal CoinShopWindow(GameWindow owner, ShopWindow.Event entry,
        Func<string, string, Task<string>> read, SocialHub social)
    {
        this.owner = owner;
        this.read = read;
        this.entry = entry;
        this.social = social;
        offline = entry.action == "offline-items";
        var background = DesktopTheme.Brush("UiBackground");
        web = new WebView2 { DefaultBackgroundColor = System.Drawing.Color.FromArgb(
            background.Color.R, background.Color.G, background.Color.B) };
        dialog = new Window {
            Owner = owner, Icon = owner.Icon, Title = "Coin Shop", Width = 1100, Height = 728,
            MinWidth = 540, MinHeight = 440, WindowStartupLocation = WindowStartupLocation.CenterOwner,
            Background = background, ShowInTaskbar = false
        };
        Display.Fit(dialog);
        dialog.Content = web;
        dialog.Loaded += async delegate
        {
            try
            {
                var env = await ShopRuntime.EnvironmentAsync();
                if (closed) return;
                await web.EnsureCoreWebView2Async(env);
                if (closed) return;
                var browser = web.CoreWebView2;
                browser.Settings.AreDevToolsEnabled = false;
                browser.Settings.AreDefaultContextMenusEnabled = false;
                browser.Settings.AreBrowserAcceleratorKeysEnabled = false;
                browser.Settings.IsStatusBarEnabled = false;
                browser.Settings.AreHostObjectsAllowed = false;
                // NavigateToString starts a data: navigation, then exposes
                // about:blank as its document URL. Never follow a second one.
                bool initialPage = true;
                browser.NavigationStarting += (s, e) =>
                {
                    if (!initialPage || e.IsUserInitiated || (e.Uri != "about:blank" &&
                        !e.Uri.StartsWith("data:text/html", StringComparison.OrdinalIgnoreCase))) e.Cancel = true;
                    initialPage = false;
                };
                browser.NewWindowRequested += (s, e) => e.Handled = true;
                browser.WebMessageReceived += Message;
                using (var stream = typeof(CoinShopWindow).Assembly.GetManifestResourceStream("CoinShop.html"))
                using (var reader = new StreamReader(stream)) browser.NavigateToString(reader.ReadToEnd()
                    .Replace("data-theme=\"sakura\"", DesktopTheme.IsStudio ? "data-theme=\"studio\"" : "data-theme=\"sakura\""));
                DesktopTheme.Changed += ChangeTheme;
            }
            catch (Exception ex)
            {
                if (closed) return;
                System.Diagnostics.Trace.WriteLine(ex);
                MessageBox.Show(dialog, "Coin Shop needs the Microsoft Edge WebView2 Runtime. Install or repair it and reopen the shop.",
                    "Coin Shop", MessageBoxButton.OK, MessageBoxImage.Warning);
                dialog.Close();
            }
        };
        dialog.Closing += (s, e) => { if (ordering && owner.IsVisible) e.Cancel = true; };
        dialog.Closed += delegate
        {
            closed = true;
            if (waiting != null) waiting.TrySetCanceled();
            DesktopTheme.Changed -= ChangeTheme;
            web.Dispose();
            if (!OpenGems) owner.ShopCommand(entry.token, "close");
        };
    }

    private void ChangeTheme()
    {
        if (!closed && web.CoreWebView2 != null) Post(new { theme = DesktopTheme.IsStudio ? "studio" : "sakura" });
    }

    internal void Show() { dialog.ShowDialog(); }

    internal void Receive(ShopWindow.Event reply)
    {
        if (closed || reply.token != entry.token) return;
        if (waiting != null) waiting.TrySetResult(reply);
        else if (reply.action == "error") Post(new { warning = "Open your inventory to check the latest balance." });
    }

    private void Post(object message)
    {
        if (!closed) web.CoreWebView2.PostWebMessageAsJson(json.Serialize(message));
    }

    private static string Icon(int id)
    {
        var bitmap = ItemIcons.Lookup(0, id);
        if (bitmap == null) return null;
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        using (var output = new MemoryStream())
        {
            encoder.Save(output);
            return "data:image/png;base64," + Convert.ToBase64String(output.ToArray());
        }
    }

    private async Task Load()
    {
        if (!offline)
        {
            if (social == null) throw new InvalidOperationException("Connect to your game server first.");
            catalog = await social.Coins();
            return;
        }
        var result = json.Deserialize<OfflineCatalog>(await read("list", null));
        if (entry.counts == null || result == null || result.items == null)
            throw new InvalidDataException("Reopen the shop once your inventory is ready.");
        catalog = new SocialHub.CoinCatalog {
            enabled = true, balance = entry.counts["1"],
            offers = result.items.Where(i => (result.storeStock == null || result.storeStock.Contains(i.id)) &&
                entry.counts.ContainsKey(i.id.ToString(CultureInfo.InvariantCulture)))
                .Select(i => new SocialHub.CoinOffer { id = i.id, name = i.name,
                    count = entry.counts[i.id.ToString(CultureInfo.InvariantCulture)] }).ToArray()
        };
    }

    private async Task<string> Buy(int id, int quantity)
    {
        var row = catalog == null ? null : catalog.offers.FirstOrDefault(i => i.id == id);
        if (row == null || !catalog.enabled || quantity <= 0 || quantity > 999999999 - row.count ||
            (!offline && (long)row.price * quantity > catalog.balance))
            throw new InvalidOperationException("Check your balance and quantity.");
        if (offline)
        {
            waiting = new TaskCompletionSource<ShopWindow.Event>();
            try
            {
                owner.ShopCommand(entry.token, "buy", id, quantity);
                if (await Task.WhenAny(waiting.Task, Task.Delay(25000)) != waiting.Task)
                    throw new InvalidOperationException("Reopen the shop and check your inventory before trying again.");
                var result = await waiting.Task;
                if (result.action != "purchased" || result.id != id || result.added != quantity)
                    throw new InvalidOperationException(result.error ?? "Could not confirm the item.");
                row.count = result.count;
                entry.counts[id.ToString(CultureInfo.InvariantCulture)] = row.count;
                if (id == 1) catalog.balance = row.count;
            }
            finally { waiting = null; }
        }
        else
        {
            if (receipt == null || lastOffer != row.offer || lastQuantity != quantity)
                receipt = Guid.NewGuid().ToString("N");
            lastOffer = row.offer;
            lastQuantity = quantity;
            catalog = await social.Coins(row.offer, quantity, receipt);
            receipt = null;
            owner.ShopCommand(entry.token, "refresh");
        }
        return string.Format("{0:N0} × {1} added.", quantity, row.name);
    }

    private async void Message(object sender, CoreWebView2WebMessageReceivedEventArgs args)
    {
        if (closed || args.Source != "about:blank" || args.WebMessageAsJson.Length > 256) return;
        try
        {
            var command = json.Deserialize<Command>(args.WebMessageAsJson);
            if (command == null) return;
            if (command.action == "close") { dialog.Close(); return; }
            if (command.action == "gems" && !busy)
            {
                if (offline)
                {
                    busy = true;
                    waiting = new TaskCompletionSource<ShopWindow.Event>();
                    try
                    {
                        owner.ShopCommand(entry.token, "switch");
                        if (await Task.WhenAny(waiting.Task, Task.Delay(25000)) != waiting.Task)
                            throw new InvalidOperationException("Reopen the shop to check your balance.");
                        var reply = await waiting.Task;
                        if (reply.action != "offline-shop")
                            throw new InvalidOperationException(reply.error ?? "Could not open the Gem Shop.");
                        entry.action = reply.action;
                        entry.balance = reply.balance;
                        entry.infinite = reply.infinite;
                    }
                    finally { waiting = null; busy = false; }
                }
                OpenGems = true;
                dialog.Close();
                return;
            }
            if (busy || (command.action != "load" && command.action != "buy")) return;
            busy = true;
            ordering = command.action == "buy";
            try
            {
                string notice = "";
                if (ordering) notice = await Buy(command.id, command.quantity);
                else await Load();
                if (closed) return;
                var images = new Dictionary<int, string>();
                foreach (int id in catalog.offers.Select(i => i.id).Concat(new[] { 1, 5 }))
                    if (sentIcons.Add(id)) images[id] = Icon(id);
                Post(new { offline, catalog.enabled, catalog.balance, catalog.offers, notice,
                    icons = images.ToDictionary(i => i.Key.ToString(CultureInfo.InvariantCulture), i => i.Value) });
            }
            finally { busy = ordering = false; }
        }
        catch (Exception error)
        {
            if (!closed) Post(new { error = error.Message });
        }
    }
}
