using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Microsoft.Win32;

[assembly: AssemblyTitle("To Love Ru")]
[assembly: AssemblyProduct("To Love Ru")]

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        bool verify = args.Length > 0 && args[0] == "-CheckClientPackage";
        try
        {
            if (ClientUpdates.TryForward(args)) return;
            if (ClientUpdates.Enabled) Environment.SetEnvironmentVariable("PYTHONDONTWRITEBYTECODE", "1");
            Display.Initialize();
            ShopRuntime.Register();
            var app = new Application();
            using (var selectors = Assembly.GetExecutingAssembly().GetManifestResourceStream("Selectors.xaml"))
                app.Resources.MergedDictionaries.Add((ResourceDictionary)XamlReader.Load(selectors));
            DesktopTheme.Initialize(app);
            using (var xaml = Assembly.GetExecutingAssembly().GetManifestResourceStream("Launcher.xaml"))
            {
                var window = (Window)XamlReader.Load(xaml);
                app.Resources.MergedDictionaries.Add(window.Resources);
                if (verify)
                {
                    if (args.Length > 1 && args[1] != ClientUpdates.CurrentVersion)
                        throw new InvalidDataException("Unexpected client version.");
                    LauncherSettings.Defaults();
                    ClientUpdates.Ready();
                    return;
                }
                new Launcher(window, args);
                ClientUpdates.Ready();
                app.Run(window);
            }
        }
        catch (Exception error)
        {
            Environment.ExitCode = 1;
            if (!verify && !ClientUpdates.IsForwarded)
                MessageBox.Show(error.Message, "To Love Ru", MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }
}

internal sealed class ResourceTransfer
{
    public readonly string Package;
    public readonly string Label;
    public readonly int Percent;
    public string Status { get { return Label + " · " + Percent.ToString(CultureInfo.CurrentCulture) + "%"; } }

    private ResourceTransfer(string package, string label, int percent)
    {
        Package = package;
        Label = label;
        Percent = percent;
    }

    public static ResourceTransfer Parse(string message)
    {
        var fields = message.Split('|');
        long bytes, total;
        if (fields.Length != 3 ||
            !long.TryParse(fields[1], NumberStyles.None, CultureInfo.InvariantCulture, out bytes) ||
            !long.TryParse(fields[2], NumberStyles.None, CultureInfo.InvariantCulture, out total) ||
            total <= 0 || bytes > total)
            return null;
        string label;
        switch (fields[0])
        {
            case "stock": label = "Downloading the original APK"; break;
            case "revival": label = "Downloading Revival v014"; break;
            case "english": label = "Installing English game files"; break;
            case "assets": label = "Installing online game files"; break;
            default: return null;
        }
        return new ResourceTransfer(fields[0], label, (int)(100 * (bytes / (double)total)));
    }
}

internal sealed class Launcher
{
    private const string ResourceImportRequired = "RESOURCE_IMPORT_REQUIRED";
    private const string ResourceDownloadCancelled = "GRAVURE_RESOURCE_CANCELLED";
    private const string GameExited = "GRAVURE_GAME_EXITED";
    private const string UnexpectedGameExit = "The game closed unexpectedly.";
    private const string ResourceFallback = "Set a download URL or import a local copy to continue.";
    private const string ResourcesPending = "Files install on first launch";
    private const string LooseResourcesImported = "Game files imported";
    private const string PackageName = "jp.furyu.tologra";
    private static readonly Encoding Utf8 = new UTF8Encoding(false);
    private static readonly string PowerShell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
    private readonly string project = ClientUpdates.Installation;
    private readonly string code = ClientUpdates.CodeDirectory;
    private DateTime nextUpdateCheck = DateTime.MinValue;
    private Task<ClientUpdates.CheckResult> updateCheck;
    private string readyVersion;
    private readonly string[] restartArguments;
    private readonly Window window;
    private readonly DispatcherTimer timer;
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private readonly Queue<string> activity = new Queue<string>();
    private readonly object logLock = new object();
    private readonly Client offline;
    private readonly Client online;
    private readonly Client[] clients;
    private readonly string requestedState;
    private readonly string sdk;
    private readonly int? expectedLocalPort;
    private readonly bool playOfflineOnOpen;
    private readonly bool directLaunch;
    private readonly bool autoSelectSession;
    private string state;
    private string session;
    private FileStream stateLock;
    private string settingsPath;
    private LauncherSettings settings = new LauncherSettings();
    private Job dataJob;
    private TaskCompletionSource<string> dataCompletion;
    private LocalServer localServer;
    private SocialHub social;
    private readonly Stopwatch offlinePlayTime = new Stopwatch();
    private string playTimePath;
    private long previousPlayTime, savedPlayTime;
    private int sessionLayout = -1;
    private string socialRuntime;
    private bool socialPublicReady;
    private Window settingsWindow;
    private bool offerResourceImport;
    private bool keepLauncherOpen;
    private bool quitAfterGameError;
    private bool closing;
    private bool canClose;
    private bool initialized;
    private string recoveryStatus = "Game files not installed";
    private BitmapSource defaultGameIcon;
    private BitmapSource gameArtwork;
    private BitmapSource gameScene;
    private BitmapSource launcherArtwork;
    private bool customCover, localAccount;
    private readonly MenuItem onlineProfileChoice, offlineProfileChoice;

    private enum ClientLaunchPhase
    {
        Preparing,
        PreparingLanguage,
        PreparingAndroid,
        StartingAndroid,
        Reconnecting,
        InstallingApp,
        LoadingResources,
        OpeningApp
    }

    private sealed class Job
    {
        private const string TransferProgress = "GRAVURE_RESOURCE_PROGRESS=";
        private const string TransferDone = "GRAVURE_RESOURCE_DONE=";
        private const string ResourceRequired = "GRAVURE_RESOURCE_REQUIRED=";
        public Process Process;
        public string Ready;
        public string Stop;
        public Action<ResourceTransfer> ReportTransfer;
        public ResourceTransfer ReportedTransfer;
        private int clientLaunchPhase;
        private int clientErrorOutputEnded;
        private string clientLaunchFailure;
        private string resourceError;
        private string requiredPackage;
        private ResourceTransfer transfer;
        public volatile bool ProgressDeferred;

        public bool ClientErrorOutputEnded { get { return Volatile.Read(ref clientErrorOutputEnded) != 0; } }
        public string ClientLaunchFailure { get { return Volatile.Read(ref clientLaunchFailure); } }
        public string ResourceError { get { return Volatile.Read(ref resourceError); } }
        public string RequiredPackage { get { return Volatile.Read(ref requiredPackage); } }
        public ResourceTransfer Transfer { get { return Volatile.Read(ref transfer); } }
        public bool ErrorOutputSettled { get { return ClientErrorOutputEnded ||
            DateTime.UtcNow >= Process.ExitTime.ToUniversalTime().AddSeconds(2); } }

        public void ObserveClientError(string line)
        {
            if (line == null)
                Volatile.Write(ref clientErrorOutputEnded, 1);
            else if (line.StartsWith(TransferProgress, StringComparison.Ordinal))
            {
                var progress = ResourceTransfer.Parse(line.Substring(TransferProgress.Length));
                if (progress != null)
                    Volatile.Write(ref transfer, progress);
            }
            else if (line.StartsWith(TransferDone, StringComparison.Ordinal))
            {
                var current = Transfer;
                if (current != null && current.Package == line.Substring(TransferDone.Length))
                    Volatile.Write(ref transfer, null);
            }
            else if (line.StartsWith(ResourceRequired, StringComparison.Ordinal))
                Volatile.Write(ref requiredPackage, line.Substring(ResourceRequired.Length));
            else if (line.Contains("GRAVURE_LAUNCHER_UPDATE="))
                Volatile.Write(ref clientLaunchFailure, line);
            else if (line.Contains("CERTIFICATE_VERIFY_FAILED"))
                Volatile.Write(ref clientLaunchFailure, "certificate");
            else if (line.Contains(ResourceImportRequired))
                Volatile.Write(ref clientLaunchFailure, ResourceImportRequired);
            else if (line == ResourceDownloadCancelled)
                Volatile.Write(ref clientLaunchFailure, ResourceDownloadCancelled);
            else if (line.StartsWith("Could not prepare the game files.", StringComparison.Ordinal))
                Volatile.Write(ref resourceError, line);
            else if (line == "GRAVURE_ANDROID_START=acceleration" || line == "GRAVURE_ANDROID_START=exited" || line == GameExited)
                Volatile.Write(ref clientLaunchFailure, line);
        }

        public string ClientLaunchStatus
        {
            get
            {
                switch ((ClientLaunchPhase)Volatile.Read(ref clientLaunchPhase))
                {
                    case ClientLaunchPhase.PreparingLanguage: return "Preparing English game files…";
                    case ClientLaunchPhase.PreparingAndroid: return "Preparing Android…";
                    case ClientLaunchPhase.StartingAndroid: return "Starting Android…";
                    case ClientLaunchPhase.Reconnecting: return "Reconnecting to Android…";
                    case ClientLaunchPhase.InstallingApp: return "Installing the game…";
                    case ClientLaunchPhase.LoadingResources: return "Loading game files…";
                    case ClientLaunchPhase.OpeningApp: return "Opening the game…";
                    default: return "Getting the game ready…";
                }
            }
        }

        public void ObserveClientOutput(string line)
        {
            if (line == null)
                return;

            if (line.StartsWith("Offline progress deferred.", StringComparison.Ordinal))
                ProgressDeferred = true;
            ClientLaunchPhase phase;
            if (line.StartsWith("Starting: Intent", StringComparison.Ordinal)
                && line.IndexOf("cmp=" + PackageName + "/", StringComparison.Ordinal) >= 0)
                phase = ClientLaunchPhase.OpeningApp;
            else if (line.StartsWith("Imported app asset ", StringComparison.Ordinal)
                || line.StartsWith("Updated app asset ", StringComparison.Ordinal))
                phase = ClientLaunchPhase.LoadingResources;
            else if (line == "Performing Push Install" || line == "Performing Streamed Install"
                || line == "Performing Incremental Install")
                phase = ClientLaunchPhase.InstallingApp;
            else if (line.StartsWith("Waiting for the isolated AVD at ", StringComparison.Ordinal))
                phase = ClientLaunchPhase.StartingAndroid;
            else if (line.StartsWith("Waiting for Android to reconnect", StringComparison.Ordinal))
                phase = ClientLaunchPhase.Reconnecting;
            else if (line.StartsWith("Preparing English catalog", StringComparison.Ordinal))
                phase = ClientLaunchPhase.PreparingLanguage;
            else if (line.StartsWith("Reused the verified offline", StringComparison.Ordinal)
                || line.StartsWith("Downloading the official Android", StringComparison.Ordinal))
                phase = ClientLaunchPhase.PreparingAndroid;
            else
                return;

            int next = (int)phase;
            for (int current = Volatile.Read(ref clientLaunchPhase); current < next;
                current = Volatile.Read(ref clientLaunchPhase))
            {
                if (Interlocked.CompareExchange(ref clientLaunchPhase, next, current) == current)
                    break;
            }
        }
    }

    private sealed class Client
    {
        public string Name;
        public string Key;
        public int Port;
        public bool IsOffline;
        public string ResourceRecoveryMessage;
        public bool StopRequested;
        public Job Start;
        public Job OwnerWatch;
        public Job Stop;
        public DateTime? StopDeadline;
        public bool Owned;
        public Uri RemoteEndpoint;
        public string RemoteCaPath;
        public LocalServer LocalServer;
        public GameWindow View;
        public Job Bridge;
        public DateTime BridgeDeadline;
        public DateTime? DisconnectedAt;
        public bool HadGameFrame;
        public Task ViewConnection;
        public string Status = "Closed";
    }

    private sealed class LocalServer
    {
        public int Port;
        public string CertificateDirectory;
        public string CertificateFingerprint;
        public bool English;
        public Uri RelayEndpoint;
    }

