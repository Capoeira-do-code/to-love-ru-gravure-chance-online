using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Media;
using System.Windows.Media.Imaging;

internal static class ItemIcons
{
    // See local_item_icons.py. Only the exact menu thumbnails from v014 are decoded.
    private const string Digest = "4105894894bd2626a6ac781c35a820c26093687b7ed73090baae6c2260684611";
    private const string MenuDigest = "f715cd647380b9951ea8c359fac16e07836cc4edbbbbbbc028b4551812a0af8b";
    private static string path, menu;
    private static Dictionary<long, Lazy<BitmapSource>> menuItems;
    private static DateTime retry;
    private static Dictionary<long, Lazy<BitmapSource>> icons;

    internal static void Configure(string state)
    {
        path = Path.Combine(state, "localization", "item-icons-v1.bin");
        menu = Path.Combine(state, "data", "recovered-assets", "menu", "cycmn_data.lzs");
        menuItems = null;
        icons = null;
        retry = DateTime.MinValue;
    }

    private static long Key(int kind, int id)
    {
        return ((long)(kind == 8 ? 0 : kind) << 32) | (uint)id;
    }

    private static BitmapSource Decode(byte[] png, int start, int length)
    {
        using (var stream = new MemoryStream(png, start, length, false))
        {
            var source = BitmapFrame.Create(stream, BitmapCreateOptions.None, BitmapCacheOption.OnLoad);
            source.Freeze();
            return source;
        }
    }

    private static byte[] Verified(string file, int length, string digest)
    {
        if (file == null || !File.Exists(file) || new FileInfo(file).Length != length) return null;
        byte[] bytes = File.ReadAllBytes(file);
        using (var hash = SHA256.Create())
            if (!string.Equals(BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", ""), digest,
                               StringComparison.OrdinalIgnoreCase)) return null;
        return bytes;
    }

    private static Dictionary<long, Lazy<BitmapSource>> ReadIcons()
    {
        var bytes = Verified(path, 3438194, Digest);
        if (bytes == null)
        {
            // On a fresh online install the editors haven't built the cache
            // yet. Index only common items from the verified menu archive.
            if (menuItems == null && (bytes = Verified(menu, 6643716, MenuDigest)) != null)
            {
                var items = new Dictionary<long, Lazy<BitmapSource>>();
                for (int i = 0; i < BitConverter.ToUInt16(bytes, 4); i++)
                {
                    int entry = 4 + 64 * i;
                    var name = System.Text.Encoding.ASCII.GetString(bytes, entry + 16, 48).Split('\0')[0];
                    int id;
                    if (name.Length != 14 || !name.StartsWith("item_", StringComparison.Ordinal) ||
                        !name.EndsWith(".png", StringComparison.Ordinal) ||
                        !int.TryParse(name.Substring(5, 5), out id)) continue;
                    int offset = 4 + BitConverter.ToInt32(bytes, entry + 4);
                    int length = BitConverter.ToInt32(bytes, entry + 8);
                    items[Key(0, id)] = new Lazy<BitmapSource>(() => Decode(bytes, offset, length));
                }
                menuItems = items;
            }
            return null;
        }
        var index = new Dictionary<long, Lazy<BitmapSource>>();
        using (var data = new BinaryReader(new MemoryStream(bytes, false)))
        {
            while (data.BaseStream.Position < bytes.Length)
            {
                var keys = new long[data.ReadInt32()];
                for (int i = 0; i < keys.Length; i++)
                    keys[i] = Key(data.ReadInt32(), data.ReadInt32());
                byte[] png = data.ReadBytes(data.ReadInt32());
                var source = new Lazy<BitmapSource>(() => Decode(png, 0, png.Length));
                foreach (long key in keys) index.Add(key, source);
            }
        }
        return index;
    }

