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
    private readonly ComboBox stage, level;
    private readonly Button restart, unlock;
    public Action<Window> OpenCollection { get; set; }
    public bool Restart { get; private set; }
    private int StageId { get { return stage.SelectedValue is int ? (int)stage.SelectedValue : 0; } }
    private int LevelId { get { return level.SelectedValue is int ? (int)level.SelectedValue : 0; } }
    private bool ProgressChanged { get { return StageId != data.stage || LevelId != data.level; } }
    private readonly TextBox search;
    private readonly ListBox inventory;
    private readonly CheckBox edited;
    private readonly TextBlock status;
    private readonly Button save;

    public OfflineProfile(Window owner, Func<string, string, Task<string>> run)
    {
        this.run = run;
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("OfflineProfile.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        dialog.Owner = owner;
        stage = Find<ComboBox>("Stage");
        level = Find<ComboBox>("Level");
        unlock = Find<Button>("UnlockAll");
        unlock.Click += async delegate { await ToggleUnlock(); };
        Find<Button>("CancelUnlock").Click += delegate { UnlockPrompt(false); };
        Find<Button>("ScheduleUnlock").Click += async delegate
        {
            UnlockPrompt(false);
            if (!busy && data != null && !data.unlockAll && unlock.IsEnabled)
                await Refresh(json.Serialize(new { version = data.version, unlockAll = true }));
        };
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
        inventory = Find<ListBox>("Inventory");
        ItemIcons.Attach<Item>(inventory, i => 0, i => i.id, i => i.name + "  ·  #" + i.id);
        status = Find<TextBlock>("Status");
        save = Find<Button>("Save");
        var collection = Find<Button>("Collection");
        collection.Click += delegate { if (!busy && OpenCollection != null) OpenCollection(dialog); };
        dialog.Loaded += async delegate
        {
            if (OpenCollection != null) collection.Visibility = Visibility.Visible;
            await Refresh(null);
        };
        dialog.Closing += (s, e) => e.Cancel = busy || !Discard();
        Find<Button>("Close").Click += delegate { dialog.Close(); };
        Find<Button>("Reload").Click += async delegate { if (Discard()) await Refresh(null); };
        Find<Button>("UndoStage").Click += delegate { stage.SelectedIndex = level.SelectedIndex = 0; };
        search.TextChanged += delegate { Filter(); };
        edited.Click += delegate { Filter(); };
        stage.SelectionChanged += delegate { Changes(); };
        inventory.AddHandler(Button.ClickEvent, new RoutedEventHandler(ChangeQuantity));
        save.Click += async delegate { await Save(); };
        dialog.PreviewKeyDown += async (s, e) =>
        {
            if (Find<Grid>("ConfirmUnlock").IsVisible)
            {
                if (e.Key == Key.Escape) { e.Handled = true; UnlockPrompt(false); }
                return;
            }
            if (e.Key == Key.Escape && !stage.IsDropDownOpen && !level.IsDropDownOpen) { e.Handled = true; dialog.Close(); }
            if (Keyboard.Modifiers != ModifierKeys.Control) return;
            if (e.Key == Key.F) { e.Handled = true; search.Focus(); search.SelectAll(); }
            if (e.Key == Key.S && save.IsEnabled) { e.Handled = true; await Save(); }
        };
    }

    public void Show() { dialog.ShowDialog(); }
    private T Find<T>(string name) where T : class { return (T)dialog.FindName(name); }

    private bool Discard()
    {
        return data == null || (!data.items.Any(i => i.Changed) && !ProgressChanged) ||
            MessageBox.Show(dialog, "Discard your unsaved changes?", "Offline profile",
                MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) == MessageBoxResult.Yes;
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
        rows.Filter = row =>
        {
            var item = (Item)row;
            return (edited.IsChecked != true || item.Changed) &&
                (term.Length == 0 || item.id.ToString().Contains(term) || item.name.IndexOf(term, StringComparison.OrdinalIgnoreCase) >= 0);
        };
        Find<TextBlock>("Count").Text = "Inventory · " + rows.Count;
        Find<TextBlock>("Empty").Visibility = rows.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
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
        status.Text = data.unlockAll ? (data.activeStage != 0 ? "Finish or abandon your quest, then restart to unlock all." :
            "Unlock all is scheduled for the next offline launch.") :
            invalid ? "Use whole numbers from 0 to " + data.max + "." :
            total > 0 ? total + (total == 1 ? " change" : " changes") + " · Applies next time you play offline." :
            data.activeStage != 0 ? "Finish or abandon your active quest before using skips." :
            data.pending ? "Saved for the next offline launch." : "Use + or −, or enter a quantity. Zero removes the item.";
    }

    private void UnlockPrompt(bool visible)
    {
        Find<DockPanel>("Editor").IsEnabled = !visible;
        Find<Grid>("ConfirmUnlock").Visibility = visible ? Visibility.Visible : Visibility.Collapsed;
        if (visible) Find<Button>("CancelUnlock").Focus();
        else unlock.Focus();
    }

    private async Task ToggleUnlock()
    {
        if (busy || data == null || !unlock.IsEnabled) return;
        if (data.unlockAll)
        {
            await Refresh(json.Serialize(new { version = data.version, unlockAll = false }));
            return;
        }
        Find<TextBlock>("UnlockDetails").Text = "On the next offline launch, complete the tutorial and all " + data.totalStages +
            " battle and story stages, including events. This replaces selected skips. Cleared stages are permanent and give no XP or battle rewards.\n\n" +
            "Restore missing items from the " + data.items.Length + " editable types. Your cards, higher quantities, gems and online progress stay unchanged.\n\n" +
            "Finish or abandon any active quest before restarting.";
        UnlockPrompt(true);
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
            if (choices.Count > 0 && MessageBox.Show(dialog, string.Join("\n", choices) +
                "\n\nThis permanently completes earlier stages, including the tutorial, without battle rewards. " +
                "Finish or abandon an active quest first. Apply on the next offline launch?",
                "Advance offline progress", MessageBoxButton.YesNo, MessageBoxImage.Question, MessageBoxResult.No) != MessageBoxResult.Yes) return false;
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
                item.PropertyChanged += delegate { Changes(); };
            }
            rows = new ListCollectionView(data.items);
            inventory.ItemsSource = rows;
            stage.ItemsSource = new[] { new Stage { name = "Keep current story" } }.Concat(result.stages);
            stage.SelectedValue = result.stage;
            level.ItemsSource = new[] { new Stage { name = "No battle skip" } }.Concat(result.levels);
            level.SelectedValue = result.level;
            Find<Button>("NextLevel").IsEnabled = result.nextLevel != 0;
            Find<TextBox>("Coins").DataContext = result.items.FirstOrDefault(i => i.id == 1);
            edited.IsChecked = false;
            Find<TextBlock>("Origin").Text = dialog.Owner is GameWindow ? "Last saved values · Changes apply after restarting offline play." : data.snapshot ? "Latest offline save · Online profiles are separate."
                : "Offline item settings · Close a game session to refresh story progress.";
            Find<TextBlock>("StageInfo").Text = (data.snapshot || data.cleared > 0 ? data.cleared + " cleared" + (data.lastStage > 0 ? "   ·   Last played " + data.lastStage : "") : "Offline only") +
                (data.stage > 0 ? "   ·   " + (data.pending ? "Target " : "Last target ") + data.stage : "");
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
