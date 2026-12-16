using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Automation.Peers;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

internal sealed class LauncherSettings
{
    public bool ShowRiver { get; set; }
    public bool ShowSchool { get; set; }
    public bool ControlsPinned { get; set; }
    public int GameVolume { get; set; }
    public bool BaseSuit { get; set; }
    public bool PreferOfflineClub { get; set; }
    public bool SkipTutorial { get; set; }
    public bool OfflineFreeShotCamera { get; set; }
    public bool OfflinePanShotCamera { get; set; }
    public bool SkipGameplay { get; set; }
    public bool UnlockQuests { get; set; }
    public bool Notifications { get; set; }
    public bool UseRemoteServer { get; set; }
    public string RemoteAddress { get; set; }
    public string RemoteCaPath { get; set; }
    public string ResourceBaseUrl { get; set; }
    public string ArtworkPath { get; set; }
    public bool EnglishMode { get; set; }
    public int GraphicsMode { get; set; }
    public bool AnimateHomeCharacter { get; set; }
    public bool LocalPhotoPractice { get; set; }
    public bool SeasonalEvents { get; set; }
    public bool IncludeTrainingEvents { get; set; }

    public LauncherSettings()
    {
        GameVolume = 100;
        BaseSuit = true;
        Notifications = true;
        EnglishMode = true;
        AnimateHomeCharacter = true;
        SeasonalEvents = true;
    }

    private void SetDefaultServer(bool selectRemote)
    {
        RemoteAddress = string.IsNullOrEmpty(ClientUpdates.ServerUrl)
            ? "https://toloveru.fitnessapp.win/" : ClientUpdates.ServerUrl;
        RemoteAddress = RemoteOrigin(RemoteEndpoint());
        UseRemoteServer = selectRemote;
    }

    internal static LauncherSettings Defaults()
    {
        var defaults = new LauncherSettings();
        defaults.SetDefaultServer(true);
        if (!string.IsNullOrEmpty(ClientUpdates.ResourceBaseUrl))
        {
            defaults.ResourceBaseUrl = ClientUpdates.ResourceBaseUrl;
            if (!defaults.ResourceBaseUrl.StartsWith("https://", StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("A distribution mirror requires HTTPS.");
            defaults.ValidateResourceUrl();
        }
        return defaults;
    }

    public static LauncherSettings Read(string path, JavaScriptSerializer json)
    {
        if (!File.Exists(path)) return Defaults();
        var saved = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(path));
        if (saved == null)
            throw new InvalidDataException("The saved settings file is empty.");
        var stored = json.ConvertToType<LauncherSettings>(saved);
        if (string.IsNullOrWhiteSpace(stored.RemoteAddress) && string.IsNullOrWhiteSpace(stored.RemoteCaPath))
        {
            // Older automatic saves wrote false and a null address. Saving the
            // Connection dialog wrote a string, even when "On this PC" was selected.
            bool unconfigured = !saved.ContainsKey("UseRemoteServer") ||
                (saved.ContainsKey("RemoteAddress") && stored.RemoteAddress == null);
            stored.SetDefaultServer(stored.UseRemoteServer || unconfigured);
        }
        return stored;
    }

    public void Write(string path, JavaScriptSerializer json)
    {
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            File.WriteAllText(temporary, json.Serialize(this), new UTF8Encoding(false));
            if (File.Exists(path))
                File.Replace(temporary, path, null);
            else
                File.Move(temporary, path);
        }
        finally
        {
            if (File.Exists(temporary))
                File.Delete(temporary);
        }
    }

    public Uri RemoteEndpoint()
    {
        var address = (RemoteAddress ?? "").Trim();
        Uri endpoint;
        if (!address.StartsWith("https://", StringComparison.OrdinalIgnoreCase)
            || address.Substring(8).TrimEnd('/').IndexOfAny(new[] { '/', '\\', '@', '?', '#' }) >= 0
            || !Uri.TryCreate(address, UriKind.Absolute, out endpoint)
            || endpoint.Scheme != Uri.UriSchemeHttps
            || (endpoint.HostNameType != UriHostNameType.Dns && endpoint.HostNameType != UriHostNameType.IPv4)
            || endpoint.UserInfo.Length != 0 || endpoint.Port < 1
            || endpoint.AbsolutePath != "/" || endpoint.Query.Length != 0 || endpoint.Fragment.Length != 0)
            throw new ArgumentException("Enter an HTTPS address with a hostname or IPv4 address and an optional port.");
        return endpoint;
    }

