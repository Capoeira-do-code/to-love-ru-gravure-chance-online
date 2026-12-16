using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;

internal sealed class OfflineProfile
{
    internal sealed class Item : INotifyPropertyChanged
    {
        public int id { get; set; }
        public string name { get; set; }
        public int count { get; set; }
        public System.Windows.Media.ImageSource Icon { get { return ItemIcons.Lookup(0, id); } }
        public int Maximum;
        private string value;
        public string Value
        {
            get { return value ?? count.ToString(CultureInfo.InvariantCulture); }
            set
            {
                if (this.value == value) return;
                this.value = value;
                if (PropertyChanged != null) PropertyChanged(this, new PropertyChangedEventArgs(null));
            }
        }
        public int Amount
        {
            get
            {
                int n;
                return int.TryParse(Value.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out n) && n <= Maximum ? n : -1;
            }
        }
        public bool Changed { get { return Amount != count; } }
        public bool CanAdd { get { return Amount < Maximum; } }
        public bool CanRemove { get { return Amount != 0; } }
        public string Description
        {
            get
            {
                return "#" + id + (Amount < 0 ? "   ·   Invalid quantity" : Changed ? "   ·   Was " + count : "");
            }
        }
        public event PropertyChangedEventHandler PropertyChanged;
    }

    private sealed class Stage
    {
        public int id { get; set; }
        public string name { get; set; }
        public bool cleared { get; set; }
        public string Label { get { return id == 0 ? name : (cleared ? "✓  " : "") + name + "  ·  " + id; } }
    }

    private sealed class Profile
    {
        public string version { get; set; }
        public Item[] items { get; set; }
        public Stage[] stages { get; set; }
        public Stage[] levels { get; set; }
        public int level { get; set; }
        public int activeStage { get; set; }
        public int nextLevel { get; set; }
        public int stage { get; set; }
        public int max { get; set; }
        public int cleared { get; set; }
        public int lastStage { get; set; }
        public bool pending { get; set; }
        public bool unlockAll { get; set; }
        public int totalStages { get; set; }
        public bool snapshot { get; set; }
        public string error { get; set; }
    }

    private readonly Window dialog;
    private readonly Func<string, string, Task<string>> run;
    private readonly JavaScriptSerializer json = new JavaScriptSerializer();
    private Profile data;
    private ListCollectionView rows;
    private bool busy;
    private bool closingApproved;
    private Action<bool> answer;
    private IInputElement previousFocus;
    private readonly ComboBox stage, level;
    private readonly Button restart, unlock;
    public Action<Window> OpenCollection { get; set; }
    public Action<string> OpenLibrary { get; set; }
    public Func<bool, string, IProgress<string>, Task<string>> TransferSave { get; set; }
    public event Action Closed;
    public bool Restart { get; private set; }
    public void SetIdentity(string label, ImageSource portrait)
    {
        var title = Find<TextBlock>("PlayerName");
        var picture = Find<ImageBrush>("PlayerImage");
        title.Text = string.IsNullOrWhiteSpace(label) ? "Local player" : label;
        if (picture.ImageSource != portrait)
        {
            picture.ImageSource = portrait;
            Find<TextBlock>("PortraitPlaceholder").Visibility = portrait == null ? Visibility.Visible : Visibility.Collapsed;
        }
    }
    private int StageId { get { return stage.SelectedValue is int ? (int)stage.SelectedValue : 0; } }
    private int LevelId { get { return level.SelectedValue is int ? (int)level.SelectedValue : 0; } }
    private bool ProgressChanged { get { return StageId != data.stage || LevelId != data.level; } }
    private readonly TextBox search;
    private readonly ListBox inventory;
    private readonly CheckBox edited, owned;
    private readonly TextBlock status;
    private readonly Button save;

