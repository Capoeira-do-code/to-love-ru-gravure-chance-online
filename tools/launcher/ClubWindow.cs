using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Media.Imaging;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

// The launcher executes only its embedded club UI. The web page never receives
// the game credential, profile directory or a general-purpose launcher API.
internal sealed class ClubWindow
{
    private sealed class Request
    {
        public int id { get; set; }
        public string op { get; set; }
        public Dictionary<string, object> @params { get; set; }
    }

    private readonly Window dialog;
    private readonly WebView2 web;
    private readonly SocialHub social;
    private readonly Func<string, string, Task<string>> local;
    private readonly Action<bool> setSuit;
    private readonly Action<string> profileLabel;
    private readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 16 * 1024 * 1024 };
    private readonly bool openShop;
    internal bool OpenGallery { get; set; }
    internal void ShowGallery()
    {
        if (closed || social == null) return;
        OpenGallery = true;
        OpenMessages = false;
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
        if (web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { openGallery = true }));
    }

    internal bool OpenMessages { get; set; }
    internal int RequestedPeer { get; set; }

    internal void ShowConversation(int code)
    {
        if (closed || social == null) return;
        RequestedPeer = code;
        OpenGallery = false;
        OpenMessages = true;
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
        if (web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { openChat = code }));
    }
    private void ThemeChanged()
    {
        if (!closed && web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { studio = DesktopTheme.IsStudio }));
    }
    private bool closed, suit;
    private int orders;
    private Task<Dictionary<string, object>> snapshot;
    private static readonly Lazy<string> baseSuitIcon = new Lazy<string>(delegate
    {
        using (var stream = typeof(ClubWindow).Assembly.GetManifestResourceStream("BaseSuit.png"))
        using (var buffer = new MemoryStream())
        {
            stream.CopyTo(buffer);
            return Convert.ToBase64String(buffer.ToArray());
        }
    });

    internal ClubWindow(Window owner, SocialHub social, Func<string, string, Task<string>> local, bool openShop,
        bool suit, Action<bool> setSuit, Action<string> profileLabel)
    {
        this.social = social;
        this.local = local;
        this.openShop = openShop;
        this.suit = suit;
        this.setSuit = setSuit;
        this.profileLabel = profileLabel;
        web = new WebView2 { DefaultBackgroundColor = System.Drawing.Color.FromArgb(15, 18, 24) };
        dialog = new Window {
            Owner = owner, Title = "Player Club · " + (social == null ? "Offline" : "Online"),
            Icon = owner.Icon, Width = 1240, Height = 846, MinWidth = 540, MinHeight = 440,
            WindowStartupLocation = WindowStartupLocation.CenterOwner, Content = web, ShowInTaskbar = false
        };
        Display.Fit(dialog);
        dialog.Loaded += Load;
        dialog.Closing += (s,e) => { if (orders > 0 && owner.IsVisible) e.Cancel = true; };
        DesktopTheme.Changed += ThemeChanged;
        dialog.Closed += delegate { closed = true; DesktopTheme.Changed -= ThemeChanged; web.Dispose(); };
    }

    public void Show() { dialog.ShowDialog(); }

    private static string Asset(string name)
    {
        using (var stream = typeof(ClubWindow).Assembly.GetManifestResourceStream("player_club." + name))
        using (var reader = new StreamReader(stream)) return reader.ReadToEnd();
    }

    private async void Load(object sender, RoutedEventArgs args)
    {
        try
        {
            var environment = await ShopRuntime.EnvironmentAsync();
            if (closed) return;
            await web.EnsureCoreWebView2Async(environment);
            if (closed) return;
            var browser = web.CoreWebView2;
            browser.Settings.AreDevToolsEnabled = false;
            browser.Settings.AreBrowserAcceleratorKeysEnabled = false;
            browser.Settings.AreDefaultContextMenusEnabled = false;
            browser.Settings.AreHostObjectsAllowed = false;
            browser.Settings.IsStatusBarEnabled = false;
            bool initial = true;
            browser.NavigationStarting += (s,e) => {
                if (!initial || e.IsUserInitiated || (e.Uri != "about:blank" &&
                    !e.Uri.StartsWith("data:text/html", StringComparison.OrdinalIgnoreCase))) e.Cancel = true;
                initial = false;
            };
            browser.NewWindowRequested += (s,e) => e.Handled = true;
            browser.WebMessageReceived += Message;
            // Keep the images out of NavigateToString's 2 MiB limit. Only these
            // embedded resources can be requested, even with no network.
            const string artwork = "https://club.tlr.invalid/club/";
            browser.AddWebResourceRequestedFilter(artwork + "*", CoreWebView2WebResourceContext.Image);
            browser.WebResourceRequested += (s, e) => {
                string uri = e.Request.Uri;
                string file = uri == artwork + "meguro.jpg" ? "Meguro.jpg" :
                    uri == artwork + "logo.png" ? "GravureChanceLogo.png" :
                    uri == artwork + "panorama.png" ? "Panorama.png" : null;
                Stream image = file == null ? null : typeof(ClubWindow).Assembly.GetManifestResourceStream(file);
                e.Response = image == null ? environment.CreateWebResourceResponse(null, 404, "Not Found", "") :
                    environment.CreateWebResourceResponse(image, 200, "OK",
                        "Content-Type: " + (file == "Meguro.jpg" ? "image/jpeg" : "image/png"));
            };
            string html = Asset("html")
                .Replace("<body>", DesktopTheme.IsStudio ? "<body class=\"studio\">" : "<body>")
                .Replace("<head>", "<head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: https://club.tlr.invalid; font-src data:; base-uri 'none'; form-action 'none'\">")
                .Replace("<link rel=\"stylesheet\" href=\"/club/style.css\">", "<style>" + Asset("css") + "</style>")
                .Replace("/club/meguro.jpg", artwork + "meguro.jpg")
                .Replace("/club/logo.png", artwork + "logo.png")
                .Replace("/club/panorama.png", artwork + "panorama.png")
                .Replace("<script src=\"/club/app.js\"></script>", "<script>" + Asset("js") + "</script>");
            browser.NavigateToString(html);
        }
        catch (Exception ex)
        {
            if (closed) return;
            System.Diagnostics.Trace.WriteLine(ex);
            MessageBox.Show(dialog, "Could not open Player Club. Check the Microsoft Edge WebView2 Runtime.",
                dialog.Title, MessageBoxButton.OK, MessageBoxImage.Warning);
            dialog.Close();
        }
    }

    private async Task<Dictionary<string, object>> ReadOffline()
    {
        var result = json.Deserialize<Dictionary<string, object>>(await local("collection", null));
        if (result == null || !result.ContainsKey("progress"))
            throw new InvalidDataException("Open your offline game to load this profile.");
        var player = (Dictionary<string, object>)result["progress"];
        profileLabel(player["name"] + "  ·  Lv. " + player["level"]);
        player["playSeconds"] = DesktopTheme.OfflinePlaySeconds;
        result["mine"] = true;
        result["person"] = new { name = player["name"], online = false };
        result["page"] = new { theme = "ocean", bio = "" };
        return result;
    }

    private async Task<object> Execute(string op, Dictionary<string, object> args)
    {
        object value;
        if (op == "theme" && args.TryGetValue("studio", out value) && value is bool)
        {
            DesktopTheme.SetStudio((bool)value);
            return new { studio = DesktopTheme.IsStudio };
        }
        if (op == "suit" && args.TryGetValue("enabled", out value) && value is bool)
        {
            setSuit((bool)value);
            suit = (bool)value;
            return new { baseSuit = suit };
        }
        if (op == "icons" && args.TryGetValue("keys", out value))
        {
            var keys = value as System.Collections.IEnumerable;
            var icons = new Dictionary<string, string>();
            var missing = new List<string>();
            if (keys != null) foreach (var key in keys.OfType<string>().Take(24))
            {
                if (!Regex.IsMatch(key, @"^(-1|[01356]):[0-9]{1,9}$")) continue;
                if (suit && Regex.IsMatch(key, @"^1:40[1-8]03301$"))
                {
                    icons[key] = baseSuitIcon.Value;
                    continue;
                }
                string[] pair = key.Split(':');
                var bitmap = ItemIcons.Lookup(int.Parse(pair[0]), int.Parse(pair[1]));
                if (bitmap == null) { missing.Add(key); continue; }
                using (var buffer = new MemoryStream())
                {
                    var encoder = new PngBitmapEncoder();
                    encoder.Frames.Add(BitmapFrame.Create(bitmap));
                    encoder.Save(buffer);
                    icons[key] = Convert.ToBase64String(buffer.ToArray());
                }
            }
            if (missing.Count > 0 && social != null)
            {
                var response = await social.Club("icons", new { keys = missing });
                if (response.TryGetValue("icons", out value) && value is Dictionary<string, object>)
                    foreach (var pair in (Dictionary<string, object>)value)
                        if (pair.Value is string) icons[pair.Key] = (string)pair.Value;
            }
            return new { icons = icons };
        }
        if (social != null)
        {
            if (op == "pinChat")
            {
                object state;
                if (!args.TryGetValue("code", out value) || !(value is int) ||
                    !args.TryGetValue("pinned", out state) || !(state is bool))
                    throw new InvalidOperationException("Invalid contact.");
                social.SetClubPin((int)value, (bool)state);
                return new { pins = social.ClubPins };
            }
            var response = await social.Club(op, args);
            if (op == "welcome")
            {
                response["studio"] = DesktopTheme.IsStudio;
                response["baseSuit"] = suit;
                response["openShop"] = openShop;
                response["openGallery"] = OpenGallery;
                response["openMessages"] = OpenMessages;
                response["pins"] = social.ClubPins;
                if (OpenMessages) response["peer"] = RequestedPeer > 0 ? RequestedPeer : social.UnreadClubPeer;
            }
            return response;
        }
        if (op == "media" && args.TryGetValue("id", out value) && value is int && (int)value != 0)
            return json.DeserializeObject(await local("collection", ((int)value).ToString(System.Globalization.CultureInfo.InvariantCulture)));
        if (op != "welcome" && op != "profile") throw new InvalidOperationException("This page is online only.");
        if (snapshot == null || snapshot.IsFaulted || snapshot.IsCanceled) snapshot = ReadOffline();
        var profile = await snapshot;
        if (op == "welcome") return new { me = profile["progress"], offline = true, baseSuit = suit, studio = DesktopTheme.IsStudio,
            wallet = profile.TryGetValue("wallet", out value) ? value : null };
        return profile;
    }

    private async void Message(object sender, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if (closed || e.Source != "about:blank" || e.WebMessageAsJson.Length > 490000) return;
        Request request;
        try { request = json.Deserialize<Request>(e.WebMessageAsJson); }
        catch (ArgumentException) { return; }
        catch (InvalidOperationException) { return; }
        if (request == null || string.IsNullOrEmpty(request.op)) return;
        if (request.op == "readChat" && social != null)
        {
            object code;
            if (request.@params != null && request.@params.TryGetValue("code", out code) && code is int && dialog.IsActive)
                social.MarkClubRead((int)code);
            return;
        }
        if (request.op == "close") { dialog.Close(); return; }
        if (request.id < 1 || request.@params == null) return;
        bool order = request.op == "draw" || request.op == "buy" || request.op == "claim" ||
            request.op == "marketList" || request.op == "marketBuy" || request.op == "marketWithdraw" ||
            request.op == "tradeAccept" || request.op == "coinExchange";
        if (order) orders++;
        object response;
        try { response = await Execute(request.op, request.@params); }
        catch (Exception ex)
        {
            System.Diagnostics.Trace.WriteLine(ex);
            response = new { error = ex is IOException || ex is InvalidOperationException ? ex.Message :
                "Unable to load the profile. Check the connection and try again." };
        }
        finally { if (order) orders--; }
        if (!closed) web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { id = request.id, data = response }));
    }
}