    public static string RemoteOrigin(Uri endpoint)
    {
        return new UriBuilder(Uri.UriSchemeHttps, endpoint.IdnHost, endpoint.IsDefaultPort ? -1 : endpoint.Port)
            .Uri.GetLeftPart(UriPartial.Authority);
    }

    public bool RemoteCaAvailable()
    {
        return string.IsNullOrEmpty(RemoteCaPath) || (Path.IsPathRooted(RemoteCaPath) && File.Exists(RemoteCaPath));
    }

    private void ValidateRemote()
    {
        RemoteAddress = RemoteOrigin(RemoteEndpoint());
        if (!RemoteCaAvailable())
            throw new ArgumentException("Select the CA certificate again or remove it to use the server URL on its own.");
    }

    private void ValidateResourceUrl()
    {
        if (string.IsNullOrWhiteSpace(ResourceBaseUrl))
        {
            ResourceBaseUrl = "";
            return;
        }
        Uri address;
        var scheme = ResourceBaseUrl.IndexOf("://", StringComparison.Ordinal);
        if (scheme < 0 || ResourceBaseUrl.Any(character => char.IsWhiteSpace(character) || char.IsControl(character))
            || ResourceBaseUrl.IndexOfAny(new[] { '\\', '?', '#' }) >= 0
            || !Uri.TryCreate(ResourceBaseUrl, UriKind.Absolute, out address) || address.UserInfo.Length != 0 || address.Port < 1
            || (address.Scheme != "https" && !(address.Scheme == "http" &&
                (address.Host == "127.0.0.1" || address.Host == "localhost" || address.Host == "[::1]"))))
            throw new ArgumentException("Enter an HTTPS URL for the game files folder.");
        var firstSlash = ResourceBaseUrl.IndexOf('/', scheme + 3);
        if (firstSlash >= 0)
            foreach (var segment in ResourceBaseUrl.Substring(firstSlash).Split('/'))
            {
                var name = Uri.UnescapeDataString(segment);
                if (System.Text.RegularExpressions.Regex.IsMatch(segment, @"%(?![0-9a-fA-F]{2})")
                    || (name.Length != 0 && name.TrimEnd(' ', '.').Length == 0)
                    || name.IndexOfAny(new[] { '/', '\\', '%', ';', '?', '#' }) >= 0 || name.Any(char.IsControl))
                    throw new ArgumentException("Use a URL that points directly to the game files folder.");
            }
        // The resolver appends the verified filename for each missing package.
        if (address.AbsolutePath.EndsWith("/gravure-chance-1.11.2.apk", StringComparison.Ordinal)
            || address.AbsolutePath.EndsWith("/tologra-revival-v014.apk", StringComparison.Ordinal)
            || System.Text.RegularExpressions.Regex.IsMatch(address.AbsolutePath,
                @"/(?:resources/v1|releases/download/resources-v1)/(gravure-chance-1\.11\.2|tologra-revival-v014)\.pak\.[0-9]{3}$"))
            address = new Uri(address, ".");
        else if (address.AbsolutePath.EndsWith(".apk", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Use the original APK filename or a link to the download folder.");
        ResourceBaseUrl = address.AbsoluteUri.TrimEnd('/') + "/";
    }

    public static BitmapSource ReadArtwork(Stream stream, int width)
    {
        var image = new BitmapImage();
        image.BeginInit();
        image.CacheOption = BitmapCacheOption.OnLoad;
        image.DecodePixelWidth = width;
        image.StreamSource = stream;
        image.EndInit();
        image.Freeze();
        return image;
    }

    public static BitmapSource ReadArtwork(string path)
    {
        using (var stream = File.OpenRead(path))
        {
            if (stream.Length > 32L * 1024 * 1024)
                throw new InvalidDataException("Choose an image smaller than 32 MB.");
            return ReadArtwork(stream, 1600);
        }
    }

    internal static string LauncherUpdateMessage(string detail)
    {
        // Only a canonical version crosses this boundary. Do not display
        // arbitrary text returned by a remote endpoint as an update prompt.
        if (string.IsNullOrEmpty(detail)) return null;
        var match = System.Text.RegularExpressions.Regex.Match(detail,
            @"(?:^|\s)GRAVURE_LAUNCHER_UPDATE=([0-9]{1,10}\.[0-9]{1,10}\.[0-9]{1,10})(?=\s|$)");
        Version minimum;
        if (!match.Success || !Version.TryParse(match.Groups[1].Value, out minimum) ||
            minimum.ToString() != match.Groups[1].Value || minimum <= new Version(ClientUpdates.CurrentVersion))
            return null;
        return "Online play requires launcher v" + minimum + " or later. You have v" +
            ClientUpdates.CurrentVersion + ". Update the launcher and try again.";
    }

    private static string RemoteFailureMessage(Exception failure, bool pinnedCa)
    {
        var detail = failure.Message;
        var update = LauncherUpdateMessage(detail);
        if (update != null) return update;
        if (detail.StartsWith("[gravure:public-connection]", StringComparison.Ordinal))
            return "Could not reach the HTTPS address. Check the hostname, port and certificate.";
        if (detail.StartsWith("[gravure:discovery]", StringComparison.Ordinal))
            return "The address did not provide the game connection settings. Check the URL with your server admin.";
        if (detail.StartsWith("[gravure:direct-connection]", StringComparison.Ordinal))
            return "Could not reach the game port. Check the port and your network connection.";
        if (detail.StartsWith("[gravure:game-certificate]", StringComparison.Ordinal))
            return pinnedCa ? "The game certificate could not be verified. Select the server's ca.pem file."
                : "The game certificate could not be verified. Contact your server admin.";
        if (detail.StartsWith("[gravure:tunnel]", StringComparison.Ordinal))
            return "The game tunnel is unavailable. Ask your server admin to check the WebSocket proxy.";
        if (detail.StartsWith("[gravure:game-health]", StringComparison.Ordinal))
            return "The server sent an invalid status response. Contact your server admin.";
        if (detail.StartsWith("[gravure:bootstrap]", StringComparison.Ordinal))
            return "The server failed to start the game session. Contact your server admin.";
        if (failure is TimeoutException)
            return "The connection test timed out. Check your network and try again.";
        return pinnedCa ? "Could not connect. Check the address, port and CA certificate."
            : "Could not connect. Check the server's HTTPS address.";
    }

    internal static void ShowReleaseNotes(Window owner)
    {
        foreach (Window open in owner.OwnedWindows)
        {
            if (open.FindName("CloseNotes") == null) continue;
            if (open.WindowState == WindowState.Minimized) open.WindowState = WindowState.Normal;
            open.Activate();
            return;
        }
        Window dialog;
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("ClientInfo.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        Display.Fit(dialog);
        dialog.Owner = owner;
        ConfigureReleaseNotes(dialog);
        dialog.Show();
    }

    internal static void ConfigureReleaseNotes(Window dialog)
    {
        ((Button)dialog.FindName("CloseNotes")).Click += delegate { dialog.Close(); };
        ((TextBlock)dialog.FindName("InstalledVersion")).Text = "Installed  v" + ClientUpdates.CurrentVersion;
        var older = (Button)dialog.FindName("OlderNotes");
        var credits = (Button)dialog.FindName("Credits");
        var back = (Button)dialog.FindName("BackToLatest");
        var history = (Button)dialog.FindName("BackToArchive");
        var latest = (StackPanel)dialog.FindName("LatestRelease");
        var details = (StackPanel)dialog.FindName("ReleaseDetails");
        var current = (StackPanel)dialog.FindName("CurrentChanges");
        var archive = (StackPanel)dialog.FindName("OlderReleases");
        var contributors = (StackPanel)dialog.FindName("CreditsSection");
        var scroll = (ScrollViewer)dialog.FindName("NotesScroll");
        double latestOffset = 0, archiveOffset = 0;
        Button latestFocus = older, archiveFocus = null;

        Action<StackPanel, string, Button, double> showPage = (page, heading, focus, offset) =>
        {
            dialog.Title = "To Love Ru · " + heading;
            ((TextBlock)dialog.FindName("NotesTitle")).Text = heading;
            foreach (var section in new[] { latest, details, archive, contributors })
                section.Visibility = section == page ? Visibility.Visible : Visibility.Collapsed;
            older.Visibility = credits.Visibility = latest.Visibility;
            history.Visibility = focus == history ? Visibility.Visible : Visibility.Collapsed;
            back.Visibility = page == latest || focus == history ? Visibility.Collapsed : Visibility.Visible;
            focus.Focus();
            scroll.ScrollToVerticalOffset(offset);
        };
        // Topic links and the full release share one copy of each section.
        RoutedEventHandler open = (sender, args) =>
        {
            var button = (Button)sender;
            var target = (StackPanel)dialog.FindName((string)button.Tag);
            bool previous = button.Parent == archive;
            if (previous)
            {
                archiveFocus = button;
                archiveOffset = scroll.VerticalOffset;
            }
            else
            {
                latestFocus = button;
                latestOffset = scroll.VerticalOffset;
            }
            foreach (StackPanel section in details.Children)
                section.Visibility = section == (previous ? target : current) ? Visibility.Visible : Visibility.Collapsed;
            foreach (StackPanel topic in current.Children)
                topic.Visibility = target == current || target == topic ? Visibility.Visible : Visibility.Collapsed;
            var version = previous ? (string)button.CommandParameter : "v" + ClientUpdates.CurrentVersion;
            showPage(details, "Release notes · " + version, previous ? history : back, 0);
        };
        foreach (Button button in latest.Children) button.Click += open;
        foreach (Button button in archive.Children) button.Click += open;
        older.Click += delegate {
            latestFocus = older;
            latestOffset = scroll.VerticalOffset;
            showPage(archive, "Older release notes", back, 0);
        };
        credits.Click += delegate {
            latestFocus = credits;
            latestOffset = scroll.VerticalOffset;
            showPage(contributors, "Credits", back, 0);
        };
        history.Click += delegate { showPage(archive, "Older release notes", archiveFocus, archiveOffset); };
        back.Click += delegate { showPage(latest, "Release notes", latestFocus, latestOffset); };
    }

    public static Window CreateEditor(Window owner, LauncherSettings current, Action<LauncherSettings, bool> save,
        Func<LauncherSettings, Task<string>> checkRemote, Func<Task<ClientUpdates.CheckResult>> checkUpdates,
        Func<string, string, Action<ResourceTransfer>, Task<string>> resourcesAction,
        Action cancelDownload, Action openData, int tab, string resourceMessage, bool canRetryLaunch)
    {
        Window dialog;
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("LauncherSettings.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        Display.Fit(dialog);
        // Independent z-order lets the user bring Home or Player Club forward.
        // The launcher closes this editor when it exits.
        dialog.Icon = owner.Icon;
        ((Button)dialog.FindName("CancelSettings")).Click += delegate { dialog.Close(); };

        var version = (Button)dialog.FindName("SettingsVersion");
        version.Content = "v" + ClientUpdates.CurrentVersion;
        version.Click += delegate { ShowReleaseNotes(dialog); };
        var updates = (Button)dialog.FindName("CheckUpdates");
        var updateStatus = (TextBlock)dialog.FindName("UpdateStatus");
        updates.Click += async delegate
        {
            if (!updates.IsEnabled) return;
            updates.IsEnabled = false;
            updateStatus.SetResourceReference(TextBlock.ForegroundProperty, "UiSecondary");
            updateStatus.Text = "Checking for updates…";
            updateStatus.Visibility = Visibility.Visible;
            var report = await checkUpdates();
            if (!dialog.IsVisible) return;
            updates.IsEnabled = true;
            updateStatus.SetResourceReference(TextBlock.ForegroundProperty,
                report.Failed ? "UiDanger" : report.ReadyVersion != null ? "UiOk" : "UiText");
            updateStatus.Text = report.Message;
            var peer = UIElementAutomationPeer.FromElement(updateStatus) ?? UIElementAutomationPeer.CreatePeerForElement(updateStatus);
            if (peer != null) peer.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        };

        var local = (RadioButton)dialog.FindName("LocalConnection");
        var remote = (RadioButton)dialog.FindName("RemoteConnection");
        var remoteFields = (StackPanel)dialog.FindName("RemoteFields");
        var address = (TextBox)dialog.FindName("RemoteAddress");
        var caPath = (TextBox)dialog.FindName("RemoteCaPath");
        var resources = (TextBox)dialog.FindName("ResourceBaseUrl");
        var resourceStatus = (TextBlock)dialog.FindName("ResourceStatus");
        var resourceProgress = (ProgressBar)dialog.FindName("ResourceProgress");
        var artwork = (TextBox)dialog.FindName("ArtworkPath");
        var preview = (Image)dialog.FindName("ArtworkPreview");
        var cover = owner.FindName("HeroArtwork") as System.Windows.Media.ImageBrush;
        if (cover != null) preview.Source = cover.ImageSource;
        var clearCa = (Button)dialog.FindName("ClearRemoteCa");
        var check = (Button)dialog.FindName("CheckRemote");
        var status = (TextBlock)dialog.FindName("RemoteStatus");
        var error = (TextBlock)dialog.FindName("SettingsError");
        var english = (CheckBox)dialog.FindName("EnglishMode");
        local.IsChecked = !current.UseRemoteServer;
        remote.IsChecked = current.UseRemoteServer;
        address.Text = current.RemoteAddress ?? "";
        caPath.Text = current.RemoteCaPath ?? "";
        resources.Text = current.ResourceBaseUrl ?? "";
        artwork.Text = current.ArtworkPath ?? "";
        resourceStatus.Text = resourceMessage;
        var tabs = (TabControl)dialog.FindName("SettingsTabs");
        tabs.SelectedIndex = tab;
        ((Button)dialog.FindName("ResetResourceUrl")).Click += (sender, args) => resources.Clear();
        clearCa.IsEnabled = caPath.Text.Length != 0;
        clearCa.Click += (sender, args) => caPath.Text = "";
        english.IsChecked = current.EnglishMode;
        var theme = (ComboBox)dialog.FindName("DesktopTheme");
        bool initialStudio = DesktopTheme.IsStudio;
        theme.SelectedIndex = initialStudio ? 1 : 0;
        var graphics = (ComboBox)dialog.FindName("GraphicsMode");
        graphics.SelectedIndex = current.GraphicsMode >= 1 && current.GraphicsMode <= 3 ? current.GraphicsMode : 0;
        var animateHome = (CheckBox)dialog.FindName("AnimateHomeCharacter");
        animateHome.IsChecked = current.AnimateHomeCharacter;
        ((CheckBox)dialog.FindName("IncludeTrainingEvents")).IsChecked = current.IncludeTrainingEvents;
        var skipTutorial = (CheckBox)dialog.FindName("SkipTutorial");
        var shotCamera = (RadioButton)dialog.FindName("OfflineFreeShotCamera");
        var panCamera = (RadioButton)dialog.FindName("OfflinePanShotCamera");
        var skipGameplay = (CheckBox)dialog.FindName("SkipGameplay");
        var unlock = (CheckBox)dialog.FindName("UnlockQuests");
        var notifications = (CheckBox)dialog.FindName("Notifications");
        skipTutorial.IsChecked = current.SkipTutorial;
        if (current.OfflinePanShotCamera) panCamera.IsChecked = true;
        else if (current.OfflineFreeShotCamera) shotCamera.IsChecked = true;
        skipGameplay.IsChecked = current.SkipGameplay;
        unlock.IsChecked = current.UnlockQuests;
        notifications.IsChecked = current.Notifications;
        int remoteRevision = 0;
        string serverLocale = null;
        Action<string> announce = message =>
        {
            status.Text = message;
            var peer = UIElementAutomationPeer.FromElement(status) ?? UIElementAutomationPeer.CreatePeerForElement(status);
            if (peer != null)
                peer.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        };
        Action resetCheck = () =>
        {
            remoteRevision++;
            serverLocale = null;
            status.Text = "";
            status.ToolTip = null;
            error.Text = "";
        };
        Action<bool> showRemote = enabled =>
        {
            remoteFields.Visibility = enabled ? Visibility.Visible : Visibility.Collapsed;
            ((TextBlock)dialog.FindName("LocalHelp")).Visibility = enabled ? Visibility.Collapsed : Visibility.Visible;
            resetCheck();
        };
        showRemote(current.UseRemoteServer);
        remote.Checked += (sender, args) => showRemote(true);
        local.Checked += (sender, args) => showRemote(false);
        address.TextChanged += (sender, args) => resetCheck();
        caPath.TextChanged += (sender, args) =>
        {
            clearCa.IsEnabled = caPath.Text.Length != 0;
            resetCheck();
        };
        ((Button)dialog.FindName("BrowseRemoteCa")).Click += (sender, args) =>
        {
            var file = new OpenFileDialog
            {
                Title = "Choose a server CA certificate",
                Filter = "PEM certificate (*.pem;*.crt)|*.pem;*.crt|All files (*.*)|*.*",
                CheckFileExists = true
            };
            if (file.ShowDialog(dialog) == true)
                caPath.Text = file.FileName;
        };

        Func<LauncherSettings> readDraft = () => new LauncherSettings
        {
            UseRemoteServer = remote.IsChecked == true,
            RemoteAddress = address.Text.Trim(),
            RemoteCaPath = caPath.Text,
            ResourceBaseUrl = resources.Text.Trim(),
            ArtworkPath = artwork.Text,
            ShowRiver = current.ShowRiver && artwork.Text == (current.ArtworkPath ?? ""),
            ShowSchool = current.ShowSchool && artwork.Text == (current.ArtworkPath ?? ""),
            ControlsPinned = current.ControlsPinned,
            GameVolume = current.GameVolume,
            BaseSuit = current.BaseSuit,
            PreferOfflineClub = current.PreferOfflineClub,
            SkipTutorial = skipTutorial.IsChecked == true,
            OfflineFreeShotCamera = shotCamera.IsChecked == true,
            OfflinePanShotCamera = panCamera.IsChecked == true,
            SkipGameplay = skipGameplay.IsChecked == true,
            UnlockQuests = unlock.IsChecked == true,
            Notifications = notifications.IsChecked == true,
            EnglishMode = english.IsChecked == true,
            GraphicsMode = graphics.SelectedIndex,
            AnimateHomeCharacter = animateHome.IsChecked == true,
            LocalPhotoPractice = current.LocalPhotoPractice,
            SeasonalEvents = current.SeasonalEvents,
            IncludeTrainingEvents = ((CheckBox)dialog.FindName("IncludeTrainingEvents")).IsChecked == true
        };

        var acquire = (Button)dialog.FindName("DownloadResources");
        var cancel = (Button)dialog.FindName("CancelDownload");
        var apk = (Button)dialog.FindName("ImportApk");
        var folder = (Button)dialog.FindName("ImportFolder");
        var backup = (Button)dialog.FindName("ImportBackup");
        var retry = (Button)dialog.FindName("RetryLaunch");
        var saveSettings = (Button)dialog.FindName("SaveSettings");
        retry.Visibility = canRetryLaunch ? Visibility.Visible : Visibility.Collapsed;
        tabs.SelectionChanged += (sender, args) =>
        {
            if (args.Source != tabs) return;
            retry.IsDefault = tabs.SelectedIndex == 1 && retry.Visibility == Visibility.Visible;
            saveSettings.IsDefault = !retry.IsDefault;
        };
        Action<string> announceResource = message =>
        {
            resourceStatus.Text = message;
            var peer = UIElementAutomationPeer.FromElement(resourceStatus) ??
                UIElementAutomationPeer.CreatePeerForElement(resourceStatus);
            if (peer != null) peer.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        };
        bool downloading = false;
        bool cancelRequested = false;
        Action stop = () =>
        {
            if (!downloading || cancelRequested) return;
            try
            {
                cancelDownload();
                cancelRequested = true;
                cancel.IsEnabled = false;
                resourceProgress.Visibility = Visibility.Collapsed;
                announceResource("Canceling download…");
            }
            catch (Exception failure) { announceResource(failure.Message); }
        };
        cancel.Click += (sender, args) => stop();
        dialog.Closing += (sender, args) => stop();
        Func<string, string, Task> prepare = async (option, value) =>
        {
            downloading = option == "-ResourceBaseUrl";
            cancelRequested = false;
            acquire.IsEnabled = apk.IsEnabled = folder.IsEnabled = backup.IsEnabled = retry.IsEnabled = false;
            if (downloading)
            {
                acquire.Visibility = Visibility.Collapsed;
                cancel.Visibility = Visibility.Visible;
                saveSettings.IsEnabled = false;
            }
            announceResource(downloading ? "Downloading game files…" : "Verifying and importing game files…");
            string activePackage = null;
            Action<ResourceTransfer> report = transfer =>
            {
                if (!dialog.IsVisible || cancelRequested) return;
                if (transfer == null)
                {
                    activePackage = null;
                    resourceProgress.Visibility = Visibility.Collapsed;
                    announceResource("Preparing game files…");
                    return;
                }
                resourceProgress.Value = transfer.Percent;
                resourceProgress.Visibility = Visibility.Visible;
                if (activePackage != transfer.Package)
                    announceResource(transfer.Status);
                else
                    resourceStatus.Text = transfer.Status;
                activePackage = transfer.Package;
            };
            try { announceResource(await resourcesAction(option, value, report)); }
            catch (Exception failure) { announceResource(failure.Message); }
            finally
            {
                downloading = false;
                resourceProgress.Visibility = Visibility.Collapsed;
                acquire.Visibility = Visibility.Visible;
                cancel.Visibility = Visibility.Collapsed;
                cancel.IsEnabled = saveSettings.IsEnabled = true;
                acquire.IsEnabled = apk.IsEnabled = folder.IsEnabled = backup.IsEnabled = retry.IsEnabled = true;
            }
        };
        acquire.Click += async (sender, args) =>
        {
            try
            {
                var draft = readDraft();
                draft.ValidateResourceUrl();
                await prepare("-ResourceBaseUrl", draft.ResourceBaseUrl);
            }
            catch (Exception failure) { announceResource(failure.Message); }
        };
        apk.Click += async (sender, args) =>
        {
            var picker = new OpenFileDialog { Filter = "Android package (*.apk)|*.apk", CheckFileExists = true };
            if (picker.ShowDialog(dialog) == true)
                await prepare("-ResourceApk", picker.FileName);
        };
        Func<string, string, Task> chooseFolder = async (option, title) =>
        {
            try
            {
                var path = FolderPicker.Choose(dialog, title);
                if (path != null)
                    await prepare(option, path);
            }
            catch (Exception failure) { announceResource(failure.Message); }
        };
        folder.Click += async (sender, args) =>
            await chooseFolder("-ResourceFolder", "Choose the game files folder");
        backup.Click += (sender, args) =>
        {
            var menu = new ContextMenu { PlacementTarget = backup };
            var archive = new MenuItem { Header = "Android backup (.ab)…" };
            archive.Click += async (selected, eventArgs) =>
            {
                var picker = new OpenFileDialog { Filter = "Android backup (*.ab)|*.ab", CheckFileExists = true };
                if (picker.ShowDialog(dialog) == true)
                    await prepare("-ImportGameBackup", picker.FileName);
            };
            var menuAssets = new MenuItem { Header = "Menu files folder…" };
            menuAssets.Click += async (selected, eventArgs) =>
                await chooseFolder("-ImportMenuAssets", "Choose the menu files folder");
            menu.Items.Add(archive);
            menu.Items.Add(menuAssets);
            menu.IsOpen = true;
        };
        ((Button)dialog.FindName("OpenData")).Click += (sender, args) =>
        {
            try { openData(); }
            catch (Exception failure) { announceResource(failure.Message); }
        };
        ((Button)dialog.FindName("BrowseArtwork")).Click += (sender, args) =>
        {
            var picker = new OpenFileDialog { Filter = "Images (*.png;*.jpg;*.jpeg)|*.png;*.jpg;*.jpeg", CheckFileExists = true };
            if (picker.ShowDialog(dialog) != true) return;
            try
            {
                preview.Source = ReadArtwork(picker.FileName);
                artwork.Text = picker.FileName;
                error.Text = "";
            }
            catch (Exception failure) { error.Text = failure.Message; }
        };
        ((Button)dialog.FindName("ResetArtwork")).Click += (sender, args) =>
        {
            artwork.Clear();
            if (string.IsNullOrEmpty(current.ArtworkPath) && cover != null) preview.Source = cover.ImageSource;
            else using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("Twilight.png"))
                preview.Source = ReadArtwork(stream, 900);
        };
        Action showLocale = () =>
        {
            if (serverLocale == "en")
                announce(english.IsChecked == true ? "Connected. Game language: English."
                    : "The server uses English. Turn on Play in English under Gameplay.");
            else if (serverLocale == "ja")
                announce(english.IsChecked == true ? "The server uses Japanese. Turn off Play in English under Gameplay."
                    : "Connected. Game language: Japanese.");
        };
        english.Checked += (sender, args) => showLocale();
        english.Unchecked += (sender, args) => showLocale();
        check.Click += async (sender, args) =>
        {
            var draft = readDraft();
            resetCheck();
            try
            {
                draft.ValidateRemote();
            }
            catch (Exception failure)
            {
                announce(failure.Message);
                return;
            }
            int revision = remoteRevision;
            check.IsEnabled = false;
            announce("Testing connection…");
            try
            {
                var locale = await checkRemote(draft);
                if (dialog.IsVisible && remoteRevision == revision)
                {
                    serverLocale = locale;
                    showLocale();
                }
            }
            catch (Exception failure)
            {
                if (dialog.IsVisible && remoteRevision == revision)
                {
                    announce(RemoteFailureMessage(failure, !string.IsNullOrEmpty(draft.RemoteCaPath)));
                    status.ToolTip = failure.Message;
                }
            }
            finally
            {
                check.IsEnabled = true;
            }
        };

        Action<bool> saveDraft = resume =>
        {
            var draft = readDraft();
            try
            {
                if (draft.UseRemoteServer)
                    draft.ValidateRemote();
                draft.ValidateResourceUrl();
                save(draft, resume);
                if (initialStudio != (theme.SelectedIndex == 1))
                    DesktopTheme.SetStudio(theme.SelectedIndex == 1);
                dialog.Close();
            }
            catch (Exception failure)
            {
                error.Text = failure.Message;
            }
        };
        saveSettings.Click += (sender, args) => saveDraft(false);
        retry.Click += (sender, args) => saveDraft(true);

        if (canRetryLaunch && tab == 1)
        {
            ShowRecovery(dialog, resourceMessage);
            dialog.ContentRendered += delegate { resources.Focus(); resources.SelectAll(); };
        }
        return dialog;
    }

    internal static void ShowRecovery(Window dialog, string message)
    {
        ((TabControl)dialog.FindName("SettingsTabs")).SelectedIndex = 1;
        ((TextBlock)dialog.FindName("ResourceStatus")).Text = message;
        var retry = (Button)dialog.FindName("RetryLaunch");
        retry.Visibility = Visibility.Visible;
        retry.Content = "_Download and retry";
        retry.IsDefault = true;
        ((Button)dialog.FindName("SaveSettings")).IsDefault = false;
        var resources = (TextBox)dialog.FindName("ResourceBaseUrl");
        resources.Focus();
        resources.SelectAll();
    }
}
