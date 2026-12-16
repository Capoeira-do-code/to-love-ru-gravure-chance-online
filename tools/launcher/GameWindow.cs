using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.WebSockets;
using System.Runtime.ExceptionServices;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Media.Animation;
using System.Windows.Threading;

internal sealed class GameWindow : Window
{
    private const int MaxMessageSize = 4 * 1024 * 1024;
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private readonly Grid viewport;
    private readonly Image picture;
    private readonly Border statusPanel;
    private readonly TextBlock status;
    private readonly Button resume;
    private readonly Border serverNotice;
    private readonly TextBlock serverNoticeText;
    private readonly ProgressBar downloadProgress;
    private readonly ToggleButton pin;
    private readonly Border controls;
    private readonly DispatcherTimer hideControls = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(280) };
    public event Action<bool> PinChanged;
    public bool ControlsPinned
    {
        get { return pin.IsChecked == true; }
        set { pin.IsChecked = value; }
    }

    private readonly Button profile;
    private Grid document;
    private Window cardPreview;
    public event Action EditProfile
    {
        add { profile.Visibility = Visibility.Visible; editProfile += value; }
        remove { editProfile -= value; if (editProfile == null) profile.Visibility = Visibility.Collapsed; }
    }
    private Action editProfile;
    private readonly Button back;
    private readonly Button sound;
    private readonly Slider volume;
    private readonly Border volumePanel;
    private readonly Grid confirmation;
    private readonly Grid layout;
    private bool ending;
    private DateTime photoRequestedUntil;
    private string pendingShot;
    private readonly DispatcherTimer saveVolume = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(400) };
    private bool settingVolume;
    public event Action<int> VolumeChanged;
    public int Volume
    {
        get { return (int)volume.Value; }
        set
        {
            settingVolume = true;
            try { volume.Value = Math.Max(0, Math.Min(100, value)); }
            finally { settingVolume = false; }
        }
    }
    private readonly Button fullscreenButton;
    private Connection active;
    private bool closed;
    private bool shownFrame;
    private bool pointing, pinching, panning;
    internal bool PanShotCamera { get; set; }
    private bool pendingProfileClick;
    private Point profilePress;
    private double pinchStart;
    private Point pinchCenter;
    private readonly DispatcherTimer scrollTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(15) };
    private double scrollTarget;
    private int scrollTicks;
    private Point lastPoint;
    private bool fullscreen;
    private Rect previousBounds;
    private WindowState previousWindowState;
    private bool wasTopmost;

    public event EventHandler FirstFrame;
    public event EventHandler ConnectionLost;
    public event Action ProfileRequested;
    internal Action OpenGallery { get; set; }
    internal Func<byte[], string, Task> SaveNativeShot { get; set; }
    internal Func<byte[], Task> SavePhotoCard { get; set; }

    public GameWindow(string title)
    {
        Title = title;
        Width = 536;
        Height = 868;
        MinWidth = 440;
        MinHeight = 420;
        WindowStartupLocation = WindowStartupLocation.CenterScreen;
        Display.Fit(this);
        FontFamily = new FontFamily("Segoe UI");
        FontSize = 14;
        UseLayoutRounding = true;
        SnapsToDevicePixels = true;
        SetResourceReference(BackgroundProperty, "UiBackground");
        SetValue(FrameworkElement.LanguageProperty, System.Windows.Markup.XmlLanguage.GetLanguage("en"));

        layout = new Grid();
        layout.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        layout.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
        // The confirmation is an overlay, so full-screen play keeps the game
        // visible. The disabled game surface cannot receive clicks or keys.
        using (var stream = typeof(GameWindow).Assembly.GetManifestResourceStream("GameClose.xaml"))
            confirmation = (Grid)System.Windows.Markup.XamlReader.Load(stream);
        confirmation.Visibility = Visibility.Collapsed;
        Content = new Grid { Children = { layout, confirmation } };
        var keepPlaying = (Button)confirmation.FindName("KeepPlaying");
        keepPlaying.Click += delegate { CancelClose(); };
        ((Button)confirmation.FindName("CloseGame")).Click += delegate { CloseFromLauncher(); };
        Closing += (sender, args) =>
        {
            if (ending || !IsVisible) return;
            args.Cancel = true;
            if (cardPreview != null) cardPreview.Close();
            ReleasePointer(lastPoint);
            layout.IsEnabled = false;
            if (document != null) document.IsEnabled = false;
            confirmation.Visibility = Visibility.Visible;
            keepPlaying.Focus();
        };

        var commands = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Center };
        var toolbar = new StackPanel();
        toolbar.Children.Add(commands);
        controls = new Border
        {
            Name = "GameControls", Child = toolbar, Visibility = Visibility.Collapsed,
            CornerRadius = new CornerRadius(0, 0, 15, 15), Padding = new Thickness(5),
            BorderThickness = new Thickness(1, 0, 1, 1),
            RenderTransform = new TranslateTransform()
        };
        controls.SetResourceReference(Border.BorderBrushProperty, "UiBorder");
        controls.SetResourceReference(Border.BackgroundProperty, "UiPanel");
        var edge = new Grid
        {
            HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Top,
            Background = Brushes.Transparent, MinHeight = 8, MinWidth = 210
        };
        edge.Children.Add(controls);
        Grid.SetRowSpan(edge, 2);
        Panel.SetZIndex(edge, 2);
        layout.Children.Add(edge);
        AutomationProperties.SetName(controls, "Game controls");
        pin = new ToggleButton
        {
            Name = "PinControls", Width = 38, Height = 36,
            Content = new TextBlock { FontFamily = new FontFamily("Segoe MDL2 Assets"), FontSize = 16 }
        };
        if (!SystemParameters.HighContrast)
        {
            pin.Background = Brushes.Transparent;
            pin.BorderBrush = Brushes.Transparent;
            pin.BorderThickness = new Thickness(1);
            pin.Template = GameControlsTemplate();
        }
        KeyboardNavigation.SetAcceptsReturn(pin, true);
        commands.Children.Add(pin);
        var separator = new Border { Width = 1, Height = 20, Margin = new Thickness(5, 0, 5, 0) };
        separator.SetResourceReference(Border.BackgroundProperty, "UiBorder");
        commands.Children.Add(separator);
        back = AddButton(commands, "\uE72B", "Go back in the game");
        sound = AddButton(commands, "\uE74F", "Enable game audio");
        profile = AddButton(commands, "\uE713", "Offline profile · Skip levels, edit coins and items");
        profile.Name = "OfflineEditor";
        profile.Visibility = Visibility.Collapsed;
        profile.Click += delegate
        {
            viewport.Focus();
            if (editProfile != null) editProfile();
        };
        fullscreenButton = AddButton(commands, "\uE740", "Full screen (F11)");
        fullscreenButton.IsEnabled = true;
        back.Click += (sender, args) => { SendKey("GoBack"); viewport.Focus(); };
        sound.Click += ToggleSound;
        SetSoundLabel(false);
        var level = new TextBlock { Text = "100%", Foreground = Brushes.White, Width = 43, TextAlignment = TextAlignment.Right,
            VerticalAlignment = VerticalAlignment.Center, FontSize = 13, FontWeight = FontWeights.SemiBold };
        volume = new Slider { Name = "GameVolume", Minimum = 0, Maximum = 100, Value = 100, TickFrequency = 1,
            SmallChange = 1, LargeChange = 10, IsSnapToTickEnabled = true, IsMoveToPointEnabled = true,
            VerticalAlignment = VerticalAlignment.Center, Height = 24 };
        AutomationProperties.SetName(volume, "Game volume");
        var volumeRow = new DockPanel();
        DockPanel.SetDock(level, Dock.Right);
        volumeRow.Children.Add(level);
        volumeRow.Children.Add(volume);
        volumePanel = new Border { Child = volumeRow, Visibility = Visibility.Collapsed, Margin = new Thickness(5, 4, 5, 3),
            BorderThickness = new Thickness(0, 1, 0, 0), BorderBrush = controls.BorderBrush, Padding = new Thickness(1, 6, 1, 0) };
        level.SetResourceReference(TextBlock.ForegroundProperty, "UiText");
        volumePanel.SetResourceReference(Border.BorderBrushProperty, "UiBorder");
        volume.SetResourceReference(StyleProperty, "UiVolume");
        toolbar.Children.Add(volumePanel);
        ToolTipService.SetShowDuration(sound, 2000);
        sound.MouseEnter += delegate { if (sound.IsEnabled) volumePanel.Visibility = Visibility.Visible; };
        sound.PreviewKeyDown += (sender, e) =>
        {
            if (e.Key != Key.Down) return;
            volumePanel.Visibility = Visibility.Visible;
            volume.Focus();
            e.Handled = true;
        };
        controls.MouseLeave += delegate
        {
            if (!volume.IsMouseCaptureWithin && !volume.IsKeyboardFocusWithin) volumePanel.Visibility = Visibility.Collapsed;
        };
        volume.LostKeyboardFocus += delegate { if (!controls.IsMouseOver) volumePanel.Visibility = Visibility.Collapsed; };
        volume.PreviewMouseLeftButtonUp += delegate { viewport.Focus(); };
        volume.ValueChanged += delegate
        {
            level.Text = Volume + "%";
            if (active != null) active.Audio.Volume = Volume;
            if (settingVolume) return;
            if (Volume > 0 && active != null && !active.Audio.Enabled) ToggleSound(sound, null);
            saveVolume.Stop();
            saveVolume.Start();
        };
        saveVolume.Tick += delegate { CommitVolume(); };
        fullscreenButton.Click += (sender, args) => { ToggleFullscreen(); viewport.Focus(); };

        edge.MouseEnter += (sender, args) => { if (!pointing) RevealControls(); };
        edge.MouseLeave += (sender, args) => hideControls.Start();
        controls.LostKeyboardFocus += (sender, args) => hideControls.Start();
        hideControls.Tick += delegate
        {
            hideControls.Stop();
            if (!ControlsPinned && !edge.IsMouseOver && !controls.IsKeyboardFocusWithin)
                controls.Visibility = Visibility.Collapsed;
        };
        pin.Checked += (sender, args) => UpdatePin();
        pin.Unchecked += (sender, args) => UpdatePin();
        pin.Click += delegate
        {
            viewport.Focus();
            var changed = PinChanged;
            if (changed != null) changed(ControlsPinned);
        };
        UpdatePin();

        serverNoticeText = new TextBlock
        {
            Name = "ServerNotice",
            Foreground = new SolidColorBrush(Color.FromRgb(81, 55, 17)),
            TextAlignment = TextAlignment.Center,
            TextWrapping = TextWrapping.Wrap
        };
        AutomationProperties.SetLiveSetting(serverNoticeText, AutomationLiveSetting.Polite);
        serverNotice = new Border
        {
            Background = new SolidColorBrush(Color.FromRgb(255, 242, 215)),
            Padding = new Thickness(12, 6, 12, 6),
            IsHitTestVisible = false,
            Visibility = Visibility.Collapsed,
            Child = serverNoticeText
        };
        Grid.SetRow(serverNotice, 0);
        layout.Children.Add(serverNotice);

        // The picture itself ignores hit testing. Keep the viewport hit
        // surface even when the frame fills the window edge to edge.
        viewport = new Grid { Background = Brushes.Transparent, ClipToBounds = true, Focusable = true };
        AutomationProperties.SetName(viewport, "Game screen");
        AutomationProperties.SetHelpText(viewport, "Left-click to play. Scroll with the wheel. Hold the right button and drag up or down to zoom.");
        Grid.SetRow(viewport, 1);
        layout.Children.Add(viewport);
        picture = new Image { Stretch = Stretch.Uniform, IsHitTestVisible = false };
        // Full HD in a restored window is often less than half size. Fant
        // resamples the entire changing frame on the CPU at that ratio.
        // Linear keeps video on the same fast path at every window size.
        RenderOptions.SetBitmapScalingMode(picture, BitmapScalingMode.Linear);
        viewport.Children.Add(picture);

        status = new TextBlock
        {
            Text = "Preparing the game…",
            Foreground = Brushes.White,
            FontSize = 16, FontWeight = FontWeights.SemiBold,
            TextAlignment = TextAlignment.Center,
            TextWrapping = TextWrapping.Wrap
        };
        AutomationProperties.SetLiveSetting(status, AutomationLiveSetting.Polite);
        downloadProgress = new ProgressBar
        {
            Name = "DownloadProgress",
            Maximum = 100,
            Height = 6,
            MinWidth = 210,
            Margin = new Thickness(0, 10, 0, 0),
            Visibility = Visibility.Collapsed
        };
        AutomationProperties.SetName(downloadProgress, "Download progress");
        downloadProgress.SetResourceReference(ProgressBar.ForegroundProperty, "UiAccent");
        downloadProgress.SetResourceReference(ProgressBar.BackgroundProperty, "UiSoft");
        status.SetResourceReference(TextBlock.ForegroundProperty, "UiText");
        var statusContent = new StackPanel();
        var logo = new Image { Width = 60, Height = 60, Margin = new Thickness(0, 0, 0, 16) };
        logo.SetBinding(Image.SourceProperty, new System.Windows.Data.Binding("Icon") { Source = this });
        statusContent.Children.Add(logo);
        statusContent.Children.Add(status);
        statusContent.Children.Add(downloadProgress);
        resume = new Button
        {
            Content = "Return to game", Margin = new Thickness(0, 16, 0, 0),
            HorizontalAlignment = HorizontalAlignment.Center, Visibility = Visibility.Collapsed
        };
        resume.Click += delegate { Enqueue(new { type = "resume" }); };
        statusContent.Children.Add(resume);
        var hint = new TextBlock
        {
            Text = "Move to the top edge for controls\nF10  ·  Controls       F11  ·  Full screen",
            TextAlignment = TextAlignment.Center, FontSize = 13, Margin = new Thickness(0, 16, 0, 0),
        };
        hint.SetResourceReference(TextBlock.ForegroundProperty, "UiMuted");
        statusContent.Children.Add(hint);
        statusPanel = new Border
        {
            MaxWidth = 340,
            Margin = new Thickness(24),
            Padding = new Thickness(26, 24, 26, 24),
            CornerRadius = new CornerRadius(18),
            BorderThickness = new Thickness(1),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
            Child = statusContent
        };
        statusPanel.SetResourceReference(Border.BackgroundProperty, "UiPanel");
        statusPanel.SetResourceReference(Border.BorderBrushProperty, "UiBorder");
        viewport.Children.Add(statusPanel);
        viewport.MouseLeftButtonDown += StartPointer;
        viewport.MouseRightButtonDown += StartPointer;
        viewport.MouseRightButtonUp += EndPointer;
        viewport.MouseWheel += Wheel;
        scrollTimer.Tick += ScrollStep;
        viewport.MouseMove += MovePointer;
        viewport.MouseLeftButtonUp += EndPointer;
        viewport.LostMouseCapture += (sender, args) => ReleasePointer(lastPoint);
        viewport.PreviewTextInput += TypeKey;
        PreviewKeyDown += PressKey;
        Activated += delegate { if (fullscreen) Topmost = true; };
        Deactivated += delegate
        {
            ReleasePointer(lastPoint);
            if (fullscreen) Topmost = wasTopmost;
        };
        Closed += delegate
        {
            closed = true;
            CommitVolume();
            hideControls.Stop();
            Disconnect();
        };
    }

    internal void CloseFromLauncher()
    {
        ending = true;
        Close();
    }

    private void CancelClose()
    {
        confirmation.Visibility = Visibility.Collapsed;
        if (document != null)
        {
            document.IsEnabled = true;
            ((TextBox)document.FindName("Document")).Focus();
            return;
        }
        layout.IsEnabled = true;
        viewport.Focus();
    }

    private void CommitVolume()
    {
        if (!saveVolume.IsEnabled) return;
        saveVolume.Stop();
        var changed = VolumeChanged;
        if (changed != null) changed(Volume);
    }

    private void UpdatePin()
    {
        var pinned = ControlsPinned;
        var glyph = (TextBlock)pin.Content;
        glyph.Text = pinned ? "\uE77A" : "\uE718";
        if (!SystemParameters.HighContrast)
            glyph.SetResourceReference(TextBlock.ForegroundProperty, pinned ? "UiAccent" : "UiText");
        string label = pinned ? "Unpin game controls" : "Pin game controls";
        pin.ToolTip = label + " · F10 to focus";
        AutomationProperties.SetName(pin, label);
        if (pinned) RevealControls();
        else if (controls.IsVisible) hideControls.Start();
    }

    private void RevealControls()
    {
        hideControls.Stop();
        if (controls.Visibility == Visibility.Visible) return;
        controls.Visibility = Visibility.Visible;
        if (SystemParameters.ClientAreaAnimation)
            controls.RenderTransform.BeginAnimation(TranslateTransform.YProperty,
                new DoubleAnimation(-46, 0, TimeSpan.FromMilliseconds(140))
                { EasingFunction = new QuadraticEase { EasingMode = EasingMode.EaseOut } });
    }

    public void SetStatus(string text, int? percent = null)
    {
        Dispatcher.VerifyAccess();
        if (closed) return;
        ReleasePointer(lastPoint);
        picture.Source = null;
        profile.IsEnabled = back.IsEnabled = false;
        status.Text = text;
        resume.Visibility = Visibility.Collapsed;
        if (percent.HasValue)
            downloadProgress.Value = percent.Value;
        bool waiting = !percent.HasValue && text.EndsWith("…", StringComparison.Ordinal);
        downloadProgress.IsIndeterminate = waiting;
        downloadProgress.Visibility = waiting || percent.HasValue ? Visibility.Visible : Visibility.Collapsed;
        AutomationProperties.SetName(downloadProgress, waiting ? "Starting the game" : "Download progress");
        statusPanel.Visibility = Visibility.Visible;
    }

    public void SetServerNotice(string message)
    {
        Dispatcher.VerifyAccess();
        if (closed) return;
        var text = message ?? string.Empty;
        if (serverNoticeText.Text == text) return;
        serverNoticeText.Text = text;
        serverNotice.Visibility = message == null ? Visibility.Collapsed : Visibility.Visible;
        if (message != null)
        {
            var peer = UIElementAutomationPeer.FromElement(serverNoticeText) ??
                UIElementAutomationPeer.CreatePeerForElement(serverNoticeText);
            if (peer != null) peer.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
        }
    }

    // Completes when this connection closes so the launcher can observe errors and shut down its own worker.
    public async Task ConnectAsync(Uri url)
    {
        Dispatcher.VerifyAccess();
        if (closed) throw new InvalidOperationException("The game window is already closed.");
        if (url == null || !url.IsAbsoluteUri || url.Scheme != "http" || url.Host != "127.0.0.1"
            || url.Port < 1 || url.AbsolutePath != "/" || url.Query.Length != 0
            || url.Fragment.Length != 0 || url.UserInfo.Length != 0)
            throw new ArgumentException("The game screen requires a local HTTP address on 127.0.0.1.", "url");

        Disconnect();
        SetStatus("Connecting to the game…");
        var connection = new Connection(url);
        connection.Audio.Volume = Volume;
        active = connection;
        try
        {
            await RunConnectionAsync(connection);
            if (ReferenceEquals(active, connection))
                ReportConnectionLoss("The game session ended.");
        }
        catch
        {
            if (!ReferenceEquals(active, connection)) return;
            ReportConnectionLoss("The connection to the game was interrupted.");
            throw;
        }
        finally
        {
            if (ReferenceEquals(active, connection))
            {
                active = null;
                sound.IsEnabled = false;
                SetSoundLabel(false);
            }
            connection.Dispose();
        }
    }

    private void ReportConnectionLoss(string message)
    {
        var lost = ConnectionLost;
        if (lost != null) lost(this, EventArgs.Empty);
        SetStatus(message);
    }

    public void Disconnect()
    {
        Dispatcher.VerifyAccess();
        ReleasePointer(lastPoint);
        var connection = active;
        active = null;
        if (connection != null)
            connection.Cancel();
        profile.IsEnabled = back.IsEnabled = false;
        sound.IsEnabled = false;
        SetSoundLabel(false);
        picture.Source = null;
    }

    private async Task RunConnectionAsync(Connection connection)
    {
        await connection.Socket.ConnectAsync(connection.Address, connection.Token).ConfigureAwait(false);
        await Dispatcher.InvokeAsync(delegate
        {
            if (ReferenceEquals(active, connection))
                sound.IsEnabled = true;
        }).Task.ConfigureAwait(false);
        Task receiver = ReceiveAsync(connection);
        Task sender = connection.SendAsync();
        Task completed = await Task.WhenAny(receiver, sender).ConfigureAwait(false);
        ExceptionDispatchInfo failure = null;
        try { await completed.ConfigureAwait(false); }
        catch (Exception error) { failure = ExceptionDispatchInfo.Capture(error); }
        connection.Cancel();
        try { await (completed == sender ? receiver : sender).ConfigureAwait(false); }
        catch (OperationCanceledException) { }
        catch (WebSocketException) { }
        catch (ObjectDisposedException) { }
        if (failure != null)
            failure.Throw();
    }

    private async Task ReceiveAsync(Connection connection)
    {
        var buffer = new byte[32 * 1024];
        long sequence = 0;
        using (var packet = new MemoryStream())
        {
            while (!connection.Token.IsCancellationRequested)
            {
                WebSocketReceiveResult result = await connection.Socket.ReceiveAsync(
                    new ArraySegment<byte>(buffer), connection.Token).ConfigureAwait(false);
                if (result.MessageType == WebSocketMessageType.Close)
                    return;
                if (result.MessageType != WebSocketMessageType.Binary || packet.Length + result.Count > MaxMessageSize)
                    throw new InvalidDataException("The game screen received an invalid video message.");
                packet.Write(buffer, 0, result.Count);
                if (!result.EndOfMessage)
                    continue;

                if (packet.Length > 1)
                {
                    byte[] data = packet.ToArray();
                    ++sequence;
                    if (data[0] == (byte)'F' && data.Length == 45)
                        QueueSharedFrame(connection, new VideoPacket(data, sequence));
                    else if (data[0] == (byte)'V')
                        QueueFrame(connection, new VideoPacket(data, sequence));
                    else if (data[0] == (byte)'A' && connection.Playable)
                        connection.Audio.Enqueue(data);
                    else if (data[0] == (byte)'M' && data.Length <= 8192)
                        QueueMenu(connection, Utf8.GetString(data, 1, data.Length - 1));
                    else if (data[0] == (byte)'P')
                        QueueCapture(connection, data);
                    else if (data[0] == (byte)'C')
                        QueueCard(connection, data);
                    else if (data[0] == (byte)'L' && data.Length <= 131072)
                        QueueDocument(connection, Utf8.GetString(data, 1, data.Length - 1));
                    else if ((data[0] == (byte)'S' || data[0] == (byte)'B') && data.Length <= 1025)
                        QueueStatus(connection, sequence, Utf8.GetString(data, 1, data.Length - 1), data[0] == (byte)'B');
                }
                packet.SetLength(0);
            }
        }
    }

    public event Action<ShopWindow.Event> MenuReceived;

    internal void CapturePhoto(string revision)
    {
        if (closed || active == null || SaveNativeShot == null || revision == null) return;
        photoRequestedUntil = DateTime.UtcNow.AddSeconds(12);
        pendingShot = revision;
        Enqueue(new { type = "newPhoto", revision });
    }

    private void QueueCapture(Connection connection, byte[] packet)
    {
        Dispatcher.BeginInvoke(new Action(() => SaveCapture(connection, packet)));
    }

    private async void SaveCapture(Connection connection, byte[] packet)
    {
        if (!ReferenceEquals(active, connection) || closed || SaveNativeShot == null || DateTime.UtcNow > photoRequestedUntil
            || packet.Length <= 33 || pendingShot == null || Encoding.ASCII.GetString(packet, 1, 32) != pendingShot)
            return;
        string revision = pendingShot;
        pendingShot = null;
        photoRequestedUntil = DateTime.MinValue;
        try
        {
            byte[] jpeg = await Task.Run(() =>
            {
                var image = new byte[packet.Length - 33];
                Buffer.BlockCopy(packet, 33, image, 0, image.Length);
                return CardShareWindow.EncodeCapture(image);
            });
            if (ReferenceEquals(active, connection) && !closed) await SaveNativeShot(jpeg, revision);
        }
        catch (Exception error) { System.Diagnostics.Trace.WriteLine(error); }
    }

    private void QueueCard(Connection connection, byte[] packet)
    {
        var image = new byte[packet.Length - 1];
        Buffer.BlockCopy(packet, 1, image, 0, image.Length);
        Dispatcher.BeginInvoke(new Action(delegate
        {
            if (ReferenceEquals(active, connection) && IsVisible && IsEnabled && layout.IsEnabled) ShowCard(image);
        }));
    }

    private void ShowCard(byte[] image)
    {
        ReleasePointer(lastPoint);
        try
        {
            ShowCardPreview(CardShareWindow.Create(this, image, SavePhotoCard));
        }
        catch (Exception error)
        {
            System.Diagnostics.Trace.WriteLine(error);
            cardPreview = null;
            if (!closed) ShowDocument("Photo card", "Could not open this photo card. Try capturing it again.");
        }
    }

    private void ShowCardPreview(Window preview)
    {
        preview.Closed += delegate
        {
            cardPreview = null;
            layout.IsEnabled = document == null && !confirmation.IsVisible;
            if (!closed && IsActive && layout.IsEnabled) viewport.Focus();
        };
        cardPreview = preview;
        layout.IsEnabled = false;
        preview.Show();
    }

    public void ShopCommand(string token, string command, int id = 0, int quantity = 0)
    {
        Enqueue(new { type = "shop", token = token, command = command, id = id, quantity = quantity });
    }

    public void RefreshInventory()
    {
        // The game reads its own inventory. No amounts cross this bridge.
        Enqueue(new { type = "inventoryChanged" });
    }

    private void QueueMenu(Connection connection, string content)
    {
        var data = new JavaScriptSerializer().Deserialize<ShopWindow.Event>(content);
        if (data == null || string.IsNullOrEmpty(data.token) || data.token.Length > 128) return;
        Dispatcher.BeginInvoke(new Action(delegate
        {
            if (!ReferenceEquals(active, connection) || !IsVisible || !layout.IsEnabled || MenuReceived == null) return;
            ReleasePointer(lastPoint);
            MenuReceived(data);
        }));
    }

    private void QueueDocument(Connection connection, string content)
    {
        var fields = new JavaScriptSerializer().Deserialize<Dictionary<string, string>>(content);
        string title, body;
        if (fields == null || !fields.TryGetValue("title", out title) || string.IsNullOrEmpty(title) ||
            title.Length > 100 || !fields.TryGetValue("text", out body) || string.IsNullOrEmpty(body)) return;
        Dispatcher.BeginInvoke(new Action(delegate
        {
            if (ReferenceEquals(active, connection) && IsVisible && cardPreview == null && document == null)
                ShowDocument(title, body);
        }));
    }

    private void ShowDocument(string title, string body)
    {
        ReleasePointer(lastPoint);
        // Keep this notice inside the game that opened it. A WPF ShowDialog
        // also disables Home, Settings, Club and any other running session.
        Grid sheet;
        using (var stream = typeof(GameWindow).Assembly.GetManifestResourceStream("GameDocument.xaml"))
            sheet = (Grid)System.Windows.Markup.XamlReader.Load(stream);
        bool transfer = title == "Transfer Data" || title == "データ引き継ぎ";
        bool compact = body.Length <= 320;
        bool japanese = title[0] >= 0x3000;
        var dismiss = (Button)sheet.FindName("Dismiss");
        dismiss.Content = japanese ? "ゲームに戻る" : "Back to game";
        dismiss.Click += delegate { CloseDocument(); };
        ((TextBlock)sheet.FindName("Heading")).Text = title;
        var text = (TextBox)sheet.FindName("Document");
        AutomationProperties.SetName(text, title);
        text.Text = body;
        if (compact)
        {
            ((Border)sheet.FindName("Sheet")).MaxWidth = 426;
            ((TextBlock)sheet.FindName("Symbol")).Text = transfer ? "\uE8B7" : "\uE946";
            ((StackPanel)sheet.FindName("ReaderControls")).Visibility = Visibility.Collapsed;
            if (transfer)
            {
                var mode = (TextBlock)sheet.FindName("OfflineLabel");
                mode.Text = japanese ? "オフライン" : "Offline";
                mode.Visibility = Visibility.Visible;
            }
        }
        else
        {
            var smaller = (Button)sheet.FindName("Smaller");
            var larger = (Button)sheet.FindName("Larger");
            var top = (Button)sheet.FindName("Start");
            if (japanese)
            {
                smaller.ToolTip = "文字を小さく";
                larger.ToolTip = "文字を大きく";
                top.ToolTip = "先頭へ";
            }
            Action<int> resize = delta =>
            {
                text.FontSize = Math.Max(13, Math.Min(23, text.FontSize + delta));
                TextBlock.SetLineHeight(text, text.FontSize * 1.6);
                smaller.IsEnabled = text.FontSize > 13;
                larger.IsEnabled = text.FontSize < 23;
            };
            smaller.Click += delegate { resize(-2); };
            larger.Click += delegate { resize(2); };
            top.Click += delegate { text.Select(0, 0); text.ScrollToHome(); text.Focus(); };
        }
        document = sheet;
        layout.IsEnabled = false;
        // The confirmation overlay remains above the document if Alt+F4
        // is pressed while reading. Cancel returns to the same scroll offset.
        sheet.IsEnabled = !confirmation.IsVisible;
        ((Grid)Content).Children.Insert(1, sheet);
        if (sheet.IsEnabled && IsActive)
        {
            if (compact) dismiss.Focus();
            else text.Focus();
        }
    }

    private void CloseDocument()
    {
        if (document == null) return;
        ((Grid)Content).Children.Remove(document);
        document = null;
        layout.IsEnabled = !confirmation.IsVisible;
        if (layout.IsEnabled && !closed) viewport.Focus();
    }

    private void QueueStatus(Connection connection, long sequence, string text, bool background)
    {
        lock (connection.VideoLock)
        {
            connection.StatusSequence = sequence;
            connection.Playable = false;
            connection.PendingPacket = connection.SharedFrame = null;
            connection.PendingImage = null;
        }
        Dispatcher.BeginInvoke(new Action(delegate
        {
            if (ReferenceEquals(active, connection) && connection.DisplayedSequence < sequence)
            {
                connection.DisplayedSequence = sequence;
                SetStatus(text);
                if (background) resume.Visibility = Visibility.Visible;
            }
        }));
    }

    private void QueueSharedFrame(Connection connection, VideoPacket packet)
    {
        lock (connection.VideoLock)
        {
            connection.SharedFrame = packet;
            if (connection.Drawing) return;
            connection.Drawing = true;
        }
        Dispatcher.BeginInvoke(DispatcherPriority.Render, new Action(delegate { DrawLatestFrame(connection); }));
    }

    private void QueueFrame(Connection connection, VideoPacket packet)
    {
        lock (connection.VideoLock)
        {
            connection.PendingPacket = packet;
            if (connection.Decoding) return;
            connection.Decoding = true;
        }
        Task.Run(delegate { DecodeFrames(connection); });
    }

    private void DecodeFrames(Connection connection)
    {
        while (true)
        {
            VideoPacket packet;
            lock (connection.VideoLock)
            {
                packet = connection.PendingPacket;
                connection.PendingPacket = null;
                if (packet == null || connection.Token.IsCancellationRequested)
                {
                    connection.Decoding = false;
                    return;
                }
            }
            BitmapSource decoded = DecodeJpeg(packet.Bytes);
            if (decoded == null)
                continue;
            lock (connection.VideoLock)
            {
                if (packet.Sequence <= connection.StatusSequence || connection.Token.IsCancellationRequested)
                    continue;
                connection.PendingImage = decoded;
                connection.PendingImageSequence = packet.Sequence;
                if (connection.Drawing) continue;
                connection.Drawing = true;
            }
            Dispatcher.BeginInvoke(DispatcherPriority.Render, new Action(delegate { DrawLatestFrame(connection); }));
        }
    }

    private static BitmapSource DecodeJpeg(byte[] data)
    {
        try
        {
            using (var stream = new MemoryStream(data, 1, data.Length - 1, false))
            {
                var image = new JpegBitmapDecoder(stream, BitmapCreateOptions.PreservePixelFormat, BitmapCacheOption.OnLoad).Frames[0];
                image.Freeze();
                return image;
            }
        }
        catch (FileFormatException) { return null; }
        catch (NotSupportedException) { return null; }
        catch (COMException) { return null; }
    }

    private void DrawLatestFrame(Connection connection)
    {
        if (!ReferenceEquals(active, connection))
            return;
        lock (connection.VideoLock)
        {
            connection.Drawing = false;
            var frame = connection.PendingImage;
            connection.PendingImage = null;
            long sequence = connection.PendingImageSequence;
            var raw = connection.SharedFrame;
            if (raw != null)
            {
                connection.SharedFrame = null;
                sequence = raw.Sequence;
                try { frame = connection.Frames.Read(raw.Bytes); }
                catch (IOException) { return; }
            }
            if (frame == null || sequence <= connection.StatusSequence || sequence <= connection.DisplayedSequence)
                return;
            connection.DisplayedSequence = sequence;
            connection.Playable = true;
            if (!ReferenceEquals(picture.Source, frame)) picture.Source = frame;
        }
        bool first = statusPanel.Visibility == Visibility.Visible;
        statusPanel.Visibility = Visibility.Collapsed;
        profile.IsEnabled = back.IsEnabled = true;
        if (!shownFrame)
        {
            shownFrame = true;
            var ready = FirstFrame;
            if (ready != null) ready(this, EventArgs.Empty);
        }
        if (first && IsActive && (Keyboard.FocusedElement == null || Keyboard.FocusedElement == this))
            viewport.Focus();
    }

    private void ToggleSound(object sender, RoutedEventArgs args)
    {
        var connection = active;
        if (connection == null || connection.Socket.State != WebSocketState.Open) return;
        bool enabled;
        if (connection.Audio.Enabled)
        {
            connection.Audio.Close();
            enabled = false;
        }
        else
        {
            enabled = connection.Audio.TryOpen();
            if (!enabled)
            {
                sound.Content = "\uE7BA";
                sound.ToolTip = "Audio unavailable";
                viewport.Focus();
                AutomationProperties.SetName(sound, "No audio device is available");
                return;
            }
        }
        Enqueue(new { type = "audio", enabled = enabled });
        SetSoundLabel(enabled);
        if (args != null) viewport.Focus();
    }

    private void SetSoundLabel(bool enabled)
    {
        sound.Content = enabled ? "\uE767" : "\uE74F";
        sound.ToolTip = (enabled ? "Mute" : "Enable audio") + " · Hover or press ↓ to adjust volume";
        AutomationProperties.SetName(sound, enabled ? "Mute game audio" : "Enable game audio");
    }

    private void Wheel(object sender, MouseWheelEventArgs args)
    {
        Point point;
        if (!CanControl() || pointing && !scrollTimer.IsEnabled || args.Delta == 0 ||
            !MapPoint(args.GetPosition(viewport), false, out point)) return;
        args.Handled = true;
        if (!scrollTimer.IsEnabled)
        {
            viewport.Focus();
            pointing = true;
            pinching = false;
            lastPoint = new Point(point.X, Math.Max(.20, Math.Min(.80, point.Y)));
            scrollTarget = lastPoint.Y;
            SendPointer("down", lastPoint);
        }
        scrollTarget = Math.Max(.025, Math.Min(.975, scrollTarget + .15 * args.Delta / 120.0));
        scrollTicks = 7;
        scrollTimer.Start();
    }

    private void ScrollStep(object sender, EventArgs args)
    {
        if (!CanControl() || scrollTicks <= 0)
        {
            ReleasePointer(lastPoint);
            return;
        }
        lastPoint.Y += (scrollTarget - lastPoint.Y) / scrollTicks--;
        SendPointer("move", lastPoint);
    }

    private void StartPointer(object sender, MouseButtonEventArgs args)
    {
        Point point;
        var position = args.GetPosition(viewport);
        if (scrollTimer.IsEnabled) ReleasePointer(lastPoint);
        if (!CanControl() || pointing || !MapPoint(position, false, out point)
            || !viewport.CaptureMouse())
            return;
        viewport.Focus();
        BeginGesture(position, point, args.ChangedButton == MouseButton.Right);
        args.Handled = true;
    }

    private void BeginGesture(Point position, Point point, bool right)
    {
        pointing = true;
        pinching = right;
        // Lock the gesture until mouse-up, even if Shift is released first.
        panning = right && PanShotCamera && (Keyboard.Modifiers & ModifierKeys.Shift) != 0;
        pinchStart = point.Y;
        pinchCenter = new Point(Math.Max(.32, Math.Min(.68, point.X)), point.Y);
        lastPoint = point;
        pendingProfileClick = !right && OnProfileHud(point);
        if (pendingProfileClick) profilePress = position;
        else SendPointer("down", point);
    }

    // Sample the fixed name plate, heart and frame around the meters only
    // during a possible click. None of the samples depend on names, levels,
    // localized labels or the player's current Energy and EXP amounts.
    private bool OnProfileHud(Point point)
    {
        if (ProfileRequested == null || !IsEnabled || !layout.IsEnabled || closed || controls.IsMouseOver ||
            statusPanel.Visibility != Visibility.Collapsed) return false;
        double x = point.X * 540, y = point.Y * 960;
        bool rank = x >= 23 && x <= 113 && y >= 3 && y <= 109;
        bool name = x >= 141 && x <= 363 && y >= 6 && y <= 38;
        bool meters = x >= 114 && x <= 379 && y >= 45 && y <= 108;
        if (!rank && !name && !meters) return false;
        var frame = picture.Source as BitmapSource;
        if (frame == null || frame.PixelWidth < 270 || frame.PixelHeight < 480 ||
            Math.Abs(frame.PixelWidth * 16 - frame.PixelHeight * 9) > 16) return false;
        try
        {
            if (frame.Format != PixelFormats.Rgb24)
                frame = new FormatConvertedBitmap(frame, PixelFormats.Rgb24, null, 0);
            return HudColor(frame, 255, 255, 255, 22, 158, 16, 179, 11, 196, 31, 309, 11, 342, 22, 330, 31)
                && HudColor(frame, 239, 167, 255, 37, 37, 58, 51, 48, 93, 49, 96, 64, 63, 92)
                && HudColor(frame, 123, 99, 179, 34, 147, 48, 151, 77, 282, 77, 320, 47, 209, 105);
        }
        catch (InvalidOperationException) { return false; }
        catch (NotSupportedException) { return false; }
        catch (COMException) { return false; }
    }

    private static bool HudColor(BitmapSource frame, int r, int g, int b, int tolerance, params int[] probes)
    {
        var pixel = new byte[3];
        int misses = 0;
        for (int i = 0; i < probes.Length; i += 2)
        {
            int x = (probes[i] * frame.PixelWidth + 270) / 540;
            int y = (probes[i + 1] * frame.PixelHeight + 480) / 960;
            frame.CopyPixels(new Int32Rect(x, y, 1, 1), pixel, 3, 0);
            if (Math.Abs(pixel[0] - r) > tolerance || Math.Abs(pixel[1] - g) > tolerance ||
                Math.Abs(pixel[2] - b) > tolerance)
            {
                if (++misses > 1) return false;
            }
        }
        return true;
    }

    private bool ProfileDrag(Point position)
    {
        return Math.Abs(position.X - profilePress.X) >= SystemParameters.MinimumHorizontalDragDistance ||
               Math.Abs(position.Y - profilePress.Y) >= SystemParameters.MinimumVerticalDragDistance;
    }

    private void MovePointer(object sender, MouseEventArgs args)
    {
        Point point;
        if (!pointing || scrollTimer.IsEnabled) return;
        var position = args.GetPosition(viewport);
        if (!MapPoint(position, true, out point))
            return;
        if ((pinching ? args.RightButton : args.LeftButton) != MouseButtonState.Pressed)
            ReleasePointer(point);
        else if (lastPoint != point)
            ContinueGesture(position, point);
        args.Handled = true;
    }

    private void ContinueGesture(Point position, Point point)
    {
        if (pendingProfileClick)
        {
            // Replay the original down only when this becomes a game drag.
            if (!ProfileDrag(position)) return;
            pendingProfileClick = false;
            SendPointer("down", lastPoint);
        }
        lastPoint = point;
        SendPointer("move", point);
    }

    private void EndPointer(object sender, MouseButtonEventArgs args)
    {
        if (!pointing || scrollTimer.IsEnabled || pinching != (args.ChangedButton == MouseButton.Right)) return;
        args.Handled = true;
        if (!CanControl()) ReleasePointer(lastPoint);
        else FinishGesture(args.GetPosition(viewport));
    }

    private void FinishGesture(Point position)
    {
        Point point;
        bool mapped = MapPoint(position, true, out point);
        bool open = pendingProfileClick && mapped && !ProfileDrag(position) && OnProfileHud(point);
        ReleasePointer(mapped ? point : lastPoint);
        var request = ProfileRequested;
        if (open && request != null) request();
    }

    private void ReleasePointer(Point point)
    {
        if (!pointing) return;
        scrollTimer.Stop();
        pointing = false;
        if (!pendingProfileClick) SendPointer("up", point);
        pendingProfileClick = false;
        pinching = false;
        panning = false;
        viewport.ReleaseMouseCapture();
    }

    private bool MapPoint(Point point, bool clamp, out Point normalized)
    {
        normalized = new Point();
        var frame = picture.Source as BitmapSource;
        if (frame == null || viewport.ActualWidth <= 0 || viewport.ActualHeight <= 0)
            return false;
        double scale = Math.Min(viewport.ActualWidth / frame.PixelWidth, viewport.ActualHeight / frame.PixelHeight);
        double width = frame.PixelWidth * scale;
        double height = frame.PixelHeight * scale;
        double x = (point.X - (viewport.ActualWidth - width) / 2) / width;
        double y = (point.Y - (viewport.ActualHeight - height) / 2) / height;
        if (!clamp && (x < 0 || x > 1 || y < 0 || y > 1))
            return false;
        normalized = new Point(Math.Max(0, Math.Min(1, x)), Math.Max(0, Math.Min(1, y)));
        return true;
    }

    // Send a two-finger drag through the normal touch bridge. Quantize the
    // midpoint and radius in device pixels so rounding cannot cause zoom.
    private static object PanGesture(string phase, Point point, int width)
    {
        double span = Math.Max(16, width - 1);
        double radius = Math.Round(span / 8);
        double mid = Math.Max(radius + 1, Math.Min(span - radius - 1, Math.Round(point.X * span)));
        return new { type = "pinch", phase = phase, x = mid / span, y = point.Y, radius = radius / span };
    }

    private void SendPointer(string phase, Point point)
    {
        if (panning)
        {
            var frame = picture.Source as BitmapSource;
            Enqueue(PanGesture(phase, point, frame == null ? 540 : frame.PixelWidth), phase == "move");
        }
        else if (pinching)
        {
            double radius = Math.Max(.022, Math.Min(.31, .155 + (pinchStart - point.Y) * .85));
            Enqueue(new { type = "pinch", phase = phase, x = pinchCenter.X, y = pinchCenter.Y, radius = radius }, phase == "move");
        }
        else Enqueue(new { type = "touch", phase = phase, id = 0, x = point.X, y = point.Y }, phase == "move");
    }

    private void PressKey(object sender, KeyEventArgs args)
    {
        if (confirmation.IsVisible)
        {
            if (args.Key == Key.Escape)
            {
                CancelClose();
                args.Handled = true;
            }
            return;
        }
        if (document != null)
        {
            if (args.Key == Key.Escape || args.Key == Key.BrowserBack)
            {
                CloseDocument();
                args.Handled = true;
            }
            return;
        }
        if (cardPreview != null) return;
        if (args.Key == Key.F10 || args.SystemKey == Key.F10)
        {
            if (!args.IsRepeat)
            {
                if (controls.IsKeyboardFocusWithin) viewport.Focus();
                else { RevealControls(); pin.Focus(); }
            }
            args.Handled = true;
            return;
        }
        if (args.Key == Key.F11 || (fullscreen && args.Key == Key.Escape))
        {
            if (!args.IsRepeat) ToggleFullscreen();
            args.Handled = true;
            return;
        }
        if (!viewport.IsKeyboardFocusWithin || !CanControl()
            || (Keyboard.Modifiers & (ModifierKeys.Alt | ModifierKeys.Control | ModifierKeys.Windows)) != 0)
            return;
        string key;
        switch (args.Key)
        {
            case Key.Return: key = "Enter"; break;
            case Key.Back: key = "Backspace"; break;
            case Key.Escape:
            case Key.BrowserBack: key = "GoBack"; break;
            case Key.Left: key = "ArrowLeft"; break;
            case Key.Right: key = "ArrowRight"; break;
            case Key.Up: key = "ArrowUp"; break;
            case Key.Down: key = "ArrowDown"; break;
            default: return;
        }
        SendKey(key);
        args.Handled = true;
    }

    private void TypeKey(object sender, TextCompositionEventArgs args)
    {
        if (!CanControl() || string.IsNullOrEmpty(args.Text))
            return;
        foreach (char character in args.Text)
            if (character >= ' ' && character <= '~')
                SendKey(character.ToString());
        args.Handled = true;
    }

    private void SendKey(string key)
    {
        if (CanControl())
            Enqueue(new { type = "key", key = key });
    }

    private bool CanControl()
    {
        return layout.IsEnabled && active != null && active.Playable && active.Socket.State == WebSocketState.Open
            && picture.Source != null;
    }

    private void Enqueue(object value, bool move = false)
    {
        var connection = active;
        if (connection != null && connection.Socket.State == WebSocketState.Open)
            connection.Enqueue(Utf8.GetBytes(json.Serialize(value)), move);
    }

    private void ToggleFullscreen()
    {
        ReleasePointer(lastPoint);
        if (!fullscreen)
        {
            var hwnd = new WindowInteropHelper(this).Handle;
            var monitor = System.Windows.Forms.Screen.FromHandle(hwnd).Bounds;
            previousWindowState = WindowState;
            previousBounds = RestoreBounds;
            wasTopmost = Topmost;
            WindowState = WindowState.Normal;
            WindowStyle = WindowStyle.None;
            ResizeMode = ResizeMode.NoResize;
            Topmost = true;
            if (!SetWindowPos(hwnd, IntPtr.Zero, monitor.Left, monitor.Top, monitor.Width, monitor.Height, 0x0034))
                WindowState = WindowState.Maximized;
            fullscreen = true;
        }
        else
        {
            WindowStyle = WindowStyle.SingleBorderWindow;
            ResizeMode = ResizeMode.CanResize;
            Topmost = wasTopmost;
            if (!previousBounds.IsEmpty)
            {
                Left = previousBounds.Left;
                Top = previousBounds.Top;
                Width = previousBounds.Width;
                Height = previousBounds.Height;
            }
            WindowState = previousWindowState;
            fullscreen = false;
        }
        string text = fullscreen ? "Exit full screen" : "Full screen";
        fullscreenButton.Content = fullscreen ? "\uE73F" : "\uE740";
        fullscreenButton.ToolTip = text + " (F11)";
        AutomationProperties.SetName(fullscreenButton, text);
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int width, int height, uint flags);

    private static ControlTemplate GameControlsTemplate()
    {
        var face = new FrameworkElementFactory(typeof(Border), "Face");
        face.SetValue(Border.CornerRadiusProperty, new CornerRadius(10));
        face.SetValue(Border.BackgroundProperty, new TemplateBindingExtension(Control.BackgroundProperty));
        face.SetValue(Border.BorderBrushProperty, new TemplateBindingExtension(Control.BorderBrushProperty));
        face.SetValue(Border.BorderThicknessProperty, new TemplateBindingExtension(Control.BorderThicknessProperty));
        var content = new FrameworkElementFactory(typeof(ContentPresenter));
        content.SetValue(ContentPresenter.ContentProperty, new TemplateBindingExtension(ContentControl.ContentProperty));
        content.SetValue(FrameworkElement.HorizontalAlignmentProperty, HorizontalAlignment.Center);
        content.SetValue(FrameworkElement.VerticalAlignmentProperty, VerticalAlignment.Center);
        face.AppendChild(content);

        var template = new ControlTemplate(typeof(ToggleButton)) { VisualTree = face };
        template.Triggers.Add(new Trigger
        {
            Property = ToggleButton.IsCheckedProperty, Value = true,
            Setters =
            {
                new Setter(Border.BackgroundProperty, new DynamicResourceExtension("UiTint"), "Face"),
                new Setter(Border.BorderBrushProperty, new DynamicResourceExtension("UiTint"), "Face")
            }
        });
        template.Triggers.Add(new Trigger
        {
            Property = UIElement.IsMouseOverProperty, Value = true,
            Setters = { new Setter(Border.BackgroundProperty, new DynamicResourceExtension("UiSoft"), "Face") }
        });
        template.Triggers.Add(new Trigger
        {
            Property = ButtonBase.IsPressedProperty, Value = true,
            Setters = { new Setter(Border.BackgroundProperty, new DynamicResourceExtension("UiHover"), "Face") }
        });
        template.Triggers.Add(new Trigger
        {
            Property = UIElement.IsKeyboardFocusedProperty, Value = true,
            Setters =
            {
                new Setter(Border.BorderBrushProperty, new DynamicResourceExtension("UiText"), "Face"),
                new Setter(Border.BorderThicknessProperty, new Thickness(2), "Face")
            }
        });
        return template;
    }

    private static Button AddButton(Panel panel, string label, string description)
    {
        var button = new Button
        {
            Content = label,
            FontFamily = new FontFamily("Segoe MDL2 Assets"), FontSize = 16,
            Width = 42, MinHeight = 36, Height = 36, Padding = new Thickness(0),
            Background = Brushes.Transparent, BorderBrush = Brushes.Transparent,
            ToolTip = description, Margin = new Thickness(1, 0, 1, 0),
            IsEnabled = false
        };
        AutomationProperties.SetName(button, description);
        panel.Children.Add(button);
        return button;
    }

    private sealed class VideoPacket
    {
        public readonly byte[] Bytes;
        public readonly long Sequence;
        public VideoPacket(byte[] bytes, long sequence) { Bytes = bytes; Sequence = sequence; }
    }

    private sealed class Message
    {
        public readonly byte[] Bytes;
        public readonly bool Move;
        public Message(byte[] bytes, bool move) { Bytes = bytes; Move = move; }
    }

    private sealed class Connection : IDisposable
    {
        public readonly ClientWebSocket Socket = new ClientWebSocket();
        public readonly Uri Address;
        public readonly CancellationToken Token;
        public readonly WavePlayer Audio = new WavePlayer();
        private readonly CancellationTokenSource cancellation = new CancellationTokenSource();
        private readonly SemaphoreSlim messages = new SemaphoreSlim(0);
        private readonly LinkedList<Message> outgoing = new LinkedList<Message>();
        private int ended;
        public readonly object VideoLock = new object();
        public volatile bool Playable;
        public readonly WindowFrames Frames = new WindowFrames();
        public VideoPacket PendingPacket, SharedFrame;
        public BitmapSource PendingImage;
        public long PendingImageSequence;
        public long StatusSequence;
        public long DisplayedSequence;
        public bool Decoding;
        public bool Drawing;

        public Connection(Uri url)
        {
            Token = cancellation.Token;
            Address = new UriBuilder("ws", url.Host, url.Port, "/play").Uri;
            string origin = "http://127.0.0.1:" + url.Port.ToString(CultureInfo.InvariantCulture);
            Socket.Options.SetRequestHeader("Origin", origin);
            Socket.Options.Proxy = new WebProxy();
        }

        public void Enqueue(byte[] bytes, bool move)
        {
            bool overflow = false;
            lock (outgoing)
            {
                if (Token.IsCancellationRequested) return;
                var message = new Message(bytes, move);
                if (move && outgoing.Last != null && outgoing.Last.Value.Move)
                    outgoing.Last.Value = message;
                else if (outgoing.Count < 128)
                {
                    outgoing.AddLast(message);
                    messages.Release();
                }
                else
                    overflow = !move;
            }
            // Closing releases any held touch on the bridge rather than dropping its release.
            if (overflow) Cancel();
        }

        public async Task SendAsync()
        {
            while (!Token.IsCancellationRequested)
            {
                await messages.WaitAsync(Token).ConfigureAwait(false);
                Message message;
                lock (outgoing)
                {
                    message = outgoing.First.Value;
                    outgoing.RemoveFirst();
                }
                await Socket.SendAsync(new ArraySegment<byte>(message.Bytes), WebSocketMessageType.Text, true, Token)
                    .ConfigureAwait(false);
            }
        }

        public void Cancel()
        {
            if (Interlocked.Exchange(ref ended, 1) != 0) return;
            Playable = false;
            cancellation.Cancel();
            Socket.Abort();
            Audio.Close();
        }

        public void Dispose()
        {
            Cancel();
            lock (outgoing)
            {
                Frames.Dispose();
                Socket.Dispose();
                messages.Dispose();
                cancellation.Dispose();
            }
        }
    }

    private sealed class WavePlayer
    {
        private const uint Done = 1;
        private const int MaxQueuedBytes = 38400; // 200 ms at 48 kHz, stereo PCM16.
        private static readonly int FlagsOffset = Marshal.OffsetOf(typeof(WaveHeader), "Flags").ToInt32();
        private static readonly uint HeaderSize = (uint)Marshal.SizeOf(typeof(WaveHeader));
        private readonly object gate = new object();
        private readonly Queue<Buffer> queued = new Queue<Buffer>();
        private IntPtr wave;
        private int buffered;
        public volatile int Volume = 100;

        // Packets contain a one-byte tag followed by stereo little-endian PCM16.
        // Scale only this game stream, leaving the Windows mixer untouched.
        private static void ScaleSamples(byte[] packet, int percent)
        {
            if (percent == 100) return;
            for (int i = 1; i < packet.Length; i += 2)
            {
                int sample = (short)(packet[i] | packet[i + 1] << 8);
                int scaled = sample * percent / 100;
                packet[i] = (byte)scaled;
                packet[i + 1] = (byte)(scaled >> 8);
            }
        }

        [StructLayout(LayoutKind.Sequential, Pack = 2)]
        private struct WaveFormat
        {
            public ushort Format, Channels;
            public uint Rate, BytesPerSecond;
            public ushort Align, Bits, Extra;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct WaveHeader
        {
            public IntPtr Data;
            public uint Length, Recorded;
            public UIntPtr User;
            public uint Flags, Loops;
            public IntPtr Next;
            public UIntPtr Reserved;
        }

        private sealed class Buffer
        {
            public IntPtr Data, Header;
            public int Size;
        }

        public bool Enabled { get { lock (gate) return wave != IntPtr.Zero; } }

        public bool TryOpen()
        {
            lock (gate)
            {
                if (wave != IntPtr.Zero) return true;
                var format = new WaveFormat { Format = 1, Channels = 2, Rate = 48000, BytesPerSecond = 192000, Align = 4, Bits = 16 };
                IntPtr device;
                if (waveOutOpen(out device, UInt32.MaxValue, ref format, IntPtr.Zero, IntPtr.Zero, 0) != 0)
                    return false;
                wave = device;
                return true;
            }
        }

        public void Enqueue(byte[] packet)
        {
            int size = packet.Length - 1;
            if (size <= 0 || size % 4 != 0 || size > MaxQueuedBytes) return;
            lock (gate)
            {
                if (wave == IntPtr.Zero) return;
                while (queued.Count > 0 && (Marshal.ReadInt32(queued.Peek().Header, FlagsOffset) & Done) != 0)
                    if (!ReleaseFront()) return;
                if (buffered + size > MaxQueuedBytes) return;

                ScaleSamples(packet, Volume);
                var buffer = new Buffer { Size = size };
                bool prepared = false;
                try
                {
                    buffer.Data = Marshal.AllocHGlobal(size);
                    Marshal.Copy(packet, 1, buffer.Data, size);
                    buffer.Header = Marshal.AllocHGlobal((int)HeaderSize);
                    Marshal.StructureToPtr(new WaveHeader { Data = buffer.Data, Length = (uint)size }, buffer.Header, false);
                    prepared = waveOutPrepareHeader(wave, buffer.Header, HeaderSize) == 0;
                    if (prepared && waveOutWrite(wave, buffer.Header, HeaderSize) == 0)
                    {
                        queued.Enqueue(buffer);
                        buffered += size;
                        buffer = null;
                    }
                }
                finally
                {
                    if (buffer != null)
                    {
                        if (prepared) waveOutUnprepareHeader(wave, buffer.Header, HeaderSize);
                        Free(buffer);
                    }
                }
            }
        }

        private bool ReleaseFront()
        {
            var buffer = queued.Peek();
            if (waveOutUnprepareHeader(wave, buffer.Header, HeaderSize) != 0)
                return false;
            queued.Dequeue();
            buffered -= buffer.Size;
            Free(buffer);
            return true;
        }

        private static void Free(Buffer buffer)
        {
            if (buffer.Header != IntPtr.Zero) Marshal.FreeHGlobal(buffer.Header);
            if (buffer.Data != IntPtr.Zero) Marshal.FreeHGlobal(buffer.Data);
        }

        public void Close()
        {
            lock (gate)
            {
                if (wave == IntPtr.Zero) return;
                waveOutReset(wave);
                while (queued.Count > 0)
                    if (!ReleaseFront()) return;
                if (waveOutClose(wave) == 0)
                    wave = IntPtr.Zero;
            }
        }

        [DllImport("winmm.dll")]
        private static extern uint waveOutOpen(out IntPtr wave, uint device, ref WaveFormat format, IntPtr callback, IntPtr instance, uint flags);
        [DllImport("winmm.dll")]
        private static extern uint waveOutPrepareHeader(IntPtr wave, IntPtr header, uint size);
        [DllImport("winmm.dll")]
        private static extern uint waveOutWrite(IntPtr wave, IntPtr header, uint size);
        [DllImport("winmm.dll")]
        private static extern uint waveOutUnprepareHeader(IntPtr wave, IntPtr header, uint size);
        [DllImport("winmm.dll")]
        private static extern uint waveOutReset(IntPtr wave);
        [DllImport("winmm.dll")]
        private static extern uint waveOutClose(IntPtr wave);
    }
}