    public OfflineProfile(Window owner, Func<string, string, Task<string>> run)
    {
        this.run = run;
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("OfflineProfile.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        dialog.Owner = owner;
        using (var cover = Assembly.GetExecutingAssembly().GetManifestResourceStream("Meguro.jpg"))
            if (cover != null) Find<ImageBrush>("Cover").ImageSource = LauncherSettings.ReadArtwork(cover, 1280);
        dialog.SizeChanged += delegate { Layout(); };
        stage = Find<ComboBox>("Stage");
        level = Find<ComboBox>("Level");
        unlock = Find<Button>("UnlockAll");
        unlock.Click += async delegate { await ToggleUnlock(); };
        Find<Button>("CancelUnlock").Click += delegate { Answer(false); };
        Find<Button>("ScheduleUnlock").Click += delegate { Answer(true); };
        restart = Find<Button>("Restart");
        restart.Visibility = owner is GameWindow ? Visibility.Visible : Visibility.Collapsed;
        restart.Click += async delegate
        {
            if (save.IsEnabled && !await Save()) return;
            if (busy || data == null || ProgressChanged || data.items.Any(i => i.Changed)) return;
            Restart = true;
            dialog.Close();
        };
        level.SelectionChanged += delegate { Changes(); };
        Find<Button>("NextLevel").Click += delegate { if (data != null) level.SelectedValue = data.nextLevel; };
        search = Find<TextBox>("Search");
        edited = Find<CheckBox>("Edited");
        owned = Find<CheckBox>("Owned");
        inventory = Find<ListBox>("Inventory");
        ItemIcons.Attach<Item>(inventory, i => 0, i => i.id, i => i.name + "  ·  #" + i.id);
        status = Find<TextBlock>("Status");
        save = Find<Button>("Save");
        Find<Button>("ExportSave").Click += delegate { ChooseSave(false); };
        Find<Button>("ImportSave").Click += delegate { ChooseSave(true); };
        var collection = Find<Button>("Collection");
        collection.Click += delegate { if (!busy && OpenCollection != null) OpenCollection(dialog); };
        Find<Button>("ReadStory").Click += delegate { OpenLibrary("story"); };
        Find<Button>("PhotoMode").Click += delegate { OpenLibrary("studio"); };
        Find<Button>("MyPhotos").Click += delegate { OpenLibrary("gallery"); };
        Find<Button>("Advanced").Click += delegate { OpenLibrary("advanced"); };
        dialog.Closed += delegate { if (Closed != null) Closed(); };
        dialog.Loaded += async delegate
        {
            if (OpenCollection != null) collection.Visibility = Visibility.Visible;
            if (OpenLibrary != null) Find<StackPanel>("Library").Visibility = Visibility.Visible;
            if (TransferSave != null && !(owner is GameWindow)) Find<StackPanel>("SaveTransfer").Visibility = Visibility.Visible;
            if (owner != null && DesktopTheme.OfflinePlaySeconds > 0)
                Find<TextBlock>("Played").Text = DesktopTheme.PlayTime(DesktopTheme.OfflinePlaySeconds);
            Layout();
            await Refresh(null);
        };
        dialog.Closing += (s, e) =>
        {
            if (closingApproved) return;
            if (busy) { e.Cancel = true; return; }
            if (answer != null) { e.Cancel = true; Answer(false); return; }
            if (!HasChanges) return;
            e.Cancel = true;
            Discard(delegate { closingApproved = true; dialog.Close(); });
        };
        Find<Button>("Close").Click += delegate { dialog.Close(); };
        Find<Button>("Reload").Click += delegate { Discard(async delegate { await Refresh(null); }); };
        Find<Button>("UndoStage").Click += delegate { stage.SelectedIndex = level.SelectedIndex = 0; };
        search.TextChanged += delegate { Filter(); };
        Find<Button>("ClearSearch").Click += delegate { search.Clear(); search.Focus(); };
        Find<Button>("ShowAll").Click += delegate
        {
            owned.IsChecked = edited.IsChecked = false;
            search.Clear();
            Filter();
            search.Focus();
        };
        edited.Click += delegate { Filter(); };
        owned.Click += delegate { Filter(); };
        // Keep the text box in place if its current value temporarily matches
        // the saved number while typing. Refilter once focus leaves the list.
        inventory.IsKeyboardFocusWithinChanged += delegate
        {
            if (!busy && edited.IsChecked == true && !inventory.IsKeyboardFocusWithin) Filter();
        };
        stage.SelectionChanged += delegate { Changes(); };
        inventory.AddHandler(Button.ClickEvent, new RoutedEventHandler(ChangeQuantity));
        save.Click += async delegate { await Save(); };
        dialog.PreviewKeyDown += async (s, e) =>
        {
            if (Find<Grid>("ConfirmUnlock").IsVisible)
            {
                if (e.Key == Key.Escape) { e.Handled = true; Answer(false); }
                return;
            }
            if (e.Key == Key.Escape && !stage.IsDropDownOpen && !level.IsDropDownOpen) { e.Handled = true; dialog.Close(); }
            if (Keyboard.Modifiers != ModifierKeys.Control) return;
            if (e.Key == Key.F) { e.Handled = true; search.Focus(); search.SelectAll(); }
            if (e.Key == Key.S && save.IsEnabled) { e.Handled = true; await Save(); }
        };
    }

    public void Show()
    {
        Display.Fit(dialog);
        var owner = dialog.Owner;
        if (owner != null && !(owner is GameWindow))
        {
            EventHandler finish = delegate { dialog.Close(); };
            owner.Closed += finish;
            dialog.Closed += delegate { owner.Closed -= finish; };
            dialog.ShowInTaskbar = true;
        }
        dialog.Show();
        if (!(owner is GameWindow)) dialog.Owner = null;
    }
    public void Activate()
    {
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
    }
    private T Find<T>(string name) where T : class { return (T)dialog.FindName(name); }

    private void Layout()
    {
        bool narrow = dialog.ActualWidth < 850;
        bool shortWindow = dialog.ActualHeight < 740;
        double margin = narrow || shortWindow ? 12 : 20;
        Find<Grid>("Header").Height = shortWindow ? 84 : 116;
        Find<DockPanel>("HeaderContent").Margin = new Thickness(margin, 0, margin, 0);
        var portrait = Find<Grid>("Portrait");
        portrait.Height = portrait.Width = narrow || shortWindow ? 50 : 68;
        Find<TextBlock>("PlayerName").FontSize = narrow ? 19 : 25;
        Find<StackPanel>("PlayTime").Visibility = !narrow && !shortWindow && Find<TextBlock>("Played").Text.Length != 0
            ? Visibility.Visible : Visibility.Collapsed;
        Find<TextBlock>("InventoryIcon").Visibility = dialog.ActualWidth < 760 ? Visibility.Collapsed : Visibility.Visible;
        foreach (var name in new[] { "Collection", "ReadStory", "PhotoMode", "MyPhotos", "Advanced" })
        {
            var button = Find<Button>(name);
            button.Height = shortWindow ? 58 : 68;
            button.Width = narrow ? (name == "PhotoMode" ? 98 : 84) : dialog.ActualWidth < 950 ? 101 : 115;
            button.FontSize = narrow ? 12 : 13;
        }
        Find<Grid>("Body").Margin = new Thickness(margin, shortWindow ? 8 : 14, margin, margin);
        Find<DockPanel>("ProfileInfo").Margin = new Thickness(margin, shortWindow ? 8 : 14, margin, 0);
        Find<TextBlock>("OriginIcon").Visibility = Find<TextBlock>("Origin").Visibility =
            dialog.ActualWidth < 760 && Find<StackPanel>("SaveTransfer").IsVisible
            ? Visibility.Collapsed : Visibility.Visible;
        Find<Border>("ProgressPanel").Margin = new Thickness(0, 0, narrow ? 10 : 16, 0);
        Find<Border>("Footer").Padding = new Thickness(margin, shortWindow ? 8 : 13, margin, shortWindow ? 8 : 13);
    }

    internal async void RefreshAfterClubEdit()
    {
        if (!dialog.IsVisible || busy || answer != null || data == null) return;
        if (HasChanges)
        {
            status.Text = "Player Club updated this save. Reload before editing it again.";
            return;
        }
        await Refresh(null);
    }

    private bool HasChanges
    {
        get { return data != null && (data.items.Any(i => i.Changed) || ProgressChanged); }
    }

    private void Discard(Action proceed)
    {
        if (!HasChanges) { proceed(); return; }
        Confirm("Discard changes?", "Your saved profile will stay as it is. Any edits you haven't saved will be lost.",
            "Discard changes", "\uE7A7", confirmed => { if (confirmed) proceed(); });
    }

    private async void ChooseSave(bool import)
    {
        if (TransferSave == null || busy || answer != null) return;
        if (HasChanges)
        {
            status.Text = "Save your edits or reload the profile before transferring a save.";
            return;
        }
        try
        {
            Microsoft.Win32.FileDialog picker = import
                ? (Microsoft.Win32.FileDialog)new Microsoft.Win32.OpenFileDialog { CheckFileExists = true }
                : new Microsoft.Win32.SaveFileDialog {
                    FileName = "To Love Ru - " + DateTime.Now.ToString("yyyy-MM-dd HHmm", CultureInfo.InvariantCulture),
                    OverwritePrompt = true
                };
            picker.Title = import ? "Import offline save" : "Export offline save";
            picker.Filter = "To Love Ru offline save (*.tlrsave)|*.tlrsave";
            picker.DefaultExt = ".tlrsave";
            if (picker.ShowDialog(dialog) != true) return;
            if (!import) { await Transfer(false, picker.FileName); return; }
            Confirm("Replace your offline save?",
                System.IO.Path.GetFileName(picker.FileName) +
                "\n\nImport only a backup you trust. It contains the offline Android device, game progress, cards, Player Club profile, play time and gameplay preferences." +
                "\n\nYour current save will be backed up in offline-backups before replacement. Online accounts stay unchanged.",
                "Import save", "\uE896", async yes => { if (yes) await Transfer(true, picker.FileName); });
        }
        catch (Exception ex) { status.Text = ex.Message; }
    }

    private async Task Transfer(bool import, string path)
    {
        if (busy) return;
        busy = true;
        Find<DockPanel>("Editor").IsEnabled = false;
        Find<TextBlock>("StateIcon").Text = "\uE895";
        status.Text = import ? "Checking offline save…" : "Preparing offline save…";
        string result;
        bool running = true;
        try
        {
            result = await TransferSave(import, path, new Progress<string>(message => { if (running) status.Text = message; }));
        }
        catch (Exception ex)
        {
            status.Text = ex.Message;
            Find<TextBlock>("StateIcon").Text = "\uE783";
            return;
        }
        finally
        {
            running = busy = false;
            Find<DockPanel>("Editor").IsEnabled = true;
        }
        if (import)
        {
            data = null;
            rows = null;
            stage.ItemsSource = level.ItemsSource = null;
            inventory.ItemsSource = null;
            Find<TextBox>("Coins").DataContext = null;
            if (!await Refresh(null))
                result += " " + status.Text;
        }
        status.Text = result;
        Find<TextBlock>("StateIcon").Text = "\uE73E";
    }

    private void ChangeQuantity(object sender, RoutedEventArgs args)
    {
        var button = args.OriginalSource as Button;
        var item = button == null ? null : button.DataContext as Item;
        if (busy || item == null) return;
        int n = item.Amount < 0 ? item.count : item.Amount;
        switch (button.Tag as string)
        {
            case "plus": n = n < item.Maximum ? n + 1 : n; break;
            case "minus": n = Math.Max(0, n - 1); break;
            case "remove": n = 0; break;
            case "undo": n = item.count; break;
            default: return;
        }
        item.Value = n.ToString(CultureInfo.InvariantCulture);
        if (edited.IsChecked == true && !item.Changed) Filter();
    }

    private void Filter()
    {
        if (rows == null) return;
        string term = search.Text.Trim();
        Find<TextBlock>("Placeholder").Visibility = search.Text.Length == 0 ? Visibility.Visible : Visibility.Hidden;
        Find<Button>("ClearSearch").Visibility = search.Text.Length > 0 ? Visibility.Visible : Visibility.Collapsed;
        rows.Filter = row =>
        {
            var item = (Item)row;
            // Use the saved count so zeroing a quantity never hides its undo button.
            return (owned.IsChecked != true || item.count > 0) && (edited.IsChecked != true || item.Changed) &&
                (term.Length == 0 || item.id.ToString().Contains(term) || item.name.IndexOf(term, StringComparison.OrdinalIgnoreCase) >= 0);
        };
        Find<TextBlock>("Count").Text = rows.Count.ToString(CultureInfo.CurrentCulture);
        Find<StackPanel>("Empty").Visibility = rows.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
        Find<TextBlock>("EmptyMessage").Text = edited.IsChecked == true && owned.IsChecked != true && term.Length == 0
            ? "No unsaved item changes" : "No matching items";
    }

    private void Changes()
    {
        if (busy || data == null) return;
        int total = data.items.Count(i => i.Changed) + (StageId != data.stage ? 1 : 0) + (LevelId != data.level ? 1 : 0);
        bool invalid = data.items.Any(i => i.Amount < 0);
        unlock.IsEnabled = data.totalStages > 0 && total == 0;
        unlock.ToolTip = total > 0 ? "Save or undo your edits before unlocking everything." :
            data.unlockAll ? "Cancel the unlock and keep your previous settings." :
            "Unlock all offline stages and restore missing items on the next launch.";
        save.IsEnabled = total > 0 && !invalid;
        restart.IsEnabled = save.IsEnabled || (!invalid && data.pending);
        restart.Content = save.IsEnabled ? "Save & restart" : "Restart game";
        Find<Button>("UndoStage").IsEnabled = StageId > 0 || LevelId > 0;
        Find<TextBlock>("StateIcon").Text = invalid ? "\uE783" : total > 0 ? "\uE70F" : data.pending ? "\uE73E" : "\uE946";
        Find<TextBlock>("StateIcon").SetResourceReference(TextBlock.ForegroundProperty, invalid ? "UiDanger" : "UiAccent");
        status.Text = data.unlockAll ? (data.activeStage != 0 ? "Finish or abandon your quest, then restart to unlock all." :
            "Unlock all is scheduled for the next offline launch.") :
            invalid ? "Use whole numbers from 0 to " + data.max + "." :
            total > 0 ? total + (total == 1 ? " change" : " changes") + " · Applies next time you play offline." :
            data.activeStage != 0 ? "Finish or abandon your active quest before using skips." :
            data.pending ? "Saved for the next offline launch." : "Enter a quantity or use + and −. Set it to zero to remove an item.";
    }

    // Keep confirmations inside this editor so other sessions stay usable.
    private void Confirm(string title, string details, string caption, string icon, Action<bool> completed)
    {
        previousFocus = Keyboard.FocusedElement;
        answer = completed;
        Find<TextBlock>("ConfirmHeading").Text = title;
        Find<TextBlock>("UnlockDetails").Text = details;
        Find<TextBlock>("ConfirmIcon").Text = icon;
        Find<Button>("ScheduleUnlock").Content = caption;
        Find<DockPanel>("Editor").IsEnabled = false;
        Find<Grid>("ConfirmUnlock").Visibility = Visibility.Visible;
        Find<Button>("CancelUnlock").Focus();
    }

    private void Answer(bool confirmed)
    {
        if (answer == null) return;
        var completed = answer;
        answer = null;
        Find<Grid>("ConfirmUnlock").Visibility = Visibility.Collapsed;
        Find<DockPanel>("Editor").IsEnabled = true;
        if (previousFocus != null && dialog.IsActive) Keyboard.Focus(previousFocus);
        previousFocus = null;
        completed(confirmed);
    }

    private async Task ToggleUnlock()
    {
        if (busy || data == null || !unlock.IsEnabled) return;
        if (data.unlockAll)
        {
            await Refresh(json.Serialize(new { version = data.version, unlockAll = false }));
            return;
        }
        string details = "On the next offline launch, complete the tutorial and all " + data.totalStages +
            " battle and story stages, including events. This replaces selected skips. Cleared stages are permanent and give no XP or battle rewards.\n\n" +
            "Restore missing items from the " + data.items.Length + " editable types and all removed wardrobe pieces. Your cards, higher quantities, gems and online progress stay unchanged.\n\n" +
            "Finish or abandon any active quest before restarting.";
        Confirm("Unlock all offline content?", details, "Schedule unlock", "\uE785", async confirmed =>
        {
            if (confirmed && !busy && data != null && !data.unlockAll && unlock.IsEnabled)
                await Refresh(json.Serialize(new { version = data.version, unlockAll = true }));
        });
    }

    private async Task<bool> Save()
    {
        if (!save.IsEnabled || data == null || busy) return false;
        var payload = new Dictionary<string, object> {
            { "version", data.version },
            { "items", data.items.Where(i => i.Changed).ToDictionary(i => i.id.ToString(CultureInfo.InvariantCulture), i => i.Amount) }
        };
        if (ProgressChanged)
        {
            var choices = new List<string>();
            if (StageId > 0) choices.Add("Open story  ·  " + ((Stage)stage.SelectedItem).Label);
            if (LevelId > 0) choices.Add("Clear through  ·  " + ((Stage)level.SelectedItem).Label);
            if (choices.Count > 0)
            {
                var response = new TaskCompletionSource<bool>();
                Confirm("Advance offline progress?", string.Join("\n", choices) +
                    "\n\nOn your next offline launch, earlier stages and the tutorial will be permanently cleared without battle rewards. " +
                    "Finish or abandon an active quest first.", "Save changes", "\uE893", response.SetResult);
                if (!await response.Task) return false;
            }
            payload["stage"] = StageId;
            payload["level"] = LevelId;
        }
        return await Refresh(json.Serialize(payload));
    }

    private async Task<bool> Refresh(string request)
    {
        if (busy) return false;
        busy = true;
        Find<Button>("Collection").IsEnabled = false;
        restart.IsEnabled = unlock.IsEnabled = false;
        Find<Grid>("Body").IsEnabled = save.IsEnabled = Find<Button>("Reload").IsEnabled = Find<Button>("Close").IsEnabled = false;
        status.Text = request == null ? "Reading game data…" : "Saving offline changes…";
        string error = null;
        try
        {
            var result = json.Deserialize<Profile>(await run(request == null ? "list" : "save", request));
            if (!string.IsNullOrEmpty(result.error)) throw new InvalidOperationException(result.error);
            if (result.items == null || result.stages == null || result.levels == null || result.max <= 0 || string.IsNullOrEmpty(result.version))
                throw new InvalidOperationException("The offline profile is incomplete. Check your game files.");
            data = result;
            Find<AccessText>("UnlockLabel").Text = data.unlockAll ? "Cancel _unlock" : "_Unlock all";
            Find<TextBlock>("UnlockIcon").Text = data.unlockAll ? "\uE7A7" : "\uE785";
            System.Windows.Automation.AutomationProperties.SetName(unlock,
                data.unlockAll ? "Cancel offline unlock" : "Unlock all offline content");
            foreach (var item in data.items)
            {
                item.Maximum = result.max;
                item.PropertyChanged += delegate
                {
                    Changes();
                    if (edited.IsChecked == true && !inventory.IsKeyboardFocusWithin) Filter();
                };
            }
            rows = new ListCollectionView(data.items);
            inventory.ItemsSource = rows;
            stage.ItemsSource = new[] { new Stage { name = "Keep current story" } }.Concat(result.stages);
            stage.SelectedValue = result.stage;
            level.ItemsSource = new[] { new Stage { name = "No battle skip" } }.Concat(result.levels);
            level.SelectedValue = result.level;
            Find<Button>("NextLevel").IsEnabled = result.nextLevel != 0;
            Find<TextBox>("Coins").DataContext = result.items.FirstOrDefault(i => i.id == 1);
            owned.IsChecked = edited.IsChecked = false;
            Find<TextBlock>("Origin").Text = dialog.Owner is GameWindow ? "Last saved values · Restart offline play to apply changes." :
                data.snapshot ? "Local save · Changes apply on your next offline launch."
                : "Close an offline session to refresh your progress.";
            var bar = Find<ProgressBar>("StageBar");
            bool measured = data.snapshot || data.cleared > 0;
            bar.Maximum = Math.Max(1, data.totalStages);
            bar.Value = data.cleared;
            Find<TextBlock>("Percent").Text = measured && data.totalStages > 0
                ? (100.0 * data.cleared / data.totalStages).ToString("0") + "%" : "";
            Find<TextBlock>("StageInfo").Text = measured ? data.cleared + " of " + data.totalStages + " stages cleared" : "No saved progress yet";
            var last = data.stages.Concat(data.levels).FirstOrDefault(s => s.id == data.lastStage);
            var latest = Find<TextBlock>("LastStage");
            latest.Text = last == null ? "Stage #" + data.lastStage : last.name;
            Find<Border>("Recent").Visibility = data.lastStage > 0 ? Visibility.Visible : Visibility.Collapsed;
            Filter();
        }
        catch (Exception failure) { error = failure.Message; }
        finally
        {
            busy = false;
            Find<Button>("Collection").IsEnabled = true;
            Find<Grid>("Body").IsEnabled = data != null && !data.unlockAll;
            Find<Button>("Close").IsEnabled = Find<Button>("Reload").IsEnabled = true;
            Changes();
            if (error != null) status.Text = error;
        }
        return error == null;
    }
}
