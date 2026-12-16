using System;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;

// Club tools have separate WebViews so browsing the Club never discards
// an episode, a camera angle or an edit in progress.
internal sealed partial class ClubWindow
{
    internal sealed class LibraryWindows
    {
        internal ClubWindow Reader, Preview, Advanced;
        internal bool IsOpen { get { return Reader != null || Preview != null || Advanced != null; } }
        internal ClubWindow Find(string page) { return page == "story" ? Reader : page == "advanced" ? Advanced : Preview; }
        internal void Refresh()
        {
            if (Preview != null) Preview.RefreshOfflineSave();
            if (Reader != null) Reader.RefreshOfflineSave();
        }
    }

    internal LibraryWindows Library = new LibraryWindows();
    private readonly Window lifetime;
    private string surface;
    private int requestedActor;
    private long requestedCard;
    private bool personalCard;
    private ClubWindow preview, sceneEditor;
    private Dictionary<string, object> panelState;
    private bool positioning;

    private static int Positive(Dictionary<string,object> args, string name)
    {
        object value;
        return args.TryGetValue(name, out value) && value is int && (int)value > 0 ? (int)value : 0;
    }

    private static long CardId(Dictionary<string,object> args)
    {
        object value;
        if (!args.TryGetValue("card", out value) || !(value is int || value is long)) return 0;
        long id = Convert.ToInt64(value);
        return id > 0 && id <= uint.MaxValue ? id : 0;
    }

    private void Post(object message)
    {
        if (!closed && web.CoreWebView2 != null)
            web.CoreWebView2.PostWebMessageAsJson(json.Serialize(message));
    }

    private ClubWindow NewTool(Window parent)
    {
        return new ClubWindow(parent, null, local, false, suit, setSuit, profileLabel) {
            Library = Library, OfflineIdentity = OfflineIdentity, OfflinePhotoFolder = OfflinePhotoFolder,
            SceneAssets = SceneAssets
        };
    }

    internal void ConfigureLibrary(string page, int actor, long card)
    {
        surface = page;
        requestedActor = actor;
        requestedCard = card;
        bool reader = page == "story";
        bool advanced = page == "advanced";
        if (advanced) Library.Advanced = this;
        else if (reader) Library.Reader = this;
        else Library.Preview = this;
        dialog.Title = advanced ? "Advanced · Offline session" : reader ? "Read story" : "3D photo mode";
        dialog.MinWidth = advanced ? 670 : reader ? 470 : 380;
        dialog.MinHeight = 390;
        dialog.Width = advanced ? 1130 : reader ? 1040 : 760;
        dialog.Height = advanced ? 810 : reader ? 765 : 880;
        dialog.ResizeMode = ResizeMode.CanResize;
        Display.Fit(dialog);
        if (!reader && !advanced)
        {
            dialog.LocationChanged += PositionEditor;
            dialog.SizeChanged += PositionEditor;
            dialog.StateChanged += PositionEditor;
        }
        Closed += delegate {
            if (Library.Advanced == this) Library.Advanced = null;
            if (Library.Reader == this) Library.Reader = null;
            if (Library.Preview == this) Library.Preview = null;
        };
    }

    private void ActivateLibrary()
    {
        if (dialog.WindowState == WindowState.Minimized) dialog.WindowState = WindowState.Normal;
        dialog.Activate();
    }

    private void OpenLibrary(string page, int actor, long card,
        Dictionary<string,object> onlineScene = null)
    {
        ClubWindow child = Library.Find(page);
        var source = onlineScene == null ? snapshot : System.Threading.Tasks.Task.FromResult(onlineScene);
        if (child == null)
        {
            // An online preview belongs to this signed-in Club only. It receives
            // the one checked scene, never the social connection or save reader.
            child = onlineScene == null ? NewTool(lifetime) :
                new ClubWindow(dialog, null, null, false, suit, null, null) {
                    Library = Library, personalCard = true, SceneAssets = SceneAssets
                };
            child.ConfigureLibrary(page, actor, card);
            if (page == "studio") child.snapshot = source;
            child.Show();
        }
        else
        {
            child.ActivateLibrary();
            if (page == "advanced" && actor > 0) child.Post(new { advancedTab = actor });
            // A plain shortcut brings the user's existing scene back to the front.
            if (page == "studio" && (actor > 0 || card > 0))
            {
                child.snapshot = source;
                child.requestedActor = actor;
                child.requestedCard = card;
                child.Post(new { openScene = new { actor = actor, card = card } });
            }
        }
    }

    private void UpdatePanel(Dictionary<string,object> state)
    {
        panelState = state;
        Post(new { scenePanel = state });
    }

    private void ToggleEditor(Dictionary<string,object> state)
    {
        if (sceneEditor != null) { sceneEditor.Close(); return; }
        if (dialog.WindowState == WindowState.Maximized) dialog.WindowState = WindowState.Normal;
        var editor = NewTool(dialog);
        editor.surface = "editor";
        editor.preview = this;
        editor.panelState = state;
        var dock = editor.dialog;
        dock.Title = "Scene editor";
        dock.WindowStyle = WindowStyle.ToolWindow;
        dock.WindowStartupLocation = WindowStartupLocation.Manual;
        dock.ResizeMode = ResizeMode.NoResize;
        dock.MinWidth = 260;
        dock.MinHeight = 270;
        dock.Width = 344;
        editor.Closed += delegate {
            sceneEditor = null;
            Post(new { sceneEditorOpen = false });
        };
        sceneEditor = editor;
        PositionEditor(this, EventArgs.Empty);
        editor.Show();
    }

    private void PositionEditor(object sender, EventArgs args)
    {
        if (positioning || sceneEditor == null || closed || dialog.WindowState == WindowState.Minimized) return;
        positioning = true;
        try
        {
            // Use the display containing the preview, including its DPI and taskbar.
            var source = PresentationSource.FromVisual(dialog);
            if (source == null || source.CompositionTarget == null) return;
            var bounds = System.Windows.Forms.Screen.FromHandle(new WindowInteropHelper(dialog).Handle).WorkingArea;
            var matrix = source.CompositionTarget.TransformFromDevice;
            var area = new Rect(matrix.Transform(new Point(bounds.Left, bounds.Top)),
                                matrix.Transform(new Point(bounds.Right, bounds.Bottom)));
            var dock = sceneEditor.dialog;
            dock.Width = Math.Min(344, Math.Max(260, area.Width * .32));
            dock.Height = Math.Min(area.Height, Math.Max(570, dialog.ActualHeight));
            if (dialog.WindowState == WindowState.Normal)
            {
                double width = Math.Min(dialog.Width, Math.Max(dialog.MinWidth, area.Width - dock.Width));
                if (Math.Abs(width - dialog.Width) > .5) dialog.Width = width;
                double left = Math.Max(area.Left, Math.Min(dialog.Left, area.Right - width - dock.Width));
                if (Math.Abs(left - dialog.Left) > .5) dialog.Left = left;
                dock.Left = Math.Min(left + width, area.Right - dock.Width);
                dock.Top = Math.Max(area.Top, Math.Min(dialog.Top, area.Bottom - dock.Height));
            }
            else
            {
                dock.Left = area.Right - dock.Width;
                dock.Top = area.Top;
            }
        }
        finally { positioning = false; }
    }
}
