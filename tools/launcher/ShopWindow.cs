using System;
using System.Collections.Generic;
using System.Globalization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Threading;

internal sealed class ShopWindow
{
    internal sealed class Event
    {
        public string action { get; set; }
        public string token { get; set; }
        public string error { get; set; }
        public int balance { get; set; }
        public Dictionary<string, int> counts { get; set; }
        public int id { get; set; }
        public int added { get; set; }
        public int count { get; set; }
    }

    private readonly Window dialog;
    private readonly GameWindow owner;
    private readonly SocialHub social;
    private readonly string token;
    private readonly bool offline;
    private readonly TextBox quantity;
    private readonly Button confirm;
    private readonly DispatcherTimer timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(25) };
    private int available, pendingId, previousOrder;
    private bool closed, busy, preview, sized;
    private double fraction;
    private int balance;
    private string receipt;
    internal bool OpenCoins { get; private set; }

    public ShopWindow(GameWindow owner, Event message, SocialHub social)
    {
        this.owner = owner;
        this.social = social;
        token = message.token;
        offline = message.action == "offline-shop";
        using (var stream = typeof(ShopWindow).Assembly.GetManifestResourceStream("ShopWindow.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        dialog.Owner = owner;
        Display.Fit(dialog);
        dialog.MaxHeight = SystemParameters.WorkArea.Height;
        dialog.Icon = owner.Icon;
        quantity = Find<TextBox>("Quantity");
        Find<Image>("CoinArt").Source = ItemIcons.Lookup(0, 1);
        Find<Image>("GemArt").Source = ItemIcons.Lookup(0, 5);
        ItemIcons.Bind(Find<TextBlock>("Balance"), 0, 5, "Gems");
        confirm = Find<Button>("Confirm");
        Text("Mode", offline ? "OFFLINE" : "ONLINE");
        if (offline)
        {
            dialog.Height = Math.Min(496, SystemParameters.WorkArea.Height);
            Find<Button>("All").Content = "1,000";
            Balance(message.balance);
            Text("Allowance", "Add gems to your offline save. No daily limit.");
            Find<Button>("Reload").Visibility = Visibility.Collapsed;
        }
        else
        {
            Find<Button>("FreeTab").Click += delegate { SelectView(false); };
            Find<Button>("PacksTab").Click += delegate { SelectView(true); };
            Find<Border>("Meter").SizeChanged += delegate { UpdateMeter(); };
            var coins = Find<Button>("Coins");
            ItemIcons.Bind(coins, 0, 1, "Coins");
            ItemIcons.Bind(Find<Button>("FreeTab"), 0, 4, "Free gems");
            ItemIcons.Bind(Find<Button>("PacksTab"), 0, 3, "Gem packs");
            coins.Click += delegate { OpenCoins = true; dialog.Close(); };
        }
        Find<Button>("Minus").Click += delegate { Step(-1); };
        Find<Button>("Plus").Click += delegate { Step(1); };
        quantity.TextChanged += delegate { Validate(); };
        Find<Button>("Ten").Click += delegate { quantity.Text = "10"; };
        Find<Button>("Hundred").Click += delegate { quantity.Text = "100"; };
        Find<Button>("All").Click += delegate { quantity.Text = (offline ? Math.Min(1000, available) : available).ToString(CultureInfo.InvariantCulture); };
        Find<Button>("Reload").Click += delegate { Load(); };
        confirm.Click += delegate { Submit(); };
        timer.Tick += delegate
        {
            timer.Stop();
            Text("Feedback", "No confirmation received. Reopen the shop and check your balance.");
            pendingId = available = 0;
            Busy(false);
        };
        dialog.Closing += (sender, e) =>
        {
            if (owner.IsVisible && busy && (pendingId != 0 || !offline && receipt != null))
            {
                e.Cancel = true;
                Text("Feedback", "Waiting for confirmation…");
            }
        };
        dialog.Closed += delegate { closed = true; timer.Stop(); if (!OpenCoins) owner.ShopCommand(token, "close"); };
        dialog.Loaded += delegate { Load(); };
    }

    public void Show() { dialog.ShowDialog(); }
    private T Find<T>(string name) where T : class { return (T)dialog.FindName(name); }
    private void Text(string name, string text) { Find<TextBlock>(name).Text = text; }
    private void Balance(int amount)
    {
        balance = amount;
        if (offline) available = 999999999 - amount;
        Text("Balance", amount.ToString("N0"));
    }

    private void Step(int delta)
    {
        int n;
        if (!int.TryParse(quantity.Text, NumberStyles.None, CultureInfo.InvariantCulture, out n)) n = 0;
        quantity.Text = Math.Max(1, Math.Min(available, n + delta)).ToString(CultureInfo.InvariantCulture);
    }

    private void UpdateMeter()
    {
        Find<Border>("Fill").Width = Find<Border>("Meter").ActualWidth * fraction;
    }

    private void SelectView(bool packs)
    {
        preview = packs;
        Find<TextBlock>("Allowance").Visibility = Find<StackPanel>("Presets").Visibility =
            Find<StackPanel>("Claim").Visibility = confirm.Visibility = packs ? Visibility.Collapsed : Visibility.Visible;
        Find<StackPanel>("Preview").Visibility = packs ? Visibility.Visible : Visibility.Collapsed;
        Text("BalanceLabel", packs ? "Gem packs" : "Free gems");
        Find<Button>("FreeTab").Style = (Style)dialog.FindResource(packs ? "UiQuietButton" : "UiButton");
        Find<Button>("PacksTab").Style = (Style)dialog.FindResource(packs ? "UiButton" : "UiQuietButton");
        Find<ScrollViewer>("ShopScroll").ScrollToHome();
        Validate();
    }

    private void ShowPacks(SocialHub.GemBalance result)
    {
        var rows = Find<StackPanel>("Offers");
        rows.Children.Clear();
        foreach (var pack in result.gem_packs ?? new SocialHub.GemPack[0])
        {
            var row = new DockPanel();
            ItemIcons.Bind(row, 0, 3, pack.gems.ToString("N0") + " gems");
            var price = new TextBlock { Text = result.pack_currency + "  " + (pack.cents / 100m).ToString("N2"),
                FontWeight = FontWeights.SemiBold, Foreground = DesktopTheme.Brush("UiAccent"), VerticalAlignment = VerticalAlignment.Center };
            DockPanel.SetDock(price, Dock.Right);
            row.Children.Add(price);
            row.Children.Add(new TextBlock { Text = "◇   " + pack.gems.ToString("N0") + " gems", FontWeight = FontWeights.SemiBold, FontSize = 16 });
            rows.Children.Add(new Border { Background = DesktopTheme.Brush("UiField"), Child = row,
                CornerRadius = new CornerRadius(10), Padding = new Thickness(15,13,15,13), Margin = new Thickness(0,0,0,6) });
        }
        Find<FrameworkElement>("Tabs").Visibility = rows.Children.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
        if (!sized)
        {
            dialog.Height = Math.Min(rows.Children.Count > 0 ? 620 : 540, SystemParameters.WorkArea.Height);
            sized = true;
        }
        Text("Heading", "Gem Shop");
        SelectView(rows.Children.Count > 0 && preview);
    }

    private void Busy(bool value)
    {
        busy = value;
        quantity.IsEnabled = Find<Button>("Reload").IsEnabled = Find<Button>("Coins").IsEnabled = !busy;
        Validate();
    }

    private int Validate()
    {
        int n;
        bool valid = int.TryParse(quantity.Text.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out n) &&
            n > 0 && n <= available;
        confirm.IsEnabled = !busy && valid && !preview;
        Find<Button>("Plus").IsEnabled = !busy && n < available;
        Find<Button>("Minus").IsEnabled = !busy && n > 1;
        Find<FrameworkElement>("Tabs").IsEnabled = !busy;
        Text("Projected", busy ? "" : valid ? "Balance after claim   " + ((long)balance + n).ToString("N0")
            : available > 0 ? "Choose 1 to " + available.ToString("N0") : offline ? "Limit reached" : "");
        Find<Button>("Ten").IsEnabled = !busy && available >= 10;
        Find<Button>("Hundred").IsEnabled = !busy && available >= 100;
        Find<Button>("All").IsEnabled = !busy && available > 0;
        return confirm.IsEnabled ? n : 0;
    }

    private async void Load()
    {
        if (busy) return;
        if (offline) { Validate(); return; }
        available = 0;
        Busy(true);
        Text("Feedback", "Checking your allowance…");
        try
        {
            if (social == null) throw new InvalidOperationException("Connect to your game server first.");
            var result = await social.Gems(0, null);
            if (closed) return;
            Apply(result);
            Text("Feedback", "");
        }
        catch (Exception e) { Text("Feedback", e.Message); }
        finally { Busy(false); }
    }

    private void Apply(SocialHub.GemBalance result)
    {
        Find<Button>("Coins").Visibility = result.coins_enabled ? Visibility.Visible : Visibility.Collapsed;
        Balance(result.balance);
        available = result.enabled ? Math.Min(result.remaining, Math.Max(0, 999999999 - result.balance)) : 0;
        Find<StackPanel>("Order").Visibility = available > 0 ? Visibility.Visible : Visibility.Collapsed;
        Find<Border>("Unavailable").Visibility = available == 0 ? Visibility.Visible : Visibility.Collapsed;
        Text("Why", !result.enabled ? "The server administrator sets the free gem allowance."
            : result.remaining == 0 ? "You’ve claimed all your gems for this period. Refresh after the reset to claim again."
            : "Your gem balance is full.");
        confirm.Content = available > 0 ? "Claim free gems" : result.enabled && result.remaining == 0 ? "Claimed" : "Unavailable";
        Text("Allowance", result.enabled
            ? string.Format("{0:N0} of {1:N0} left {2}", result.remaining, result.limit,
                result.period == "day" ? "today" : "this " + result.period)
            : "Free gems are disabled on this server.");
        ShowPacks(result);
        fraction = result.enabled && result.limit > 0 ? (double)result.remaining / result.limit : 0;
        Find<Border>("Meter").Visibility = result.enabled ? Visibility.Visible : Visibility.Collapsed;
        UpdateMeter();
        var reset = Find<TextBlock>("Reset");
        reset.Visibility = result.enabled ? Visibility.Visible : Visibility.Collapsed;
        if (result.enabled)
            reset.Text = "Resets " + DateTimeOffset.FromUnixTimeSeconds(result.reset).LocalDateTime.ToString("g");
    }

    private async void Submit()
    {
        int amount = Validate();
        if (amount <= 0) return;
        Busy(true);
        Text("Feedback", "Updating balance…");
        if (offline)
        {
            pendingId = 5;
            timer.Start();
            owner.ShopCommand(token, "buy", pendingId, amount);
            return;
        }
        try
        {
            // Retry the same order after a transport failure without granting twice.
            if (receipt == null || previousOrder != amount) receipt = Guid.NewGuid().ToString("N");
            previousOrder = amount;
            var result = await social.Gems(amount, receipt);
            receipt = null;
            if (closed) return;
            Apply(result);
            owner.ShopCommand(token, "refresh");
            Text("Feedback", "Added " + amount.ToString("N0") + " to your gem balance.");
            quantity.Text = "1";
        }
        catch (Exception e) { Text("Feedback", e.Message); }
        finally { Busy(false); }
    }

    public void Receive(Event message)
    {
        if (closed || message.token != token) return;
        if (message.action == "error") Text("Feedback", message.error);
        else if (offline && message.action == "purchased" && pendingId != 0 && message.id == pendingId)
        {
            Balance(message.count);
            quantity.Text = "1";
            Text("Feedback", string.Format("Added {0:N0} · You now have {1:N0}.", message.added, message.count));
        }
        else return;
        timer.Stop();
        pendingId = 0;
        Busy(false);
    }
}
