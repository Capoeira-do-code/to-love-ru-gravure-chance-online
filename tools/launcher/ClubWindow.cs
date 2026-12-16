using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Media.Imaging;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

// The launcher executes only its embedded club UI. The web page never receives
// the game credential, profile directory or a general-purpose launcher API.
internal sealed partial class ClubWindow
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
    internal ClubPortrait OfflineIdentity { get; set; }
    internal string OfflinePhotoFolder { get; set; }
    internal ClubScene SceneAssets { get; set; }
    private Dictionary<string, object> photos;
    internal string OpenSection { get; set; }
    internal event Action Closed;
    internal void RefreshOfflineSave()
    {
        if (closed || social != null) return;
        snapshot = null;
        photos = null;
        if (web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson("{\"offlineSaveChanged\":true}");
    }
    internal void Close() { if (!closed) dialog.Close(); }
    internal void ShowSection(string page)
    {
        if (closed) return;
        if (social == null && (page == "studio" || page == "story" || page == "advanced"))
        {
            if (surface == page) ActivateLibrary();
            else OpenLibrary(page, 0, 0);
            return;
        }
        OpenSection = page;
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
        if (web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { openSection = page }));
    }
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
    private bool closed, suit, unsavedRules;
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
        lifetime = owner;
        this.local = local;
        this.openShop = openShop;
        this.suit = suit;
        this.setSuit = setSuit;
        this.profileLabel = profileLabel;
        web = new WebView2 { DefaultBackgroundColor = DesktopTheme.IsStudio
            ? System.Drawing.Color.FromArgb(244, 245, 249) : System.Drawing.Color.FromArgb(16, 17, 22) };
        dialog = new Window {
            Owner = owner, Title = "Player Club · " + (social == null ? "Offline" : "Online"),
            Icon = owner.Icon, Width = 1240, Height = 846, MinWidth = 540, MinHeight = 440,
            WindowStartupLocation = WindowStartupLocation.CenterOwner, Content = web, ShowInTaskbar = false
        };
        Display.Fit(dialog);
        dialog.Loaded += Load;
        dialog.Closing += (s,e) => {
            if (!owner.IsVisible) return;
            if (orders > 0) e.Cancel = true;
            else if (surface == "advanced" && unsavedRules && web.CoreWebView2 != null)
            {
                e.Cancel = true;
                Post(new { confirmClose = true });
            }
        };
        DesktopTheme.Changed += ThemeChanged;
        dialog.Closed += delegate
        {
            closed = true;
            DesktopTheme.Changed -= ThemeChanged;
            web.Dispose();
            if (Closed != null) Closed();
        };
    }

    public void Show()
    {
        // Center on the invoking window, then let users put either window in front.
        var owner = dialog.Owner;
        EventHandler finish = delegate { Close(); };
        owner.Closed += finish;
        dialog.Closed += delegate { owner.Closed -= finish; };
        dialog.ShowInTaskbar = surface != "editor";
        dialog.Show();
        if (!closed && surface != "editor") dialog.Owner = null;
    }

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
                .Replace("<body", surface == null ? "<body" : "<body data-surface=\"" + surface + "\"")
                .Replace("<head>", "<head><meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: https://club.tlr.invalid; font-src data:; base-uri 'none'; form-action 'none'\">")
                .Replace("<link rel=\"stylesheet\" href=\"/club/style.css\">", "<style>" + Asset("css") + "</style>")
                .Replace("/club/meguro.jpg", artwork + "meguro.jpg")
                .Replace("/club/logo.png", artwork + "logo.png")
                .Replace("/club/panorama.png", artwork + "panorama.png")
                .Replace("<script src=\"/club/app.js\"></script>", "<script>" +
                    (surface == "studio" ? Asset("3d.js") : (surface == null || surface == "advanced") && social == null ? Asset("local.js") : "") + "\n" + Asset("js") + "</script>");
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
            throw new IOException("Unable to load the offline collection. Check Game files and reload your save.");
        var player = (Dictionary<string, object>)result["progress"];
        object cached;
        photos = result.TryGetValue("cachedPhotos", out cached) ? cached as Dictionary<string, object> : null;
        result.Remove("cachedPhotos");
        if (OfflineIdentity != null && !string.IsNullOrEmpty(OfflineIdentity.name))
            player["name"] = OfflineIdentity.name;
        profileLabel(player["name"] + "  ·  Lv. " + player["level"]);
        player["localPicture"] = OfflineIdentity == null ? null : OfflineIdentity.picture;
        player["playSeconds"] = DesktopTheme.OfflinePlaySeconds;
        result["mine"] = true;
        result["person"] = player;
        result["page"] = new { theme = OfflineIdentity == null ? "ocean" : OfflineIdentity.theme,
            bio = OfflineIdentity == null ? "" : OfflineIdentity.bio };
        return result;
    }

    // Read the immutable photo that belongs to this snapshot without starting
    // PowerShell and Python for every thumbnail. JS supplies only the card ID.
    private object ReadLocalCard(string digest)
    {
        if (digest == null || !Regex.IsMatch(digest, @"\A[a-f0-9]{64}\z") ||
            (File.GetAttributes(OfflinePhotoFolder) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException();
        var path = Path.Combine(OfflinePhotoFolder, digest + ".jpg");
        var file = new FileInfo(path);
        if (!file.Exists || file.Length <= 0 || file.Length > 4 * 1024 * 1024 ||
            (file.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Photo unavailable. Reload your offline save.");
        var bytes = File.ReadAllBytes(path);
        using (var hash = SHA256.Create())
            if (!string.Equals(BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", ""), digest,
                               StringComparison.OrdinalIgnoreCase))
                throw new IOException("Photo has changed. Reload your offline save.");
        return new { mime = "image/jpeg", data = Convert.ToBase64String(bytes) };
    }

    private async Task<object> Execute(string op, Dictionary<string, object> args)
    {
        object value;
        if (personalCard && op != "welcome" && op != "profile" && op != "sceneAsset")
            throw new InvalidOperationException("Online card previews are read-only.");
        if ((op == "offlineWallet" || op == "offlineInventory" || op == "offlineActivities") && (social != null || (surface != null && !(surface == "advanced" && op == "offlineActivities")) || local == null))
            throw new InvalidOperationException("Open the offline Player Club to edit your save.");
        if (op == "storyEpisode" || op == "unlockStory")
        {
            int id = Positive(args, "id");
            if (social != null || surface != "story" || local == null || id == 0 || args.Count != 1 || orders > 1)
                throw new InvalidOperationException("Select an episode in Read story.");
            return json.DeserializeObject(await local(op, id.ToString(System.Globalization.CultureInfo.InvariantCulture)));
        }
        if (op == "offlineActivities")
        {
            if (orders > 1) throw new InvalidOperationException("Wait for the current edit to finish.");
            // Windows PowerShell may read redirected stdin in the system code page.
            string payload = Regex.Replace(json.Serialize(args), @"[^\x00-\x7f]",
                m => "\\u" + ((int)m.Value[0]).ToString("x4"));
            var result = json.DeserializeObject(await local(op, payload));
            if (!args.TryGetValue("action", out value) || !Equals(value, "list")) snapshot = null;
            return result;
        }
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
            if (op == "openLibrary" && surface == null)
            {
                long id = CardId(args);
                if (!args.TryGetValue("page", out value) || !Equals(value, "studio") || id == 0)
                    throw new InvalidOperationException("Select one of your photo cards.");
                var scene = await social.Club("cardScene", new { id = id });
                if (scene.TryGetValue("error", out value))
                {
                    if (Convert.ToString(value).IndexOf("unknown", StringComparison.OrdinalIgnoreCase) >= 0)
                        throw new InvalidOperationException("This server needs an update to open photo cards in 3D.");
                    return scene;
                }
                if (!scene.ContainsKey("cards") || !scene.ContainsKey("equipment") ||
                    !scene.TryGetValue("mine", out value) || !Equals(value,true))
                    throw new InvalidOperationException("This server needs an update to open photo cards in 3D.");
                await Task.Yield();
                if (!closed) OpenLibrary("studio", 0, id, scene);
                return new { opened = true };
            }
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
        if (op == "openLibrary" && surface == null)
        {
            if (!args.TryGetValue("page", out value) || !(value is string) ||
                ((string)value != "story" && (string)value != "studio" && (string)value != "advanced")) throw new InvalidOperationException("Unknown viewer.");
            await Task.Yield();
            if (!closed) OpenLibrary((string)value, Positive(args, (string)value == "advanced" ? "section" : "actor"), CardId(args));
            return new { opened = true };
        }
        if (op == "editScene" && surface == "studio")
        {
            await Task.Yield();
            if (!closed) ToggleEditor(args);
            return new { opened = sceneEditor != null };
        }
        if (op == "syncScene" && surface == "studio")
        {
            if (sceneEditor != null) sceneEditor.UpdatePanel(args);
            return new { ok = true };
        }
        if (op == "changeScene" && surface == "editor" && preview != null)
        {
            if (args.TryGetValue("field",out value) && value is string &&
                Regex.IsMatch((string)value, @"\A(actor|outfit|pose|frame|face|background|prop|restore)\z"))
                preview.Post(new { sceneEdit = new { field = value, choice = Positive(args, "choice") } });
            return new { ok = true };
        }
        if (op == "pickPortrait" && OfflineIdentity != null)
        {
            // Leave the WebView message callback before starting the native picker.
            await Task.Yield();
            return new { picture = closed ? null : OfflineIdentity.Pick(dialog) };
        }
        if (op == "saveLocalProfile" && OfflineIdentity != null)
        {
            OfflineIdentity.Save(args);
            snapshot = null;
            return new { saved = true };
        }
        if (op == "sceneAsset" && SceneAssets != null && args.TryGetValue("asset", out value) && value is string)
            return await Task.Run(() => SceneAssets.Read((string)value, suit));
        if (op == "library") return json.DeserializeObject(await local("library", null));
        if (op == "reloadLocal") { snapshot = null; return new { refreshed = true }; }
        if (op == "offlineInventory" || op == "offlineWallet")
        {
            if (orders > 1) throw new InvalidOperationException("Wait for the current edit to finish.");
            var edit = json.DeserializeObject(await local(op == "offlineWallet" ? "wallet" : "inventory", json.Serialize(args)));
            snapshot = null;
            return edit;
        }
        if (op == "media" && args.TryGetValue("id", out value) && (value is int || value is long) && Convert.ToInt64(value) > 0)
        {
            string key = Convert.ToString(value, System.Globalization.CultureInfo.InvariantCulture);
            object digest;
            if (OfflinePhotoFolder != null && photos != null && photos.TryGetValue(key, out digest))
                return await Task.Run(() => ReadLocalCard(digest as string));
            return json.DeserializeObject(await local("collection", key));
        }
        if (op != "welcome" && op != "profile") throw new InvalidOperationException("This page is online only.");
        if (op == "welcome" && surface != null) return new {
            offline = !personalCard, personalCard = personalCard, me = new { name = personalCard ? "Online" : "Offline" },
            studio = DesktopTheme.IsStudio, baseSuit = suit,
            surface = surface, actor = requestedActor, section = surface == "advanced" ? requestedActor : 0,
            card = requestedCard, panel = panelState
        };
        if (personalCard) return await snapshot;
        object delivery = null;
        if (op == "welcome" && surface == null && OfflinePhotoFolder != null && snapshot == null &&
            File.Exists(Path.Combine(Path.GetDirectoryName(OfflinePhotoFolder), "club-activities.json")))
        {
            try { delivery = json.DeserializeObject(await local("offlineActivities", "{\"action\":\"login\"}")); }
            catch (IOException ex) { delivery = new { error = ex.Message }; }
            catch (InvalidOperationException ex) { delivery = new { error = ex.Message }; }
        }
        if (snapshot == null || snapshot.IsFaulted || snapshot.IsCanceled) snapshot = ReadOffline();
        var profile = await snapshot;
        if (op == "welcome") return new { me = profile["progress"], delivery = delivery, offline = true, baseSuit = suit, studio = DesktopTheme.IsStudio, openSection = OpenSection,
            inventoryVersion = profile.TryGetValue("inventoryVersion", out value) ? value : null,
            live = profile.TryGetValue("live", out value) && true.Equals(value),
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
        if (request.op == "advancedDraft" && surface == "advanced" && request.@params != null)
        {
            object changed;
            if (request.@params.TryGetValue("dirty", out changed) && changed is bool) unsavedRules = (bool)changed;
            return;
        }
        if (request.op == "close") { dialog.Close(); return; }
        if (request.id < 1 || request.@params == null) return;
        bool order = request.op == "draw" || request.op == "buy" || request.op == "claim" || request.op == "offlineInventory" || request.op == "offlineWallet" ||
            request.op == "unlockStory" || request.op == "offlineActivities" ||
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