    internal static BitmapSource Lookup(int kind, int id)
    {
        try
        {
            // A background catalog request may still be preparing the file.
            if (icons == null && DateTime.UtcNow >= retry)
            {
                retry = DateTime.UtcNow.AddSeconds(2);
                icons = ReadIcons();
            }
            Lazy<BitmapSource> source;
            if (icons != null && icons.TryGetValue(Key(kind, id), out source)) return source.Value;
            if (menuItems != null && menuItems.TryGetValue(Key(kind, id == 3 || id == 4 ? 5 : id), out source)) return source.Value;
        }
        catch (IOException) {}
        catch (UnauthorizedAccessException) {}
        catch (NotSupportedException) {}
        return null;
    }

    private static ToolTip Preview(int kind, int id, string name)
    {
        var tip = new ToolTip {
            Content = name, MaxWidth = 340, Padding = new Thickness(12, 9, 14, 9),
            FontSize = 13
        };
        tip.SetResourceReference(Control.BackgroundProperty, "UiPanel");
        tip.SetResourceReference(Control.BorderBrushProperty, "UiBorder");
        tip.SetResourceReference(Control.ForegroundProperty, "UiText");
        tip.Opened += delegate {
            if (tip.Content is DockPanel) return;
            var source = Lookup(kind, id);
            if (source == null) return;
            var panel = new DockPanel();
            var image = new Image { Width = 76, Height = 76, Source = source, Stretch = Stretch.Uniform,
                Margin = new Thickness(0, 0, 12, 0) };
            RenderOptions.SetBitmapScalingMode(image, BitmapScalingMode.HighQuality);
            panel.Children.Add(image);
            panel.Children.Add(new TextBlock { Text = name, TextWrapping = TextWrapping.Wrap, MaxWidth = 218,
                FontWeight = FontWeights.SemiBold, VerticalAlignment = VerticalAlignment.Center });
            tip.Content = panel;
        };
        return tip;
    }

    internal static void Bind(FrameworkElement element, int kind, int id, string name)
    {
        element.ToolTip = Preview(kind, id, name);
        ToolTipService.SetInitialShowDelay(element, 220);
    }

    private sealed class TipConverter : IValueConverter
    {
        public Func<object, ToolTip> Resolve;
        public object Convert(object value, Type targetType, object parameter, CultureInfo culture)
        {
            return Resolve(value);
        }
        public object ConvertBack(object value, Type targetType, object parameter, CultureInfo culture)
        {
            throw new NotSupportedException();
        }
    }

    internal static void Attach<T>(ItemsControl list, Func<T, int> kind, Func<T, int> id, Func<T, string> label)
    {
        var converter = new TipConverter { Resolve = value => value is T
            ? Preview(kind((T)value), id((T)value), label((T)value)) : null };
        var box = list as ComboBox;
        if (box != null)
        {
            box.SetBinding(FrameworkElement.ToolTipProperty, new Binding("SelectedItem") {
                Source = box, Converter = converter, Mode = BindingMode.OneWay });
            ToolTipService.SetInitialShowDelay(box, 220);
            // Explicit ComboBoxItems have the window's DataContext, not a catalog row.
            if (typeof(T) == typeof(ComboBoxItem))
            {
                foreach (ComboBoxItem option in box.Items)
                {
                    option.ToolTip = converter.Resolve(option);
                    ToolTipService.SetInitialShowDelay(option, 220);
                }
                return;
            }
        }
        // Dynamic pickers inherit the dialog's styles only once added to the tree.
        RoutedEventHandler attach = null;
        attach = delegate {
            list.Loaded -= attach;
            var grid = list as DataGrid;
            Type container = grid != null ? typeof(DataGridRow) : box != null ? typeof(ComboBoxItem) : typeof(ListBoxItem);
            Style original = grid != null ? grid.RowStyle : list.ItemContainerStyle;
            var style = new Style(container, original ?? list.TryFindResource(container) as Style);
            style.Setters.Add(new Setter(ToolTipService.InitialShowDelayProperty, 220));
            style.Setters.Add(new Setter(FrameworkElement.ToolTipProperty, new Binding {
                Converter = converter, Mode = BindingMode.OneWay }));
            if (grid != null) grid.RowStyle = style;
            else list.ItemContainerStyle = style;
        };
        if (list.IsLoaded) attach(list, null);
        else list.Loaded += attach;
    }
}
