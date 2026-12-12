using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;

// Both WPF executables load Selectors.xaml before calling Initialize. The
// dictionary holds Sakura defaults. Studio overrides only these theme keys.
internal static class DesktopTheme
{
    private static readonly Dictionary<string, object> studio = new Dictionary<string, object>
    {
        { "UiBackground", ColorBrush("#F4F5F9") }, { "UiPanel", ColorBrush("#FFFFFF") },
        { "UiSide", ColorBrush("#FFFFFF") }, { "UiField", ColorBrush("#FAFBFE") },
        { "UiBorder", ColorBrush("#DFE1EA") }, { "UiSoft", ColorBrush("#EAEBF2") },
        { "UiMuted", ColorBrush("#63697E") }, { "UiText", ColorBrush("#1C2034") },
        { "UiAccent", ColorBrush("#5844CB") }, { "UiOnAccent", ColorBrush("#FFFFFF") },
        { "UiTint", ColorBrush("#EDEAFF") }, { "UiOk", ColorBrush("#087B60") },
        { "UiDanger", ColorBrush("#BD3048") }, { "UiCoin", ColorBrush("#9C5E05") },
        { "UiHover", ColorBrush("#F2F3F8") }, { "UiSecondary", ColorBrush("#495169") },
        { "UiDangerFill", ColorBrush("#FFF0F2") }, { "UiDangerEdge", ColorBrush("#EABEC7") },
        { "UiOkFill", ColorBrush("#E8F7F1") }, { "UiCoinFill", ColorBrush("#FCF3E2") },
        { "UiScroll", ColorBrush("#969BB0") }, { "UiOverlay", ColorBrush("#104333AF") },
        { "UiRadius", new CornerRadius(9) }, { "UiInnerRadius", new CornerRadius(6) }
    };

    private static readonly string preference = Path.Combine(
        Environment.GetEnvironmentVariable("TLR_THEME_DIRECTORY") ??
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "To Love Ru"), "Theme");
    private static Application app;
    public static bool IsStudio { get; private set; }
    public static event Action Changed;
    public static long OfflinePlaySeconds { get; internal set; }

    public static string PlayTime(long seconds)
    {
        long minutes = Math.Max(0, seconds) / 60;
        return (minutes >= 60 ? minutes / 60 + " h " : "") + minutes % 60 + " min played";
    }

    private static SolidColorBrush ColorBrush(string value)
    {
        var brush = new SolidColorBrush((Color)ColorConverter.ConvertFromString(value));
        brush.Freeze();
        return brush;
    }

    public static SolidColorBrush Brush(string key)
    {
        var current = Application.Current;
        var brush = current == null ? null : current.TryFindResource(key) as SolidColorBrush;
        return brush ?? Brushes.Transparent;
    }

    public static void Initialize(Application application)
    {
        if (app == application) return;
        app = application;
        EventManager.RegisterClassHandler(typeof(Window), FrameworkElement.LoadedEvent,
            new RoutedEventHandler((sender, args) => Caption((Window)sender)));
        // A separate administration process can also change the preference.
        application.Activated += delegate { ReadPreference(); };
        ReadPreference();
    }

    private static void ReadPreference()
    {
        try { Apply(!File.Exists(preference) || File.ReadAllText(preference).Trim() != "sakura"); }
        catch (IOException error) { Trace.WriteLine(error); }
        catch (UnauthorizedAccessException error) { Trace.WriteLine(error); }
    }

    public static void SetStudio(bool value)
    {
        if (app == null) Initialize(Application.Current);
        if (IsStudio == value) return;
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(preference));
            File.WriteAllText(preference, value ? "studio" : "sakura");
        }
        catch (IOException error) { Trace.WriteLine(error); }
        catch (UnauthorizedAccessException error) { Trace.WriteLine(error); }
        Apply(value);
    }

    private static void Apply(bool value)
    {
        if (IsStudio == value) return;
        IsStudio = value;
        foreach (var item in studio)
        {
            if (value) app.Resources[item.Key] = item.Value;
            else app.Resources.Remove(item.Key);
        }
        foreach (Window window in app.Windows) Caption(window);
        var changed = Changed;
        if (changed != null) changed();
    }

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attribute, ref int value, int size);

    private static void Caption(Window window)
    {
        if (SystemParameters.HighContrast) return;
        var handle = new WindowInteropHelper(window).Handle;
        if (handle == IntPtr.Zero) return;
        int dark = IsStudio ? 0 : 1;
        try
        {
            // Unsupported attributes are ignored on older Windows releases.
            DwmSetWindowAttribute(handle, 20, ref dark, 4);
            var side = Brush("UiSide").Color;
            int color = side.R | side.G << 8 | side.B << 16;
            DwmSetWindowAttribute(handle, 35, ref color, 4);
        }
        catch (DllNotFoundException) { }
        catch (EntryPointNotFoundException) { }
    }
}
