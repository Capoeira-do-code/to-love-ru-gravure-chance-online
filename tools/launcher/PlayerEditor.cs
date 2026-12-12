using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;

internal sealed class PlayerRecord
{
    public object id { get; set; }
    public string name { get; set; }
    public int code { get; set; }
    public int gems { get; set; }
    public int quest_experience { get; set; }
    public int tutorial_count { get; set; }
    public bool admin { get; set; }
    public string Label { get { return name + "  ·  " + (code > 0 ? code.ToString() : id.ToString()) + (admin ? "  ·  Admin" : ""); } }
}

internal static class PlayerEditor
{
    private static readonly string[] Actions = { "skipTutorial", "unlockQuests", "skipGameplay" };

    private static int Amount(Window dialog, string field, int maximum)
    {
        var input = (TextBox)dialog.FindName(field);
        int result;
        if (!int.TryParse(input.Text.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out result)
            || result < 0 || result > maximum)
        {
            input.Focus();
            input.SelectAll();
            throw new ArgumentException("Enter a number from 0 to " + maximum + ".");
        }
        return result;
    }

    public static Dictionary<string, object> Edit(Window owner, PlayerRecord[] rows, int maximum, bool host)
    {
        if (rows == null || rows.Length == 0) throw new InvalidOperationException("No registered players to edit.");
        Window dialog;
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("PlayerEditor.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        dialog.Owner = owner;
        var profiles = (ComboBox)dialog.FindName("Profiles");
        var name = (TextBox)dialog.FindName("PlayerName");
        var gems = (TextBox)dialog.FindName("Gems");
        ItemIcons.Bind(gems, 0, 5, "Gems");
        var experience = (TextBox)dialog.FindName("Experience");
        var tutorial = (TextBox)dialog.FindName("Tutorial");
        var admin = (CheckBox)dialog.FindName("Admin");
        var error = (TextBlock)dialog.FindName("Error");
        ((TextBlock)dialog.FindName("ExperienceLabel")).Text = "Quest experience (0–" + maximum + ")";
        ((FrameworkElement)dialog.FindName("Identity")).Visibility = host ? Visibility.Collapsed : Visibility.Visible;
        ((FrameworkElement)dialog.FindName("Access")).Visibility = host ? Visibility.Visible : Visibility.Collapsed;
        profiles.IsEnabled = !host;
        if (host) ((TextBlock)dialog.FindName("TitleText")).Text = "Progress and access";
        profiles.ItemsSource = rows;
        profiles.SelectionChanged += delegate
        {
            var row = (PlayerRecord)profiles.SelectedItem;
            if (row == null) return;
            name.Text = row.name;
            gems.Text = row.gems.ToString(CultureInfo.InvariantCulture);
            experience.Text = row.quest_experience.ToString(CultureInfo.InvariantCulture);
            tutorial.Text = row.tutorial_count.ToString(CultureInfo.InvariantCulture);
            admin.IsChecked = row.admin;
            foreach (var action in Actions) ((CheckBox)dialog.FindName(action)).IsChecked = false;
            error.Text = "";
        };
        profiles.SelectedIndex = 0;
        Dictionary<string, object> result = null;
        ((Button)dialog.FindName("Apply")).Click += delegate
        {
            var row = (PlayerRecord)profiles.SelectedItem;
            if (row == null) return;
            var expected = new Dictionary<string, object>();
            var edit = new Dictionary<string, object> { { "id", row.id }, { "expected", expected } };
            Action<string, object, object> change = (key, before, after) =>
            {
                if (Equals(before, after)) return;
                edit.Add(key, after);
                expected.Add(key, before);
            };
            try
            {
                if (host)
                {
                    change("admin", row.admin, admin.IsChecked == true);
                }
                else
                {
                    change("name", row.name, name.Text.Trim());
                    change("gems", row.gems, Amount(dialog, "Gems", 999999999));
                }
                change("quest_experience", row.quest_experience, Amount(dialog, "Experience", maximum));
                if (((CheckBox)dialog.FindName("skipTutorial")).IsChecked != true)
                    change("tutorial_count", row.tutorial_count, Amount(dialog, "Tutorial", 7));
                bool advance = false;
                foreach (var action in Actions)
                    if (((CheckBox)dialog.FindName(action)).IsChecked == true)
                    {
                        edit.Add(action, true);
                        advance = true;
                    }
                if (edit.Count == 2) throw new ArgumentException("No changes to save.");
                if ((advance || edit.ContainsKey("admin")) &&
                    MessageBox.Show(dialog, "Apply these changes to " + row.Label + "? Changes take effect on the server immediately.",
                        "Confirm changes", MessageBoxButton.YesNo, MessageBoxImage.Warning, MessageBoxResult.No) != MessageBoxResult.Yes)
                    return;
                result = edit;
                dialog.DialogResult = true;
            }
            catch (ArgumentException failure) { error.Text = failure.Message; }
        };
        dialog.ShowDialog();
        return result;
    }
}