    public Launcher(Window window, string[] args)
    {
        this.window = window;
        Display.Fit(window);
        window.SizeChanged += delegate { LayoutHome(); };
        DesktopTheme.Changed += LayoutHome;
        LayoutHome();
        var options = ParseOptions(args);
        // A restart is a return to Home, even if a shortcut started a game.
        restartArguments = options.Where(pair => !string.IsNullOrEmpty(pair.Value))
            .SelectMany(pair => new[] { pair.Key, pair.Value }).ToArray();
        options.TryGetValue("-StateRoot", out requestedState);
        options.TryGetValue("-SdkRoot", out sdk);
        playOfflineOnOpen = options.ContainsKey("-PlayOffline");
        autoSelectSession = !options.ContainsKey("-Play") && !playOfflineOnOpen &&
            string.Equals(Path.GetFileNameWithoutExtension(Assembly.GetExecutingAssembly().Location),
                "Jugar To Love Ru", StringComparison.OrdinalIgnoreCase);
        directLaunch = options.ContainsKey("-Play") || playOfflineOnOpen || autoSelectSession;
        if (options.ContainsKey("-HostPort"))
            expectedLocalPort = ReadPort(options, "-HostPort", 18443, 1, 65535);
        offline = new Client { Name = "Offline", Key = "offline", IsOffline = true,
            Port = ReadPort(options, "-OfflineEmulatorPort", 5566, 5554, 5682) };
        online = new Client { Name = "Online", Key = "online",
            Port = ReadPort(options, "-EmulatorPort", 5562, 5554, 5682) };
        clients = new[] { online, offline };
        if (clients.Select(client => client.Port).Distinct().Count() != clients.Length
            || clients.Any(client => client.Port% 2 != 0))
            throw new ArgumentException("Choose a different even-numbered port for each game session.");

        Text("VersionNumber", "v" + ClientUpdates.CurrentVersion);
        Button("ClientVersion").Click += delegate { Act(() => LauncherSettings.ShowReleaseNotes(window)); };
        Button("ClientUpdate").Click += async delegate { await ApplyClientUpdate(); };
        Button("HomeOpen").Click += delegate { Find<ScrollViewer>("HomeScroll").ScrollToHome(); };
        Button("OfflineStart").Click += (sender, eventArgs) => Act(() => Play(offline));
        Button("OnlineStart").Click += (sender, eventArgs) => Act(() => Play(online));
        Button("OfflineStop").Click += (sender, eventArgs) => Act(() => CloseClient(offline));
        Button("OnlineStop").Click += (sender, eventArgs) => Act(() => CloseClient(online));
        var profiles = (ContextMenu)window.FindResource("ClubProfiles");
        onlineProfileChoice = (MenuItem)profiles.Items[0];
        offlineProfileChoice = (MenuItem)profiles.Items[1];
        onlineProfileChoice.Click += delegate { SelectClubProfile(false); };
        offlineProfileChoice.Click += delegate { SelectClubProfile(true); };
        profiles.Opened += delegate { UpdateAccount(initialized && !closing && !transferringSave, ClientBusy(offline)); };
        foreach (string name in new[] { "ClubOpen", "ClubAvatar", "ClubBrowse" })
        {
            var link = Button(name);
            link.ContextMenu = profiles;
            ContextMenuService.SetShowOnDisabled(link, true);
            link.Click += delegate { Act(() => OpenClub(window, OfflineClubSelected)); };
        }
        Button("ClubShop").Click += (sender, eventArgs) => Act(() => OpenClub(window, false, true));
        Button("SettingsOpen").Click += (sender, eventArgs) => Act(() => EditSettings());
        Button("FilesOpen").Click += (sender, eventArgs) => Act(() => EditSettings(false, 1));
        Button("ProfileOpen").Click += (sender, eventArgs) => Act(() => EditOffline((Window)offline.View ?? window));
        Button("ChangeScene").Click += (sender, eventArgs) => Act(() =>
        {
            bool river = settings.ShowRiver;
            settings.ShowRiver = !river && !settings.ShowSchool;
            settings.ShowSchool = river && gameScene != null;
            LoadLauncherImages();
            settings.Write(settingsPath, json);
        });
        Button("AdminOpen").Click += (sender, eventArgs) => Act(() =>
        {
            if (social == null || !social.IsAdmin) return;
            if (!localAccount) { social.OpenManagement(); return; }
            string admin = Path.Combine(project, "To Love Ru Admin.exe");
            if (!File.Exists(admin)) throw new FileNotFoundException("To Love Ru Admin.exe is missing.");
            Process.Start(new ProcessStartInfo(admin, "-StateRoot " + Quote(state)) { WorkingDirectory = project, UseShellExecute = false });
        });
        Button("GameplayOpen").Click += (sender, eventArgs) => Act(() => EditSettings(false, 2));
        Button("SocialOpen").Click += (sender, eventArgs) => Act(() =>
        {
            if (social != null) OpenClub(window, false, messages: true);
            else EditSettings();
        });
        Button("LogFolder").Click += (sender, eventArgs) => Act(() => OpenDirectory(session));
        Find<ComboBox>("LogChoice").SelectionChanged += (sender, eventArgs) => RefreshLog();
        LoadLauncherImages();

        timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(600) };
        timer.Tick += (sender, eventArgs) => Act(Update);
        window.Loaded += async (sender, eventArgs) => await Initialize();
        window.Closing += (sender, eventArgs) =>
        {
            if (transferringSave) { eventArgs.Cancel = true; Say("Wait for the save transfer to finish."); return; }
            if (canClose || session == null)
                return;
            eventArgs.Cancel = true;
            closing = true;
            Act(CancelResourceDownload);
            foreach (var client in clients)
                CloseClient(client);
            UpdateControls();
        };
        window.Closed += (sender, eventArgs) =>
        {
            if (settingsWindow != null) settingsWindow.Close();
            if (social != null) social.Dispose();
            DesktopTheme.Changed -= LayoutHome;
            SaveTime(true);
            if (stateLock != null)
                stateLock.Dispose();
        };
        UpdateControls();
    }

    private static bool StartOffline(bool forceOffline, bool automatic, bool remoteSelected, bool localAvailable)
    {
        return forceOffline || (automatic && !remoteSelected && !localAvailable);
    }

    private async Task Initialize()
    {
        try
        {
            var arguments = new List<string> { "-ResolveStateRoot" };
            if (!string.IsNullOrWhiteSpace(requestedState))
                arguments.AddRange(new[] { "-StateRoot", requestedState });
            state = (await Task.Run(() => Capture(StartInfo(PowerShell, RunnerArguments(arguments)), 12000))).Trim();
            if (!Path.IsPathRooted(state))
                throw new IOException("Could not find the game's data folder.");
            ItemIcons.Configure(state);
            var controller = Directory.CreateDirectory(Path.Combine(state, "controller")).FullName;
            offlineIdentity = ClubPortrait.Load(controller);
            try
            {
                stateLock = new FileStream(Path.Combine(controller, "launcher.lock"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
            }
            catch (IOException error)
            {
                throw new IOException("Close the other launcher and try again. The game data folder is locked.", error);
            }
            session = Path.Combine(controller, Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(session);
            settingsPath = Path.Combine(controller, "settings.json");
            playTimePath = Path.Combine(controller, "offline-playtime");
            try
            {
                if (File.Exists(playTimePath))
                    long.TryParse(File.ReadAllText(playTimePath), NumberStyles.None, CultureInfo.InvariantCulture, out previousPlayTime);
            }
            catch (IOException error) { Trace.WriteLine(error); }
            catch (UnauthorizedAccessException error) { Trace.WriteLine(error); }
            DesktopTheme.OfflinePlaySeconds = savedPlayTime = previousPlayTime;
            initialized = true;
            try
            {
                settings = LauncherSettings.Read(settingsPath, json);
                Say(ClientUpdates.RolledBack
                    ? "The latest update could not start. Using version " + ClientUpdates.CurrentVersion + "."
                    : "Ready to play.");
            }
            catch (Exception error)
            {
                Trace.WriteLine(error);
                Say("Could not load preferences. Open Settings to save them again.");
            }
            LoadLauncherImages();
            ReadRecovery();
            localServer = ReadLocalServer(ListeningEndpoints());
            UpdateControls();
            timer.Start();
            if (directLaunch)
                Act(() =>
                {
                    if (StartOffline(playOfflineOnOpen, autoSelectSession, settings.UseRemoteServer, localServer != null))
                        StartClient(offline);
                    else
                        OpenPreferredOnline(online);
                    window.Hide();
                });
        }
        catch (Exception error)
        {
            ShowError(error);
        }
    }

    private void EditSettings(bool showResources = false, int tab = 0)
    {
        if (closing || transferringSave) return;
        var recoveryMessages = clients.Select(client => client.ResourceRecoveryMessage)
            .Where(message => message != null).Distinct().ToArray();
        var recoveryMessage = recoveryMessages.Length == 1 ? recoveryMessages[0] : ResourceFallback;
        if (settingsWindow != null)
        {
            if (showResources) LauncherSettings.ShowRecovery(settingsWindow, recoveryMessage);
            else ((TabControl)settingsWindow.FindName("SettingsTabs")).SelectedIndex = tab;
            if (settingsWindow.WindowState == WindowState.Minimized) settingsWindow.WindowState = WindowState.Normal;
            settingsWindow.Activate();
            return;
        }
        bool retryLaunch = false;
        var editor = LauncherSettings.CreateEditor(window, settings, (draft, retry) =>
        {
            if (closing) throw new InvalidOperationException("The launcher is closing.");
            draft.Write(settingsPath, json);
            settings = draft;
            retryLaunch = retry;
            LoadLauncherImages();
        }, CheckRemoteServer, CheckUpdates, PrepareResources, CancelResourceDownload, () =>
            OpenDirectory(Directory.CreateDirectory(Path.Combine(state, "data")).FullName),
            showResources ? 1 : tab, showResources ? recoveryMessage : ResourceStatusMessage(),
            recoveryMessages.Length != 0);
        editor.Closed += delegate
        {
            settingsWindow = null;
            if (!retryLaunch || closing) return;
            foreach (var client in clients.Where(pending => pending.ResourceRecoveryMessage != null))
                Act(() =>
                {
                    if (client.IsOffline)
                        StartClient(client);
                    else
                        OpenPreferredOnline(client);
                });
            if (directLaunch && clients.Any(client => client.View != null))
            {
                keepLauncherOpen = false;
                window.Hide();
            }
        };
        settingsWindow = editor;
        try { editor.Show(); }
        catch { settingsWindow = null; throw; }
    }

    private void LoadLauncherImages()
    {
        var assembly = Assembly.GetExecutingAssembly();
        if (defaultGameIcon == null)
            using (var logo = assembly.GetManifestResourceStream("ToLoveRu.png"))
                if (logo != null)
                    defaultGameIcon = LauncherSettings.ReadArtwork(logo, 64);

        var title = Find<Image>("GameLogo");
        if (title.Source == null)
            using (var stream = assembly.GetManifestResourceStream("GravureChanceLogo.png"))
                title.Source = LauncherSettings.ReadArtwork(stream, 955);

        customCover = false;
        if (!string.IsNullOrEmpty(settings.ArtworkPath))
        {
            try
            {
                launcherArtwork = LauncherSettings.ReadArtwork(settings.ArtworkPath);
                customCover = true;
            }
            catch (Exception failure) { Trace.WriteLine(failure); }
        }
        if (!customCover)
            using (var image = assembly.GetManifestResourceStream(settings.ShowRiver ? "Meguro.jpg" : "Twilight.png"))
                if (image != null)
                    launcherArtwork = LauncherSettings.ReadArtwork(image, settings.ShowRiver ? 1280 : 1984);
        UpdateGameArtwork();
    }

    private void LayoutHome()
    {
        double width = window.ActualWidth > 0 ? window.ActualWidth : window.Width;
        double height = window.ActualHeight > 0 ? window.ActualHeight : window.Height;
        bool compact = height < 625 || width < 800;
        Find<StackPanel>("CoverControls").Margin = compact ? new Thickness(18, 8, 8, 0) : new Thickness(42, 16, 8, 0);
        Find<StackPanel>("PlayActions").Margin = new Thickness(0, compact ? 8 : 14, 0, 0);
        Find<Border>("PlayerBar").Padding = new Thickness(4, compact ? 8 : 20, 4, compact ? 8 : 20);
        if (clients != null)
        {
            sessionLayout = -1;
            LayoutSessions(clients.Count(ClientBusy));
            foreach (var client in clients) UpdateSession(client, ClientBusy(client));
        }
        Find<Viewbox>("GameTitle").Width = height < 545 ? 158 : compact ? 280 : 400;
        Find<TextBlock>("SocialLabel").Visibility = width < 780 ? Visibility.Collapsed : Visibility.Visible;
        var detail = Find<TextBlock>("SocialDetail");
        detail.TextWrapping = width < 630 ? TextWrapping.Wrap : TextWrapping.NoWrap;
        detail.FontSize = width < 630 ? 12 : 13;
        Find<TextBlock>("RecoveryStatus").Visibility = width < 690 ? Visibility.Collapsed : Visibility.Visible;
    }

    private void UpdateSession(Client client, bool busy)
    {
        string mode = client.Name;
        bool active = client.HadGameFrame && client.View != null && !client.StopRequested;
        bool starting = busy && !active && client.View != null;
        string label = client.IsOffline ? "off_line" : "_online";
        Find<AccessText>(mode + "Caption").Text = active ? "Resume " + label : starting ? "Starting " + label + "…" : "Play " + label;
        Find<Border>(mode + "Session").Visibility = busy ? Visibility.Visible : Visibility.Collapsed;
        if (!busy) return;
        var tone = DesktopTheme.Brush(active ? "UiOk" : "UiCoin");
        Find<Border>(mode + "Tile").Background = DesktopTheme.Brush(active ? "UiOkFill" : "UiCoinFill");
        Find<TextBlock>(mode + "Glyph").Foreground = Find<TextBlock>(mode + "Status").Foreground = tone;
        Find<System.Windows.Shapes.Ellipse>(mode + "Dot").Fill = tone;
    }

    private void LayoutSessions(int count)
    {
        double width = window.ActualWidth > 0 ? window.ActualWidth : window.Width;
        double height = window.ActualHeight > 0 ? window.ActualHeight : window.Height;
        bool rows = DesktopTheme.IsStudio || width < 876 || height < 630;
        int layout = count + (rows ? 3 : 0);
        if (layout == sessionLayout) return;
        sessionLayout = layout;
        Find<Grid>("SessionList").Visibility = count > 0 ? Visibility.Visible : Visibility.Collapsed;
        foreach (var client in clients)
        {
            string mode = client.Name;
            bool second = client.IsOffline && count > 1;
            var panel = Find<Border>(mode + "Session");
            Grid.SetRow(panel, rows && second ? 1 : 0);
            Grid.SetColumn(panel, !rows && second ? 2 : 0);
            Grid.SetColumnSpan(panel, rows || count == 1 ? 3 : 1);
            panel.Margin = rows || count < 2 ? new Thickness(0)
                : second ? new Thickness(7, 0, 0, 0) : new Thickness(0, 0, 7, 0);
            panel.Height = rows ? 54 : 92;
            double inset = width < 650 ? 10 : rows ? 14 : 20;
            panel.Padding = new Thickness(inset, 0, inset, 0);
            panel.CornerRadius = rows && count > 1 ? second ? new CornerRadius(0,0,4,4) : new CornerRadius(4,4,0,0)
                : (CornerRadius)window.FindResource("UiRadius");
            panel.BorderThickness = rows && second ? new Thickness(1,0,1,1) : new Thickness(1);
            var heading = Find<TextBlock>(mode + "Heading");
            heading.FontSize = width < 650 ? 13 : rows ? 14 : 16;
            DockPanel.SetDock(heading, rows ? Dock.Left : Dock.Top);
            heading.Margin = rows ? new Thickness(0,0,14,0) : new Thickness(0,0,0,5);
            heading.Width = rows && width >= 740 ? 140 : double.NaN;
            var tile = Find<Border>(mode + "Tile");
            tile.Margin = new Thickness(0, 0, width < 650 ? 9 : 14, 0);
            tile.Width = tile.Height = rows ? 34 : 44;
            Find<TextBlock>(mode + "Glyph").FontSize = rows ? 17 : 21;
        }
    }

    private void UpdateGameArtwork()
    {
        var icon = gameArtwork ?? defaultGameIcon;
        bool showScene = settings.ShowSchool && gameScene != null && !customCover;
        window.Icon = icon;
        var hero = Find<ImageBrush>("HeroArtwork");
        hero.ImageSource = showScene ? gameScene : launcherArtwork;
        hero.Viewbox = showScene ? new Rect(0, 0.1, 1, 0.74) : new Rect(0, 0, 1, 1);
        Button("ChangeScene").Visibility = !customCover
            ? Visibility.Visible : Visibility.Collapsed;
    }

    private DateTime? restartOfflineBy;

    private OfflineProfile offlineEditor;
    private ClubPortrait offlineIdentity;
    private bool writingOffline;
    private bool transferringSave;

    private async Task<string> TransferOfflineSave(bool import, string path, IProgress<string> progress)
    {
        if (ClientBusy(offline) || restartOfflineBy.HasValue || closing || dataJob != null || writingOffline)
            throw new InvalidOperationException("Close offline play and wait for pending changes before transferring a save.");
        if (offlineClub != null || library.IsOpen || settingsWindow != null)
            throw new InvalidOperationException("Close the offline Club, Advanced, story, 3D and settings windows before transferring a save.");
        transferringSave = writingOffline = true;
        try
        {
            UpdateControls();
            string result = await Task.Run(() => OfflineSave.Transfer(state, import, path, progress));
            if (import)
            {
                offlinePlayTime.Reset();
                previousPlayTime = 0;
                if (File.Exists(playTimePath))
                    long.TryParse(File.ReadAllText(playTimePath), NumberStyles.None, CultureInfo.InvariantCulture, out previousPlayTime);
                DesktopTheme.OfflinePlaySeconds = savedPlayTime = previousPlayTime;
                offlineIdentity = ClubPortrait.Load(Path.GetDirectoryName(settingsPath));
                settings = LauncherSettings.Read(settingsPath, json);
                badgeTime = DateTime.MinValue;
                offlineLabel = null;
                offlineLevel = 0;
                offlineLeader = 1;
                ReadOfflineBadge();
                UpdateEditorPortrait();
            }
            return result;
        }
        finally
        {
            transferringSave = writingOffline = false;
            UpdateControls();
        }
    }

    private void EditOffline(Window owner)
    {
        var view = owner as GameWindow;
        if (closing || restartOfflineBy.HasValue || (view != null && (offline.View != view || !offline.HadGameFrame))) return;
        if (offlineEditor != null) { offlineEditor.Activate(); return; }
        var editor = new OfflineProfile(owner, RunOfflineProfile) {
            TransferSave = TransferOfflineSave,
            OpenCollection = parent => OpenClub(owner, true),
            OpenLibrary = page => OpenClub(owner, true, section: page == "studio" ? "pickCharacter" : page)
        };
        editor.Closed += delegate
        {
            offlineEditor = null;
            if (editor.Restart && view != null && offline.View == view && !closing)
            {
                CloseClient(offline);
                restartOfflineBy = DateTime.UtcNow.AddSeconds(90);
            }
        };
        offlineEditor = editor;
        UpdateEditorPortrait();
        editor.Show();
    }

    private void UpdateEditorPortrait()
    {
        if (offlineEditor == null) return;
        var localName = offlineIdentity == null ? null : offlineIdentity.name;
        offlineEditor.SetIdentity(!string.IsNullOrWhiteSpace(localName) ? localName : offlineLabel,
            (offlineIdentity == null ? null : offlineIdentity.Image) ?? ItemIcons.Lookup(-1, offlineLeader)
            ?? (ImageSource)window.FindResource("DefaultPortrait"));
    }

    private string offlineLabel;
    private int offlineLevel;
    private int offlineLeader = 1;
    private DateTime badgeTime;
    private void ReadOfflineBadge()
    {
        if (state == null) return;
        try
        {
            var badge = new FileInfo(Path.Combine(state, @"offline-device\collection-badge.json"));
            if (!badge.Exists || badge.Length > 1024) { offlineLevel = 0; badgeTime = DateTime.MinValue; return; }
            if (badge.LastWriteTimeUtc == badgeTime) return;
            offlineLevel = 0;
            var data = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(badge.FullName, Utf8));
            if (data != null && data.ContainsKey("name") && data.ContainsKey("level") && data["name"] is string
                && data["level"] is int && (string)data["name"] != "")
            {
                offlineLevel = Math.Max(0, (int)data["level"]);
                offlineLabel = (string)data["name"] + (offlineLevel > 0 ? "  ·  Lv. " + offlineLevel : "");
            }
            object leader;
            offlineLeader = data != null && data.TryGetValue("leader", out leader) && leader is int &&
                (int)leader >= 1 && (int)leader <= 8 ? (int)leader : 1;
            badgeTime = badge.LastWriteTimeUtc;
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        catch (ArgumentException) { }
        catch (InvalidOperationException) { }
    }

    private ClubWindow onlineClub, offlineClub;
    private readonly ClubWindow.LibraryWindows library = new ClubWindow.LibraryWindows();
    private bool previousOfflineBusy;

    private void OpenClub(Window owner, bool local, bool shop = false, bool messages = false, int peer = 0, bool gallery = false, string section = null)
    {
        if (closing || transferringSave || settings == null) return;
        if (!local && (social == null || social.Account == null))
        {
            MessageBox.Show(owner, "Enter the online game once to link this launcher to your player account.",
                "Player Club", MessageBoxButton.OK, MessageBoxImage.Information);
            return;
        }
        bool separate = local && (section == "story" || section == "studio" || section == "advanced");
        var open = separate ? library.Find(section) : local ? offlineClub : onlineClub;
        if (open != null)
        {
            if (messages) open.ShowConversation(peer);
            else if (gallery) open.ShowGallery();
            else open.ShowSection(section ?? (shop ? "shop" : "profile"));
            return;
        }
        var club = new ClubWindow(owner, local ? null : social, RunOfflineProfile, shop, settings.BaseSuit, enabled =>
        {
            settings.BaseSuit = enabled;
            settings.Write(settingsPath, json);
        }, label => offlineLabel = label) { OpenMessages = messages, RequestedPeer = peer, OpenGallery = gallery,
            OfflineIdentity = local ? offlineIdentity : null, OpenSection = section,
            SceneAssets = new ClubScene(state, project),
            OfflinePhotoFolder = local ? Path.Combine(state, @"offline-device\collection-photos") : null };
        Action release = delegate
        {
            if (onlineClub == club) onlineClub = null;
            if (offlineClub == club) offlineClub = null;
        };
        club.Closed += release;
        if (local) club.Library = library;
        if (separate) club.ConfigureLibrary(section, 0, 0);
        else if (local) offlineClub = club;
        else onlineClub = club;
        try { club.Show(); }
        catch { release(); throw; }
    }

    private async Task<string> RunOfflineProfile(string action, string input)
    {
        if (transferringSave) throw new InvalidOperationException("Wait for the save transfer to finish.");
        if ((ClientBusy(offline) && (offline.View == null || !offline.HadGameFrame || offline.StopRequested)) || dataJob != null || closing)
            throw new InvalidOperationException("Close offline play and wait for game files to finish first.");
        bool reader = action == "library" || action == "storyEpisode" || action == "unlockStory";
        bool activities = action == "offlineActivities";
        bool write = action == "inventory" || action == "wallet" || action == "save" || action == "unlockStory" || activities;
        bool reward = false, configSaved = false;
        if (activities)
        {
            object verb;
            if (!json.Deserialize<Dictionary<string,object>>(input).TryGetValue("action", out verb))
                throw new InvalidOperationException("Choose an activity.");
            configSaved = Equals(verb, "save") || Equals(verb, "gift");
            reward = !Equals(verb, "list") && !Equals(verb, "save");
            write = reward || configSaved;
        }
        if (write && writingOffline) throw new InvalidOperationException("Wait for the current offline edit to finish.");
        if (action == "inventory" && ClientBusy(offline))
            throw new InvalidOperationException("Close offline play before changing your wardrobe.");
        var args = new List<string> { "-StateRoot", state, "-OfflineProfileAction", reader ? "collection" : activities ? "activities" : action };
        if (action == "library") args.Add("-CollectionLibrary");
        if (action == "collection" || reader)
        {
            if (input != null) args.AddRange(new[] {
                action == "storyEpisode" ? "-StoryEpisode" : action == "unlockStory" ? "-UnlockStory" : "-CollectionPhoto", input });
            input = null;
        }
        if ((action == "collection" || reader || action == "wallet" || activities) && offline.View != null && offline.HadGameFrame)
        {
            if (!string.IsNullOrWhiteSpace(sdk)) args.AddRange(new[] { "-SdkRoot", sdk });
            args.AddRange(new[] { "-LiveCollection", "-EmulatorPort", offline.Port.ToString() });
        }
        if (settings.EnglishMode) args.Add("-English");
        AddResourceArguments(args);
        if (write) writingOffline = true;
        try
        {
            string result = await Task.Run(() => Capture(StartInfo(PowerShell, RunnerArguments(args)), 180000, input));
            if ((action == "save" || configSaved) && offlineClub != null) offlineClub.RefreshOfflineSave();
            if ((action == "wallet" || action == "inventory" || reward) && offlineEditor != null &&
                json.Deserialize<Dictionary<string, object>>(result).ContainsKey("inventoryVersion"))
                offlineEditor.RefreshAfterClubEdit();
            return result;
        }
        catch (IOException error)
        {
            Trace.WriteLine(error);
            throw new IOException(error.Message.Contains(ResourceImportRequired) ? "Install Revival v014 in Game files first."
                : "Could not read the offline profile. Check Game files and close any other offline game.");
        }
        finally { if (write) writingOffline = false; }
    }

    private Task<string> PrepareResources(string option, string value, Action<ResourceTransfer> progress)
    {
        if (dataJob != null || clients.Any(client => client.Start != null))
            throw new InvalidOperationException("Wait for the current game files operation to finish.");
        var args = new List<string>();
        if (option != "-ImportGameBackup" && option != "-ImportMenuAssets")
            args.Add("-PrepareDataOnly");
        if (!string.IsNullOrWhiteSpace(value))
            args.AddRange(new[] { option, value });
        string stop = null;
        if (option == "-ResourceBaseUrl")
        {
            stop = Path.Combine(session, Guid.NewGuid().ToString("N") + ".stop");
            args.AddRange(new[] { "-StopFile", stop });
        }
        dataJob = StartJob("data", args.ToArray());
        dataJob.Stop = stop;
        dataJob.ReportTransfer = progress;
        dataCompletion = new TaskCompletionSource<string>();
        Say("Preparing game files…");
        return dataCompletion.Task;
    }

    private void CancelResourceDownload()
    {
        if (dataJob != null && dataJob.Stop != null && !dataJob.Process.HasExited && !File.Exists(dataJob.Stop))
            File.WriteAllText(dataJob.Stop, "");
    }

    // A user can paste the player address from Admin into Remote server.
    // Only the exact live companion may supply trust when no explicit CA is set.
    private static bool IsCompanion(LocalServer server, Uri endpoint, string ca)
    {
        if (server == null || endpoint == null || !string.IsNullOrEmpty(ca) ||
            endpoint.Scheme != "https" || server.Port != endpoint.Port) return false;
        return server.RelayEndpoint != null ? server.RelayEndpoint == endpoint
            : endpoint.IdnHost == "127.0.0.1" || endpoint.IdnHost == "localhost";
    }

    private async Task<string> CheckRemoteServer(LauncherSettings draft)
    {
        var options = new List<string> { "-StateRoot", state, "-CheckRemoteServer" };
        var endpoint = draft.RemoteEndpoint();
        var ca = draft.RemoteCaPath;
        var local = ReadLocalServer(ListeningEndpoints());
        if (IsCompanion(local, endpoint, ca))
        {
            endpoint = local.RelayEndpoint ?? new UriBuilder("https", "127.0.0.1", local.Port).Uri;
            ca = Path.Combine(local.CertificateDirectory, "ca.pem");
        }
        AddRemoteArguments(options, endpoint, ca);
        if (!string.IsNullOrEmpty(ca))
            options.AddRange(new[] { "-RemoteCaPath", ca });
        var info = StartInfo(PowerShell, RunnerArguments(options));
        info.EnvironmentVariables["GRAVURE_LAUNCHER_VERSION"] = ClientUpdates.CurrentVersion;
        var output = await Task.Run(() => Capture(info, 35000));
        var result = json.Deserialize<Dictionary<string, string>>(output);
        string locale;
        if (result == null || !result.TryGetValue("locale", out locale) || (locale != "en" && locale != "ja"))
            throw new InvalidDataException("The server did not report its game language.");
        return locale;
    }

    private void OpenPreferredOnline(Client client)
    {
        if (!CanStart(client) || dataJob != null)
            return;
        client.RemoteEndpoint = null;
        client.RemoteCaPath = null;
        client.LocalServer = null;
        localServer = ReadLocalServer(ListeningEndpoints());
        var selected = settings.UseRemoteServer ? settings.RemoteEndpoint() : null;
        if (selected != null && !IsCompanion(localServer, selected, settings.RemoteCaPath))
        {
            client.RemoteEndpoint = selected;
            if (!settings.RemoteCaAvailable())
                throw new FileNotFoundException("Select the CA certificate again or remove it in Settings.");
            client.RemoteCaPath = settings.RemoteCaPath ?? "";
        }
        else
        {
            client.LocalServer = localServer;
            if (client.LocalServer == null)
                throw new InvalidOperationException("No local server is running. Choose a server in Settings.");
        }
        CloseClientView(client);
        StartClient(client);
    }

    private LocalServer ReadLocalServer(IPEndPoint[] listeners)
    {
        if (state == null)
            return null;
        var path = Path.Combine(state, "controller", "server-ready.json");
        if (!File.Exists(path))
            return null;
        try
        {
            var ready = ReadReady(path);
            int port = Convert.ToInt32(ready["hostPort"], CultureInfo.InvariantCulture);
            IPAddress address;
            if (port < 1 || port > 65535 || (expectedLocalPort.HasValue && port != expectedLocalPort.Value) ||
                !TryParseCompanionAddress(ready["listenAddress"] as string, out address) ||
                !listeners.Any(endpoint => endpoint.Port == port && endpoint.Address.Equals(address)))
                return null;
            var certificate = (string)ready["certificateDir"];
            if (!Path.IsPathRooted(certificate))
                return null;
            var locale = ready["locale"] as string;
            if (locale != "en" && locale != "ja")
                return null;
            using (var worker = Process.GetProcessById(Convert.ToInt32(ready["serverPid"], CultureInfo.InvariantCulture)))
                if (worker.HasExited || worker.StartTime.ToUniversalTime().Ticks.ToString(CultureInfo.InvariantCulture)
                    != Convert.ToString(ready["serverStartTicks"], CultureInfo.InvariantCulture))
                    return null;
            var ca = new FileInfo(Path.Combine(certificate, "ca.pem"));
            if (!ca.Exists || ca.Length == 0 || ca.Length > 16384)
                return null;
            string fingerprint;
            using (var authority = new X509Certificate2(ca.FullName))
            using (var digest = SHA256.Create())
                fingerprint = Convert.ToBase64String(digest.ComputeHash(authority.RawData));
            return new LocalServer
            {
                Port = port, CertificateDirectory = certificate, English = locale == "en",
                CertificateFingerprint = fingerprint,
                RelayEndpoint = address.Equals(IPAddress.Loopback) ? null : new UriBuilder("https", address.ToString(), port).Uri
            };
        }
        catch (Exception failure)
        {
            if (!(failure is IOException || failure is ArgumentException || failure is InvalidOperationException ||
                failure is System.ComponentModel.Win32Exception || failure is KeyNotFoundException ||
                failure is FormatException || failure is InvalidCastException || failure is UnauthorizedAccessException ||
                failure is OverflowException || failure is CryptographicException))
                throw;
            Trace.WriteLine(failure);
            return null;
        }
    }

    private static bool TryParseCompanionAddress(string value, out IPAddress address)
    {
        if (!IPAddress.TryParse(value, out address) || address.AddressFamily != AddressFamily.InterNetwork ||
            address.ToString() != value)
            return false;
        if (address.Equals(IPAddress.Loopback))
            return true;
        // Match the private LAN and VPN ranges allowed by To Love Ru Admin.
        var bytes = address.GetAddressBytes();
        return bytes[0] == 10 || (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31)
            || (bytes[0] == 192 && bytes[1] == 168) || (bytes[0] == 100 && bytes[1] >= 64 && bytes[1] <= 127);
    }

    private void SaveTime(bool closingView)
    {
        if (playTimePath == null) return;
        if (closingView) offlinePlayTime.Stop();
        long seconds = previousPlayTime + offlinePlayTime.ElapsedMilliseconds / 1000;
        DesktopTheme.OfflinePlaySeconds = seconds;
        if (seconds == savedPlayTime || (!closingView && seconds - savedPlayTime < 30)) return;
        try
        {
            string pending = playTimePath + ".tmp";
            File.WriteAllText(pending, seconds.ToString(CultureInfo.InvariantCulture));
            if (File.Exists(playTimePath)) File.Replace(pending, playTimePath, null);
            else File.Move(pending, playTimePath);
            savedPlayTime = seconds;
        }
        catch (IOException error) { Trace.WriteLine(error); }
        catch (UnauthorizedAccessException error) { Trace.WriteLine(error); }
    }

    private void Play(Client client)
    {
        var view = client.View;
        if (view == null)
        {
            if (client.IsOffline) StartClient(client);
            else OpenPreferredOnline(client);
            return;
        }
        if (view.WindowState == WindowState.Minimized) SystemCommands.RestoreWindow(view);
        view.Activate();
    }

    private void ShowClientView(Client client)
    {
        if (client.View != null)
            return;
        var view = new GameWindow("To Love Ru — " + client.Name)
        {
            Icon = window.Icon,
            PanShotCamera = client.IsOffline && settings.OfflinePanShotCamera
        };
        if (client.IsOffline) view.EditProfile += () => Act(() => EditOffline(view));
        else view.SavePhotoCard = jpeg =>
        {
            if (closing || social == null || client.View != view || client.StopRequested)
                throw new InvalidOperationException("Connect to your online game before saving a card.");
            return social.SavePhotoCard(jpeg);
        };
        if (!client.IsOffline) view.SaveNativeShot = (jpeg, revision) =>
        {
            if (closing || social == null || client.View != view || client.StopRequested)
                throw new InvalidOperationException("This session has ended.");
            return social.SaveNativeShot(jpeg, revision);
        };
        if (!client.IsOffline) view.OpenGallery = () => Act(() => OpenClub(view, false, gallery: true));
        view.ProfileRequested += () => Act(() => OpenClub(view, client.IsOffline));
        Action<ShopWindow.Event> receiveShop = null;
        view.MenuReceived += message =>
        {
            if (client.View != view || closing) return;
            if (receiveShop != null) { receiveShop(message); return; }
            if (client.IsOffline ? message.action != "offline-shop" && message.action != "offline-items"
                                 : message.action != "online-shop" && message.action != "online-items") return;
            Act(() =>
            {
                try
                {
                    bool showGems = message.action == "online-shop" || message.action == "offline-shop";
                    while (!closing && view.IsVisible)
                    {
                        if (showGems)
                        {
                            var gems = new ShopWindow(view, message, social);
                            receiveShop = gems.Receive;
                            gems.Show();
                            if (!gems.OpenCoins) return;
                        }
                        else
                        {
                            var catalog = new CoinShopWindow(view, message, RunOfflineProfile, social);
                            receiveShop = catalog.Receive;
                            catalog.Show();
                            if (!catalog.OpenGems) return;
                        }
                        showGems = !showGems;
                    }
                }
                finally
                {
                    receiveShop = null;
                    if (client.IsOffline && !closing && offlineClub != null) offlineClub.RefreshOfflineSave();
                }
            });
        };
        view.ControlsPinned = settings.ControlsPinned;
        view.Volume = settings.GameVolume;
        view.VolumeChanged += value => Act(() =>
        {
            settings.GameVolume = value;
            foreach (var other in clients)
                if (other.View != null && other.View != view) other.View.Volume = value;
            settings.Write(settingsPath, json);
        });
        view.PinChanged += pinned => Act(() =>
        {
            settings.ControlsPinned = pinned;
            foreach (var other in clients)
                if (other.View != null) other.View.ControlsPinned = pinned;
            settings.Write(settingsPath, json);
        });
        client.View = view;
        view.SetStatus(client.Status);
        view.FirstFrame += (sender, args) =>
        {
            if (client.View != view) return;
            client.HadGameFrame = true;
            if (client.IsOffline)
            {
                offlinePlayTime.Start();
                ReadOfflineNotice();
                if (offlineClub != null) offlineClub.RefreshOfflineSave();
            }
        };
        view.ConnectionLost += (sender, args) =>
        {
            if (client.View == view && client.HadGameFrame)
            {
                if (client.IsOffline) SaveTime(true);
                MarkGameError();
            }
        };
        view.Closed += (sender, args) =>
        {
            if (client.IsOffline) SaveTime(true);
            if (client.View != view)
                return;
            client.View = null;
            CloseClient(client);
            if ((quitAfterGameError || (directLaunch && !keepLauncherOpen)) && clients.All(other => other.View == null))
                window.Close();
        };
        view.Show();
    }

    private void AddResourceArguments(List<string> options)
    {
        if (!string.IsNullOrEmpty(settings.ResourceBaseUrl))
            options.AddRange(new[] { "-ResourceBaseUrl", settings.ResourceBaseUrl });
    }

    private void StartClient(Client client)
    {
        if (!CanStart(client) || dataJob != null)
            return;
        CloseClientView(client);
        client.HadGameFrame = false;
        var occupied = ListeningPorts();
        if (!client.Owned && (occupied.Contains(client.Port) || occupied.Contains(client.Port + 1)))
            throw new InvalidOperationException("Android port " + client.Port + " is already in use.");
        var ready = Path.Combine(session, Guid.NewGuid().ToString("N") + ".json");
        int controlPort;
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        try { controlPort = ((IPEndPoint)listener.LocalEndpoint).Port; }
        finally { listener.Stop(); }
        var stop = Path.ChangeExtension(ready, ".stop");
        var options = new List<string> { "-EmulatorPort", client.Port.ToString(), "-ReadyFile", ready, "-StopFile", stop,
            "-Headless", "-BrowserControlPort", controlPort.ToString() };
        using (var owner = Process.GetCurrentProcess())
            options.AddRange(new[] { "-ClientOwnerPid", owner.Id.ToString(CultureInfo.InvariantCulture),
                "-ClientOwnerStartTicks", owner.StartTime.ToUniversalTime().Ticks.ToString(CultureInfo.InvariantCulture) });
        AddResourceArguments(options);
        if (settings.GraphicsMode >= 1 && settings.GraphicsMode <= 3)
            options.AddRange(new[] { "-GraphicsMode", settings.GraphicsMode == 1 ? "Hardware" : settings.GraphicsMode == 3 ? "FullHD" : "Software" });
        if (settings.AnimateHomeCharacter)
            options.Add("-AnimateHomeCharacter");
        if (settings.BaseSuit) options.Add("-BaseSuit");
        if (client.IsOffline)
        {
            options.Add("-Offline");
            if (settings.EnglishMode)
                options.Add("-English");
            if (settings.SkipTutorial) options.Add("-SkipTutorial");
            if (settings.OfflinePanShotCamera) options.Add("-OfflinePanShotCamera");
            else if (settings.OfflineFreeShotCamera) options.Add("-OfflineFreeShotCamera");
            if (settings.SkipGameplay) options.Add("-SkipGameplay");
            if (settings.UnlockQuests) options.Add("-UnlockQuests");
            if (settings.IncludeTrainingEvents)
                options.Add("-IncludeTrainingEvents");
        }
        else if (client.RemoteEndpoint != null)
        {
            options.Add("-ClientOnly");
            AddRemoteArguments(options, client.RemoteEndpoint, client.RemoteCaPath);
            if (!string.IsNullOrEmpty(client.RemoteCaPath))
                options.AddRange(new[] { "-RemoteCaPath", client.RemoteCaPath });
            if (settings.EnglishMode)
                options.Add("-English");
        }
        else
        {
            var server = client.LocalServer;
            options.Add("-ClientOnly");
            if (server.RelayEndpoint == null)
                options.AddRange(new[] { "-HostPort", server.Port.ToString(), "-CertificateDir", server.CertificateDirectory });
            else
                AddCompanionRelayArguments(options, server, includeCertificate: true);
            if (server.English)
                options.Add("-English");
        }
        if (!client.IsOffline)
        {
            UpdateSocial(client.RemoteEndpoint, true, false, null);
            if (social == null) throw new IOException("Check the game server and certificate in Settings.");
            options.AddRange(new[] { "-LauncherBinding", social.BeginLaunch() });
        }
        client.Start = StartJob(client.Key, options.ToArray());
        client.ResourceRecoveryMessage = null;
        client.Start.Ready = ready;
        client.Start.Stop = stop;
        client.Status = client.Start.ClientLaunchStatus;
        client.StopRequested = false;
        ShowClientView(client);
        if (client.IsOffline)
            Say("Starting offline mode…");
        else
            Say(client.RemoteEndpoint == null ? "Connecting to the local server…" : "Connecting to " + client.RemoteEndpoint.Authority + ".");
    }

    private void StopClient(Client client)
    {
        var ownerJob = client.OwnerWatch ?? client.Start;
        if (ownerJob != null && !ownerJob.Process.HasExited)
        {
            if (!File.Exists(ownerJob.Stop))
                File.WriteAllText(ownerJob.Stop, "");
            client.StopRequested = true;
            client.Status = "Saving and closing…";
            return;
        }
        if (!CanStop(client))
            return;
        var options = new List<string> { "-StopClient", "-EmulatorPort", client.Port.ToString() };
        if (client.IsOffline)
            options.Add("-Offline");
        else if (client.RemoteEndpoint != null)
            AddRemoteArguments(options, client.RemoteEndpoint, client.RemoteCaPath);
        else if (client.LocalServer != null && client.LocalServer.RelayEndpoint != null)
            AddCompanionRelayArguments(options, client.LocalServer, includeCertificate: false);
        client.Stop = StartJob(client.Key, options.ToArray());
        client.StopRequested = false;
        client.Status = "Saving and closing…";
    }

    private static void CloseClientView(Client client)
    {
        var view = client.View;
        if (view == null)
            return;
        client.View = null;
        view.CloseFromLauncher();
    }

    private void CloseClient(Client client)
    {
        CloseClientView(client);
        StopBridge(client);
        StopClient(client);
        if (!ClientBusy(client))
            client.Status = "Closed";
    }

    private static void StopBridge(Client client)
    {
        if (client.Bridge != null && !File.Exists(client.Bridge.Stop))
            File.WriteAllText(client.Bridge.Stop, "");
    }

    private static void AddRemoteArguments(List<string> options, Uri endpoint, string caPath)
    {
        if (string.IsNullOrEmpty(caPath))
            options.AddRange(new[] { "-RemoteServerUrl", LauncherSettings.RemoteOrigin(endpoint) });
        else
            options.AddRange(new[] { "-RemoteServer", endpoint.IdnHost, "-RemotePort", endpoint.Port.ToString() });
    }

    private static void AddCompanionRelayArguments(List<string> options, LocalServer server, bool includeCertificate)
    {
        var certificate = Path.Combine(server.CertificateDirectory, "ca.pem");
        AddRemoteArguments(options, server.RelayEndpoint, certificate);
        options.Add("-LocalCompanion");
        if (includeCertificate)
            options.AddRange(new[] { "-RemoteCaPath", certificate });
    }

    private void Update()
    {
        var listeners = ListeningEndpoints();
        var occupied = new HashSet<int>(listeners.Select(endpoint => endpoint.Port));
        localServer = ReadLocalServer(listeners);
        foreach (var client in clients)
            UpdateClient(client, occupied);

        if (dataJob != null)
        {
            var transfer = dataJob.Transfer;
            if (dataJob.ReportedTransfer != transfer)
            {
                dataJob.ReportedTransfer = transfer;
                dataJob.ReportTransfer(transfer);
            }
        }
        if (dataJob != null && dataJob.Process.HasExited && dataJob.ErrorOutputSettled)
        {
            var completion = dataCompletion;
            bool prepared = dataJob.Process.ExitCode == 0;
            var detail = dataJob.ClientLaunchFailure;
            var resourceError = dataJob.ResourceError;
            var requiredPackage = dataJob.RequiredPackage;
            dataJob.Process.Dispose();
            dataJob = null;
            dataCompletion = null;
            ReadRecovery();
            if (prepared)
            {
                var status = detail == ResourceDownloadCancelled ? "Download canceled." :
                    recoveryStatus == ResourcesPending ? "Data imported." : ResourceStatusMessage();
                Say(status);
                completion.TrySetResult(status);
            }
            else
            {
                var message = detail == ResourceImportRequired ? ResourceFallbackMessage(requiredPackage) :
                    resourceError ?? "Could not install the game files. See the Game files activity log for details.";
                Say(message);
                Find<ComboBox>("LogChoice").SelectedIndex = 3;
                completion.TrySetException(new IOException(message));
            }
        }

        if (restartOfflineBy.HasValue && !closing)
        {
            if (DateTime.UtcNow >= restartOfflineBy.Value || offline.Status == "Could not close")
            {
                restartOfflineBy = null;
                if (!window.IsVisible) window.Show();
                Say("Your edits are saved. Offline play could not restart automatically.");
            }
            else if (!ClientBusy(offline) && dataJob == null && !occupied.Contains(offline.Port) && !occupied.Contains(offline.Port + 1))
            {
                restartOfflineBy = null;
                try { StartClient(offline); }
                catch
                {
                    if (!window.IsVisible) window.Show();
                    throw;
                }
            }
        }
        if (closing && dataJob == null && !clients.Any(ClientBusy))
        {
            canClose = true;
            timer.Stop();
            window.Close();
            return;
        }
        if (offerResourceImport && !closing)
        {
            offerResourceImport = false;
            window.Dispatcher.BeginInvoke(new Action(() => Act(() => EditSettings(true))));
        }
        RefreshLog();
    }

    private static bool ClientBusy(Client client)
    {
        return client.Owned || client.Start != null || client.OwnerWatch != null || client.Stop != null || client.Bridge != null;
    }

    private void MarkGameError()
    {
        quitAfterGameError = true;
        if (window.IsVisible)
            window.Hide();
    }

    private void FailClient(Client client, string message, bool gameEnded = false)
    {
        StopBridge(client);
        StopClient(client);
        client.Status = message;
        if (client.View != null)
        {
            client.View.Disconnect();
            client.View.SetStatus(message);
        }
        if (gameEnded || client.HadGameFrame)
            MarkGameError();
        Say(client.Name + " · " + message);
    }

    private static string ResourceFallbackMessage(string package)
    {
        switch (package)
        {
            case "stock": return "The original 1.11.2 APK is missing. Enter a download URL or import the APK.";
            case "revival": return "Revival v014 is missing. Enter a download URL or import the APK.";
            default: return ResourceFallback;
        }
    }

    private void OfferImport(Client client, string package)
    {
        client.ResourceRecoveryMessage = ResourceFallbackMessage(package);
        FailClient(client, client.ResourceRecoveryMessage);
        CloseClientView(client);
        if (!closing)
        {
            keepLauncherOpen = true;
            window.Show();
            window.Activate();
            offerResourceImport = true;
        }
    }

    private void StartBridge(Client client, string readyPath, Dictionary<string, object> ready)
    {
        var prefix = Path.Combine(session, Guid.NewGuid().ToString("N"));
        var arguments = new[] { "-B", "-X", "utf8", "-u", Path.Combine(code, "tools", "game_window_bridge.py"),
            "--state", state, "--android-ready", readyPath, "--view-ready", prefix + ".json", "--stop-file", prefix + ".stop",
            "--owner", Process.GetCurrentProcess().Id.ToString(), "--emulator-port", client.Port.ToString() };
        client.Bridge = StartProcessJob(client.Key, StartInfo((string)ready["pythonPath"], arguments), false);
        client.Bridge.Ready = prefix + ".json";
        client.Bridge.Stop = prefix + ".stop";
        client.BridgeDeadline = DateTime.UtcNow.AddSeconds(25);
        client.DisconnectedAt = null;
        client.Status = "Connecting to the game window…";
        if (client.View != null)
            client.View.SetStatus(client.Status);
    }

    private void UpdateClient(Client client, HashSet<int> occupied)
    {
        if (client.Start != null)
        {
            var start = client.Start;
            if (!start.Process.HasExited && !File.Exists(start.Ready))
            {
                var transfer = start.Transfer;
                var stage = transfer == null ? start.ClientLaunchStatus : transfer.Status;
                if (client.Status != stage && !client.StopRequested)
                {
                    client.Status = stage;
                    if (client.View != null)
                        client.View.SetStatus(stage, transfer == null ? (int?)null : transfer.Percent);
                }
                return;
            }

            if (!start.Process.HasExited)
            {
                client.Start = null;
                client.OwnerWatch = start;
                client.Owned = true;
                ReadRecovery();
                if (!client.StopRequested && client.View != null)
                {
                    try { StartBridge(client, start.Ready, ReadReady(start.Ready)); }
                    catch (Exception failure)
                    {
                        Trace.WriteLine(failure);
                        FailClient(client, "Could not open the game window. See the activity log for details.");
                    }
                }
            }
            else
            {
                if (!start.ErrorOutputSettled)
                    return;
                var failure = start.ClientLaunchFailure;
                var requiredUpdate = client.IsOffline ? null : LauncherSettings.LauncherUpdateMessage(failure);
                client.Start = null;
                start.Process.Dispose();
                if (client.StopRequested)
                {
                    client.StopRequested = false;
                    client.Status = "Closed";
                }
                else if (failure == ResourceImportRequired)
                {
                    OfferImport(client, start.RequiredPackage);
                }
                else if (requiredUpdate != null)
                    FailClient(client, requiredUpdate);
                else if (failure == "certificate")
                    FailClient(client, "Server certificate not recognized. For a private server, choose its ca.pem in Settings.");
                else if (failure == GameExited)
                {
                    FailClient(client, UnexpectedGameExit, true);
                }
                else if (failure == "GRAVURE_ANDROID_START=acceleration")
                {
                    FailClient(client, "Virtualization is unavailable. Check your Windows hypervisor settings.");
                }
                else if (failure == "GRAVURE_ANDROID_START=exited")
                {
                    FailClient(client, "The game closed during startup.", true);
                }
                else
                {
                    FailClient(client, "The game could not start. See the activity log for details.");
                }
                Find<ComboBox>("LogChoice").SelectedIndex = client.IsOffline ? 1 : 2;
            }
        }

        if (client.OwnerWatch != null && client.OwnerWatch.Process.HasExited)
        {
            if (!client.OwnerWatch.ErrorOutputSettled)
                return;
            bool emulatorExited = client.OwnerWatch.ClientLaunchFailure == GameExited;
            client.OwnerWatch.Process.Dispose();
            client.OwnerWatch = null;
            if (emulatorExited)
            {
                client.Owned = false;
                client.StopRequested = false;
                if (client.View != null)
                    FailClient(client, UnexpectedGameExit, true);
            }
            else if (occupied.Contains(client.Port) && !client.StopRequested)
                FailClient(client, "The game session was interrupted.");
        }

        if (client.Bridge != null)
        {
            if (client.Bridge.Process.HasExited)
            {
                if (!client.Bridge.ErrorOutputSettled)
                    return;
                bool expected = File.Exists(client.Bridge.Stop);
                bool emulatorExited = client.Owned && !occupied.Contains(client.Port);
                bool gameExited = emulatorExited || client.Bridge.ClientLaunchFailure == GameExited;
                client.Bridge.Process.Dispose();
                client.Bridge = null;
                client.ViewConnection = null;
                if (!expected)
                {
                    if (emulatorExited)
                        client.Owned = false;
                    FailClient(client, gameExited ? UnexpectedGameExit :
                        "The game window disconnected.", gameExited);
                }
            }
            else if (!client.StopRequested && client.View != null && client.ViewConnection == null)
            {
                if (File.Exists(client.Bridge.Ready))
                {
                    try
                    {
                        var url = new Uri((string)ReadReady(client.Bridge.Ready)["url"]);
                        client.ViewConnection = client.View.ConnectAsync(url);
                        client.Status = "In game";
                        Say(client.IsOffline ? "Playing offline" : "Playing online");
                    }
                    catch (Exception failure)
                    {
                        Trace.WriteLine(failure);
                        FailClient(client, "Could not connect to the game window.");
                    }
                }
                else if (DateTime.UtcNow >= client.BridgeDeadline)
                    FailClient(client, "The game window took too long to respond.");
            }
            else if (!client.StopRequested && client.ViewConnection != null && client.ViewConnection.IsCompleted
                && !File.Exists(client.Bridge.Stop))
            {
                if (!client.DisconnectedAt.HasValue)
                    client.DisconnectedAt = DateTime.UtcNow;
                else if (DateTime.UtcNow >= client.DisconnectedAt.Value.AddSeconds(3))
                {
                    Trace.WriteLine(client.ViewConnection.Exception);
                    FailClient(client, "The connection to the game window was lost.");
                }
            }
        }

        if (client.StopRequested && occupied.Contains(client.Port) && CanStop(client))
        {
            client.StopRequested = false;
            StopClient(client);
        }

        if (client.Stop != null && client.Stop.Process.HasExited)
        {
            if (client.Stop.Process.ExitCode == 0)
                client.StopDeadline = DateTime.UtcNow.AddSeconds(25);
            else if (occupied.Contains(client.Port))
            {
                Say(client.Name + " · Could not close the game.");
                client.Status = "Could not close";
                closing = false;
            }
            client.Stop.Process.Dispose();
            client.Stop = null;
        }

        if (!client.Owned || client.Stop != null)
            return;
        if (!occupied.Contains(client.Port))
        {
            client.Owned = false;
            if (!client.StopRequested && !client.StopDeadline.HasValue && client.Bridge != null &&
                !File.Exists(client.Bridge.Stop) && client.Bridge.ClientLaunchFailure != GameExited)
                FailClient(client, UnexpectedGameExit, true);
            StopBridge(client);
            client.StopDeadline = null;
            client.StopRequested = false;
            if (client.View == null)
                client.Status = "Closed";
            return;
        }
        if (client.StopDeadline.HasValue)
        {
            if (DateTime.UtcNow < client.StopDeadline.Value)
                return;
            client.StopDeadline = null;
            client.Status = "Could not close";
            closing = false;
            Say(client.Name + " · The game is still running. Try closing it again.");
        }
    }

    private Job StartJob(string name, params string[] args)
    {
        var parameters = new List<string> { "-StateRoot", state };
        if (!string.IsNullOrWhiteSpace(sdk))
            parameters.AddRange(new[] { "-SdkRoot", sdk });
        parameters.AddRange(args);
        bool trackClient = args.Contains("-ClientOnly") || (args.Contains("-Offline") && args.Contains("-ReadyFile"));
        var info = StartInfo(PowerShell, RunnerArguments(parameters));
        if (args.Contains("-LauncherBinding"))
            info.EnvironmentVariables["GRAVURE_LAUNCHER_VERSION"] = ClientUpdates.CurrentVersion;
        return StartProcessJob(name, info, trackClient);
    }

    private Job StartProcessJob(string name, ProcessStartInfo info, bool trackClient)
    {
        var path = Path.Combine(session, name + ".log");
        var process = new Process { StartInfo = info };
        var job = new Job { Process = process };
        process.OutputDataReceived += (sender, e) =>
        {
            if (trackClient)
                job.ObserveClientOutput(e.Data);
            WriteLog(path, e.Data);
        };
        process.ErrorDataReceived += (sender, e) =>
        {
            job.ObserveClientError(e.Data);
            WriteLog(path, e.Data);
        };
        process.Start();
        process.BeginOutputReadLine();
        process.BeginErrorReadLine();
        return job;
    }

    private void WriteLog(string path, string line)
    {
        if (line == null)
            return;
        try
        {
            lock (logLock)
            {
                using (var file = new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.ReadWrite))
                using (var writer = new StreamWriter(file, Utf8))
                    writer.WriteLine(line);
            }
        }
        catch (IOException error) { Trace.WriteLine(error); }
        catch (UnauthorizedAccessException error) { Trace.WriteLine(error); }
    }

    private IEnumerable<string> RunnerArguments(IEnumerable<string> arguments)
    {
        return new[] { "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", Path.Combine(code, "Start-Local.ps1"), "-OutputUtf8" }
            .Concat(arguments);
    }

    private ProcessStartInfo StartInfo(string file, IEnumerable<string> arguments)
    {
        return new ProcessStartInfo(file, string.Join(" ", arguments.Select(Quote)))
        {
            WorkingDirectory = project,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            StandardOutputEncoding = Utf8,
            StandardErrorEncoding = Utf8,
        };
    }

    private static string Capture(ProcessStartInfo info, int timeout, string input = null)
    {
        info.RedirectStandardInput = input != null;
        using (var process = Process.Start(info))
        {
            var output = process.StandardOutput.ReadToEndAsync();
            var error = process.StandardError.ReadToEndAsync();
            if (input != null)
            {
                var bytes = Utf8.GetBytes(input);
                process.StandardInput.BaseStream.Write(bytes, 0, bytes.Length);
                process.StandardInput.Close();
            }
            if (!process.WaitForExit(timeout) || !Task.WaitAll(new Task[] { output, error }, timeout))
            {
                if (!process.HasExited)
                    process.Kill();
                throw new TimeoutException("The operation timed out.");
            }
            if (process.ExitCode != 0)
                throw new IOException(error.Result.Trim());
            return output.Result;
        }
    }

    private Dictionary<string, object> ReadReady(string path)
    {
        return json.Deserialize<Dictionary<string, object>>(File.ReadAllText(path, Utf8));
    }

    private static HashSet<int> ListeningPorts()
    {
        return new HashSet<int>(ListeningEndpoints().Select(endpoint => endpoint.Port));
    }

    private static IPEndPoint[] ListeningEndpoints()
    {
        return IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners();
    }

    internal static string Quote(string value)
    {
        // Escape quotes and backslashes for Windows CommandLineToArgvW.
        return "\"" + System.Text.RegularExpressions.Regex.Replace(value, @"(\\*)(\""|$)", match =>
            match.Groups[1].Value + match.Groups[1].Value + (match.Groups[2].Value.Length > 0 ? "\\\"" : "")) + "\"";
    }

    private static Dictionary<string, string> ParseOptions(string[] args)
    {
        var supported = new HashSet<string>(new[] { "-StateRoot", "-SdkRoot", "-HostPort", "-EmulatorPort",
            "-OfflineEmulatorPort" }, StringComparer.OrdinalIgnoreCase);
        var switches = new HashSet<string>(new[] { "-Play", "-PlayOffline" }, StringComparer.OrdinalIgnoreCase);
        var options = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        for (int index = 0; index < args.Length; index++)
        {
            if (switches.Contains(args[index]))
            {
                options.Add(args[index], "");
                continue;
            }
            if (index + 1 >= args.Length || !supported.Contains(args[index]))
                throw new ArgumentException("Unknown launcher option: " + args[index]);
            options.Add(args[index], args[++index]);
        }
        if (switches.Count(options.ContainsKey) > 1)
            throw new ArgumentException("Choose only one launch mode.");
        return options;
    }

    private static int ReadPort(Dictionary<string, string> options, string option, int fallback, int minimum, int maximum)
    {
        string value;
        if (!options.TryGetValue(option, out value))
            return fallback;
        int port;
        if (!int.TryParse(value, out port) || port < minimum || port > maximum)
            throw new ArgumentException("Invalid port for " + option + ".");
        return port;
    }

    private static void OpenDirectory(string path)
    {
        if (!Directory.Exists(path))
            throw new DirectoryNotFoundException("Folder not found: " + path + ".");
        Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
    }

    private void ReadRecovery()
    {
        gameArtwork = LauncherArtwork.ReadGameArtwork(state, project);
        gameScene = LauncherArtwork.ReadGameScene(state, project);
        UpdateGameArtwork();
        var data = Path.Combine(state, "data");
        var apks = Path.Combine(data, "apks");
        var recovered = Path.Combine(data, "recovered-assets");
        bool revival = File.Exists(Path.Combine(apks, "tologra-revival-v014.apk")) ||
            File.Exists(Path.Combine(project, "tologra-revival-v014.apk"));
        bool stock = File.Exists(Path.Combine(apks, "gravure-chance-1.11.2.apk")) ||
            Directory.EnumerateFiles(project, "*1.11.2*.apk").Any();
        var parts = Path.Combine(project, "resources", "v1");
        bool included = File.Exists(Path.Combine(parts, "gravure-chance-1.11.2.pak.001")) &&
            File.Exists(Path.Combine(parts, "tologra-revival-v014.pak.001"));
        if (included && (!revival || !stock))
            recoveryStatus = "Game files included";
        else if (Directory.Exists(recovered) && Directory.EnumerateFiles(recovered, "*", SearchOption.AllDirectories).Any())
            recoveryStatus = !stock ? "" : revival ? "Game files ready" : LooseResourcesImported;
        else if (revival)
            recoveryStatus = "Revival v014 APK found";
        else if (stock)
            recoveryStatus = "Revival v014 APK missing";
        else
            recoveryStatus = ResourcesPending;
    }

    private string ResourceStatusMessage()
    {
        if (string.IsNullOrEmpty(recoveryStatus)) return "Game files detected.";
        return recoveryStatus == LooseResourcesImported
            ? "These files work online with the original APK. Offline play also needs Revival v014."
            : recoveryStatus + ".";
    }

    private string offlineNotice;
    private DateTime offlineNoticeUntil;
    private void ReadOfflineNotice()
    {
        offlineNotice = null;
        var file = new FileInfo(Path.Combine(state, @"offline-device\club-activities.json"));
        try
        {
            if (!file.Exists || file.Length > 65536 || (file.Attributes & FileAttributes.ReparsePoint) != 0) return;
            var rules = json.Deserialize<Dictionary<string,object>>(File.ReadAllText(file.FullName));
            object message;
            var config = rules["config"] as Dictionary<string,object>;
            if (config != null && config.TryGetValue("welcome", out message) && message is string)
            {
                var text = ((string)message).Trim();
                if (text.Length > 0 && text.Length <= 360)
                {
                    offlineNotice = text.Replace('\n',' ').Replace('\r',' ');
                    offlineNoticeUntil = DateTime.UtcNow.AddSeconds(15);
                }
            }
        }
        catch (Exception ex) { Trace.WriteLine(ex); }
    }

    private string UpdateServerNotice(Client client)
    {
        string notice = null;
        var attached = client.LocalServer;
        if (ClientBusy(client) && !client.StopRequested && !closing)
        {
            if (client.IsOffline && client.OwnerWatch != null && client.OwnerWatch.ProgressDeferred)
                notice = "Finish or abandon the active quest, then relaunch to apply offline shortcuts.";
            else if (attached != null)
            {
                if (localServer == null)
                    notice = "The local server disconnected. Waiting for it to come back online.";
                else if (localServer.Port != attached.Port || !Equals(localServer.RelayEndpoint, attached.RelayEndpoint) ||
                    localServer.English != attached.English || localServer.CertificateFingerprint != attached.CertificateFingerprint)
                    notice = "The local server changed. Restart the game to reconnect.";
            }
            else
            {
                var remote = client.OwnerWatch ?? client.Start;
                if (client.RemoteEndpoint != null && remote != null &&
                    File.Exists(Path.ChangeExtension(remote.Ready, ".relay-unavailable")))
                    notice = "The remote server is offline. Retry in the game when it comes back.";
            }
        }
        if (notice == null && client.IsOffline && client.HadGameFrame && !client.StopRequested && DateTime.UtcNow < offlineNoticeUntil)
            notice = offlineNotice;
        if (client.View != null)
            client.View.SetServerNotice(notice);
        return notice;
    }

    private Task<ClientUpdates.CheckResult> CheckUpdates()
    {
        if (updateCheck == null || updateCheck.IsCompleted)
            updateCheck = CheckAndReportUpdate();
        return updateCheck;
    }

    private bool RestartBlocked()
    {
        return dataJob != null || restartOfflineBy.HasValue || clients.Any(ClientBusy);
    }

    private void RefreshUpdateAction()
    {
        var action = Button("ClientUpdate");
        var version = readyVersion ?? ClientUpdates.AvailableVersion;
        action.Visibility = version == null ? Visibility.Collapsed : Visibility.Visible;
        if (version == null) return;
        bool ready = readyVersion != null;
        bool downloading = !ready && updateCheck != null && !updateCheck.IsCompleted;
        bool blocked = ready && RestartBlocked();
        action.IsEnabled = initialized && !closing && !downloading && !blocked;
        Text("UpdateGlyph", ready ? "\uE777" : "\uE896");
        Text("UpdateLabel", ready ? "Restart & update" : downloading ? "Updating…" : "Update");
        action.ToolTip = blocked ? (dataJob == null ? "End your game session before restarting." : "Wait for game files to finish installing.") :
            ready ? "Restart the launcher to use version " + version + "." :
            downloading ? "Downloading and verifying version " + version + "." :
            "Download and verify version " + version + ".";
    }

    private async Task ApplyClientUpdate()
    {
        if (!initialized || closing || !Button("ClientUpdate").IsEnabled) return;
        if (readyVersion == null)
        {
            var check = CheckUpdates();
            RefreshUpdateAction();
            var result = await check;
            if (!closing && result.ReadyVersion == null) Say(result.Message);
            RefreshUpdateAction();
            return;
        }
        if (RestartBlocked()) return;
        timer.Stop();
        window.IsEnabled = false;
        var version = readyVersion;
        Say("Verifying version " + version + "…");
        try
        {
            var start = await Task.Run(() => ClientUpdates.PrepareRestart(project, version, restartArguments));
            if (closing || RestartBlocked()) return;
            // Release the save lock before handing off to the installed launcher.
            var lockPath = stateLock.Name;
            stateLock.Dispose();
            try
            {
                Process.Start(start).Dispose();
            }
            catch
            {
                try { stateLock = File.Open(lockPath, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None); }
                catch { canClose = true; window.Close(); }
                throw;
            }
            canClose = true;
            window.Close();
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            readyVersion = null;
            Say("Could not verify or start the update. Check for updates again in Settings.");
        }
        finally
        {
            if (!canClose)
            {
                window.IsEnabled = true;
                RefreshUpdateAction();
                timer.Start();
            }
        }
    }

    private async Task<ClientUpdates.CheckResult> CheckAndReportUpdate()
    {
        try
        {
            var result = await ClientUpdates.CheckForUpdateAsync();
            nextUpdateCheck = result.Failed ? DateTime.UtcNow.AddMinutes(30) : DateTime.UtcNow.AddHours(6);
            if (!closing && !result.Failed)
            {
                bool changed = readyVersion != result.ReadyVersion;
                readyVersion = result.ReadyVersion;
                RefreshUpdateAction();
                if (changed) Say(readyVersion == null ? result.Message : "Version " + readyVersion + " is ready.");
            }
            return result;
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            nextUpdateCheck = DateTime.UtcNow.AddMinutes(30);
            return new ClientUpdates.CheckResult("Could not check for updates. Please try again.", failed: true);
        }
    }

    private void UpdateControls()
    {
        if (initialized && !closing && ClientUpdates.Enabled && DateTime.UtcNow >= nextUpdateCheck
                && (updateCheck == null || updateCheck.IsCompleted)) CheckUpdates();
        if (offlinePlayTime.IsRunning) SaveTime(false);
        bool enabled = initialized && !closing && !transferringSave;
        bool canLaunch = enabled && dataJob == null;
        RefreshUpdateAction();
        Uri selectedEndpoint = null;
        string onlineIssue = null;
        if (settings.UseRemoteServer)
        {
            try
            {
                selectedEndpoint = settings.RemoteEndpoint();
                if (!settings.RemoteCaAvailable())
                    onlineIssue = "Select the CA certificate in Settings";
            }
            catch (ArgumentException) { onlineIssue = "Set a server address in Settings"; }
        }
        else if (localServer == null)
            onlineIssue = "Local server unavailable";
        Button("OnlineStart").IsEnabled = enabled && (online.View != null || (canLaunch && CanStart(online)));
        Button("OfflineStart").IsEnabled = enabled && !restartOfflineBy.HasValue && (offline.View != null || (canLaunch && CanStart(offline)));
        bool preferOffline = Button("OfflineStart").IsEnabled && (onlineIssue != null || !Button("OnlineStart").IsEnabled);
        Button("OnlineStart").Tag = preferOffline ? null : "Preferred";
        Button("OfflineStart").Tag = preferOffline ? "Preferred" : null;
        bool onlineBusy = ClientBusy(online);
        bool offlineBusy = ClientBusy(offline);
        if (previousOfflineBusy && !offlineBusy && !closing)
        {
            if (offlineClub != null) offlineClub.RefreshOfflineSave();
            library.Refresh();
        }
        previousOfflineBusy = offlineBusy;
        UpdateSession(online, onlineBusy);
        UpdateSession(offline, offlineBusy);
        LayoutSessions((onlineBusy ? 1 : 0) + (offlineBusy ? 1 : 0));
        Button("OnlineStop").IsEnabled = enabled && onlineBusy;
        Button("OfflineStop").IsEnabled = enabled && offlineBusy;
        Button("SettingsOpen").IsEnabled = Button("GameplayOpen").IsEnabled = enabled;
        Button("LogFolder").IsEnabled = initialized;
        Button("FilesOpen").IsEnabled = Button("SocialOpen").IsEnabled = enabled;
        Button("ProfileOpen").IsEnabled = enabled && (offlineBusy
            ? offline.View != null && offline.HadGameFrame && !offline.StopRequested : canLaunch);
        if (enabled) UpdateSocial(selectedEndpoint, onlineBusy, offlineBusy, onlineIssue);
        UpdateAccount(enabled, offlineBusy);
        Text("SocialGlyph", social == null ? "\uE774" : "\uE8BD");
        Text("OfflineStatus", UpdateServerNotice(offline) ?? offline.Status);
        var onlineNotice = UpdateServerNotice(online);
        Text("OnlineStatus", onlineNotice ?? online.Status);
        var displayedEndpoint = onlineBusy ? online.RemoteEndpoint : selectedEndpoint;
        var attached = onlineBusy ? online.LocalServer :
            (IsCompanion(localServer, displayedEndpoint, settings.RemoteCaPath) ? localServer : null);
        Text("OnlineDescription", (!onlineBusy ? onlineIssue : null) ??
            (attached != null
                ? "Local server · " + attached.Port
                : displayedEndpoint != null ? displayedEndpoint.Authority : "Local server"));
        if (closing)
            Text("FooterStatus", "Closing game sessions…");
        if (initialized)
        {
            var transfer = dataJob == null ? null : dataJob.Transfer;
            Text("RecoveryStatus", transfer != null ? transfer.Status :
                dataJob != null ? "Preparing game files…" : recoveryStatus);
        }
    }

    // Permission to connect during an offline-only game is session-local.
    // A saved preference for Online must never start a connection by itself.
    private enum OfflineLink { Normal, NoServer, Available, Connecting, Connected, Failed, Unlinked }
    private OfflineLink offlineLink;

    // Choosing a local portrait changes only the launcher's Club shortcuts.
    // Gameplay, messages, the server shop and admin rights keep their own identity.
    private bool OfflineClubSelected
    {
        get { return settings.PreferOfflineClub || social == null || social.Account == null; }
    }

    private void SelectClubProfile(bool local)
    {
        if (closing || transferringSave) return;
        bool old = settings.PreferOfflineClub;
        var oldLink = offlineLink;
        try
        {
            if (!(local ? offlineProfileChoice : onlineProfileChoice).IsEnabled) return;
            if (offlineLink != OfflineLink.Normal && offlineLink != OfflineLink.NoServer)
            {
                if (local) offlineLink = OfflineLink.Available;
                else if (offlineLink != OfflineLink.Connected) offlineLink = OfflineLink.Connecting;
            }
            else if (!local && (social == null || social.Account == null)) return;
            if (old == local) return;
            settings.PreferOfflineClub = local;
            settings.Write(settingsPath, json);
        }
        catch (Exception ex)
        {
            settings.PreferOfflineClub = old;
            offlineLink = oldLink;
            ShowError(ex);
        }
        finally { UpdateAccount(initialized && !closing && !transferringSave, ClientBusy(offline)); }
    }

    private void UpdateAccount(bool enabled, bool offlineBusy)
    {
        bool linked = social != null && social.Account != null;
        bool local = OfflineClubSelected;
        bool admin = enabled && social != null && social.IsAdmin;
        Button("AdminOpen").Visibility = admin ? Visibility.Visible : Visibility.Collapsed;
        Find<Border>("AdminBadge").Visibility = admin && !local ? Visibility.Visible : Visibility.Collapsed;
        Button("AdminOpen").IsEnabled = admin;
        Button("AdminOpen").ToolTip = localAccount ? "Open To Love Ru Admin" : "Manage players on this server";
        if (local || offlineEditor != null || Button("ClubOpen").ContextMenu.IsOpen) ReadOfflineBadge();
        Button("ClubShop").Visibility = linked ? Visibility.Visible : Visibility.Collapsed;
        Button("ClubShop").IsEnabled = enabled && linked;
        Button("ClubShop").ToolTip = local ? "Shop and Gacha for your online account" : "Shop and Gacha";
        bool ready = dataJob == null && !restartOfflineBy.HasValue &&
            (!offlineBusy || (offline.View != null && offline.HadGameFrame && !offline.StopRequested));
        bool connect = offlineLink == OfflineLink.Available || offlineLink == OfflineLink.Failed || offlineLink == OfflineLink.Unlinked;
        bool pending = offlineLink == OfflineLink.Connecting;
        onlineProfileChoice.IsEnabled = enabled && !pending && (linked || connect);
        offlineProfileChoice.IsEnabled = enabled && (ready || pending);
        onlineProfileChoice.IsChecked = !local;
        offlineProfileChoice.IsChecked = local;
        string offlineHint = dataJob != null ? "Wait for game files to finish." : "Wait for offline play to be ready.";
        string localName = offlineIdentity == null ? null : offlineIdentity.name;
        string localTitle = !string.IsNullOrEmpty(localName) ? localName + (offlineLevel > 0 ? "  ·  Lv. " + offlineLevel : "")
            : offlineLabel ?? "Local player";
        string notice = pending ? "Connecting to your online profile…" :
            offlineLink == OfflineLink.Failed ? "Connection failed. Right-click to retry." :
            offlineLink == OfflineLink.Unlinked ? "Play online once to link your account." : null;
        onlineProfileChoice.Tag = linked ? social.Account :
            offlineLink == OfflineLink.Available ? "Connect while playing offline" :
            offlineLink == OfflineLink.Failed ? "Connection failed. Try again" :
            offlineLink == OfflineLink.Unlinked ? "Check for a linked account again" :
            notice ?? (social == null ? "Check your server in Settings." : "Play online to link your account.");
        offlineProfileChoice.Tag = pending ? "Cancel connection" : ready ? localTitle : offlineHint;
        var fallback = (ImageSource)window.FindResource("DefaultPortrait");
        var localPicture = (offlineIdentity == null ? null : offlineIdentity.Image) ?? ItemIcons.Lookup(-1, offlineLeader) ?? fallback;
        onlineProfileChoice.Icon = linked ? social.AccountPicture() ?? ItemIcons.Lookup(-1, 1) ?? fallback : fallback;
        offlineProfileChoice.Icon = localPicture;
        UpdateEditorPortrait();
        string title = local ? localTitle : social.Account;
        string mode = local ? "Offline" : "Online";
        Text("Account", title);
        Text("ClubMode", pending ? "Connecting…" : mode + "  ·  Player Club");
        Find<Image>("GameIcon").Source = local ? localPicture : (ImageSource)onlineProfileChoice.Icon;
        Find<System.Windows.Shapes.Ellipse>("PresenceDot").Visibility = local ? Visibility.Collapsed : Visibility.Visible;
        Find<System.Windows.Shapes.Ellipse>("LocalDot").Visibility = local ? Visibility.Visible : Visibility.Collapsed;
        // SocialHub keeps its own live summary so switching back never needs a reconnect.
        bool showLocal = settings.PreferOfflineClub || notice != null;
        Find<StackPanel>("SocialSummary").Visibility = showLocal ? Visibility.Collapsed : Visibility.Visible;
        Find<StackPanel>("LocalSummary").Visibility = showLocal ? Visibility.Visible : Visibility.Collapsed;
        Text("LocalTitle", localTitle);
        Text("LocalDetail", notice ?? (ready ? "Offline   ·   " + DesktopTheme.PlayTime(DesktopTheme.OfflinePlaySeconds) : offlineHint));
        Find<TextBlock>("LocalDetail").ToolTip = Find<TextBlock>("LocalDetail").Text;
        Button("ClubBrowse").Content = local ? "Offline profile" : "Profile";
        foreach (string name in new[] { "ClubOpen", "ClubAvatar", "ClubBrowse" })
        {
            var link = Button(name);
            link.IsEnabled = enabled && !pending && (!local || ready);
            link.ToolTip = (notice ?? (local && !ready ? offlineHint : "Open " + mode.ToLowerInvariant() + " Player Club")) +
                "\nRight-click to switch profiles.";
            System.Windows.Automation.AutomationProperties.SetName(link, mode + " Player Club, " + title);
        }
    }

    private void UpdateSocial(Uri selected, bool onlineBusy, bool offlineBusy, string issue)
    {
        var local = onlineBusy ? online.LocalServer :
            (!settings.UseRemoteServer || IsCompanion(localServer, selected, settings.RemoteCaPath)) ? localServer : null;
        localAccount = local != null;
        var endpoint = onlineBusy ? online.RemoteEndpoint : selected;
        string ca = onlineBusy ? online.RemoteCaPath : settings.RemoteCaPath;
        string fingerprint = "";
        bool offlineOnly = (offlineBusy || (playOfflineOnOpen && !timer.IsEnabled)) && !onlineBusy;
        if (local != null)
        {
            endpoint = local.RelayEndpoint ?? new UriBuilder("https", "127.0.0.1", local.Port).Uri;
            ca = Path.Combine(local.CertificateDirectory, "ca.pem");
            fingerprint = local.CertificateFingerprint;
        }
        else if (endpoint != null && !string.IsNullOrEmpty(ca))
        {
            try
            {
                var file = new FileInfo(ca);
                if (!file.Exists || file.Length > 16384) endpoint = null;
                else using (var certificate = new X509Certificate2(ca))
                using (var hash = SHA256.Create())
                    fingerprint = Convert.ToBase64String(hash.ComputeHash(certificate.RawData));
            }
            catch (CryptographicException) { endpoint = null; }
            catch (IOException) { endpoint = null; }
            catch (UnauthorizedAccessException) { endpoint = null; }
        }
        if (!offlineOnly) offlineLink = OfflineLink.Normal;
        else if (endpoint == null) offlineLink = OfflineLink.NoServer;
        else if (offlineLink == OfflineLink.Normal || offlineLink == OfflineLink.NoServer)
            offlineLink = OfflineLink.Available;
        bool optedIn = offlineLink == OfflineLink.Connecting || offlineLink == OfflineLink.Connected;
        if (endpoint == null || (offlineOnly && !optedIn))
        {
            if (onlineClub != null) onlineClub.Close();
            if (social != null) { social.Dispose(); social = null; }
            Text("SocialTitle", offlineOnly ? "Playing offline" : "No server connection");
            string hint = offlineOnly ? "This save stays on your PC." : !settings.UseRemoteServer ? "Choose a server or play offline." : issue ?? "Check your server settings.";
            Text("SocialDetail", (offlineOnly || DesktopTheme.OfflinePlaySeconds > 0
                ? DesktopTheme.PlayTime(DesktopTheme.OfflinePlaySeconds) + "   ·   " : "") + hint);
            Find<TextBlock>("SocialDetail").ToolTip = Find<TextBlock>("SocialDetail").Text;
            Text("SocialLabel", "Server settings");
            Find<System.Windows.Shapes.Ellipse>("PresenceDot").Fill = Brushes.Gray;
            return;
        }
        var identity = LauncherSettings.RemoteOrigin(endpoint) + "|" + fingerprint;
        if (social == null || social.Identity != identity)
        {
            if (onlineClub != null) onlineClub.Close();
            if (social != null) social.Dispose();
            var arguments = string.IsNullOrEmpty(ca) ? new[] { "--url", LauncherSettings.RemoteOrigin(endpoint) } :
                new[] { "--host", endpoint.IdnHost, "--port", endpoint.Port.ToString(CultureInfo.InvariantCulture), "--ca", ca,
                    "--ca-fingerprint", fingerprint };
            social = new SocialHub(window, state, local != null ? "Local server" : endpoint.Authority,
                identity, request => SocialRequest(arguments, request), () => settings.Notifications);
            social.MessageRequested += code => Act(() => OpenClub(window, false, messages: true, peer: code));
            social.PhotoCreated += delegate
            {
                if (!closing && online.View != null && online.HadGameFrame && !online.StopRequested)
                    online.View.CapturePhoto(social.PendingShot);
            };
            social.InventoryChanged += delegate
            {
                if (!closing && online.View != null && online.HadGameFrame && !online.StopRequested)
                    online.View.RefreshInventory();
            };
        }
        if (!onlineBusy) social.EndLaunch();
        social.Tick();
        if (offlineOnly)
        {
            if (social.ConnectionFailed || social.NeedsRegistration)
            {
                offlineLink = social.ConnectionFailed ? OfflineLink.Failed : OfflineLink.Unlinked;
                if (onlineClub != null) onlineClub.Close();
                social.Dispose();
                social = null;
                Text("SocialLabel", "Server settings");
            }
            else offlineLink = social.Account == null ? OfflineLink.Connecting : OfflineLink.Connected;
        }
    }

    private Task<string> SocialRequest(string[] arguments, string request)
    {
        return Task.Run(() =>
        {
            bool publicServer = arguments[0] == "--url";
            string runtime = socialRuntime;
            if (runtime == null || !File.Exists(runtime) || (publicServer && !socialPublicReady))
            {
                runtime = File.Exists(Path.Combine(project, "runtime", "portable.txt"))
                    ? Path.Combine(project, "runtime", "python", "python.exe")
                    : Path.Combine(state, "python", "Scripts", "python.exe");
                var setup = new List<string> { "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                    "-File", Path.Combine(code, "tools", "install_local_python.ps1"), "-StateRoot", state };
                setup.Add("-SkipServerDependencies");
                if (publicServer) setup.Add("-RequireRemoteDependencies");
                if (publicServer || !File.Exists(runtime))
                    Capture(StartInfo(PowerShell, setup), 180000);
                if (publicServer) socialPublicReady = true;
                socialRuntime = runtime;
            }
            var args = new[] { "-B", "-X", "utf8", Path.Combine(code, "tools", "launcher_social.py") }.Concat(arguments);
            return Capture(StartInfo(runtime, args), 20000, request);
        });
    }

    private bool CanStart(Client client)
    {
        if (client.IsOffline && writingOffline) return false;
        return !ClientBusy(client);
    }

    private static bool CanStop(Client client)
    {
        return client.Owned && client.Start == null && client.OwnerWatch == null && client.Stop == null && !client.StopDeadline.HasValue;
    }

    private void RefreshLog(bool force = false)
    {
        if (session == null)
            return;
        string text;
        switch (Find<ComboBox>("LogChoice").SelectedIndex)
        {
            case 1: text = Tail("offline.log"); break;
            case 2: text = Tail("online.log"); break;
            case 3: text = Tail("data.log"); break;
            default: text = string.Join(Environment.NewLine, activity); break;
        }
        var log = Find<TextBox>("LogText");
        if (!force && log.IsKeyboardFocused)
            return;
        if (string.IsNullOrWhiteSpace(text))
            text = "No activity yet.";
        if (log.Text != text)
        {
            log.Text = text;
            log.ScrollToEnd();
        }
    }

    private string Tail(string name)
    {
        var path = Path.Combine(session, name);
        if (!File.Exists(path))
            return "";
        using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        {
            file.Seek(Math.Max(0, file.Length - 12000), SeekOrigin.Begin);
            using (var reader = new StreamReader(file, Utf8))
            {
                if (file.Position != 0)
                    reader.ReadLine();
                return reader.ReadToEnd();
            }
        }
    }

    private void Say(string message)
    {
        if (activity.Count == 90)
            activity.Dequeue();
        activity.Enqueue(DateTime.Now.ToString("HH:mm:ss") + "  " + message);
        if (!closing)
            Text("FooterStatus", message);
    }

    private void ShowError(Exception error)
    {
        Say(error.Message);
        Trace.WriteLine(error);
    }

    private void Act(Action action)
    {
        try
        {
            action();
            UpdateControls();
        }
        catch (Exception error)
        {
            ShowError(error);
        }
    }

    private T Find<T>(string name) where T : class
    {
        return (T)window.FindName(name);
    }

    private Button Button(string name) { return Find<Button>(name); }
    private void Text(string name, string value) { Find<TextBlock>(name).Text = value; }
}
