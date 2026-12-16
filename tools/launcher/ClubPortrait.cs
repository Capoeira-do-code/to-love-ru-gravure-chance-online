using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Media.Imaging;
using Microsoft.Win32;

// The stopped offline game receives only the saved name on its next launch.
// Bio, theme and portrait stay on the PC. The picker never exposes a file path to JS.
internal sealed class ClubPortrait
{
    public string name { get; set; }
    public string bio { get; set; }
    public string theme { get; set; }
    public string picture { get; set; }
    private string path;
    private string pending;
    internal BitmapSource Image { get; private set; }
    private static readonly string[] Themes = { "sakura", "ocean", "sunset", "mint", "night", "lemon" };

    internal static ClubPortrait Load(string folder)
    {
        string file = Path.Combine(folder, "offline-club.json");
        try
        {
            if (File.Exists(file) && new FileInfo(file).Length <= 512 * 1024)
            {
                var saved = new JavaScriptSerializer().Deserialize<ClubPortrait>(File.ReadAllText(file));
                if (saved != null)
                {
                    saved.path = file;
                    if (!string.IsNullOrEmpty(saved.picture)) saved.Image = Decode(saved.picture, null);
                    return saved;
                }
            }
        }
        catch (Exception ex) { System.Diagnostics.Trace.WriteLine(ex); }
        return new ClubPortrait { path = file, theme = "ocean" };
    }

    // Matches object-fit:cover, object-position and transform-origin in Player Club.
    internal static BitmapSource Decode(string data, Dictionary<string, int> crop)
    {
        if (string.IsNullOrEmpty(data) || data.Length > 6 * 1024 * 1024) return null;
        using (var stream = new MemoryStream(Convert.FromBase64String(data)))
            return Square(stream, crop);
    }

    private static BitmapSource Square(Stream stream, Dictionary<string, int> crop)
    {
        var metadata = BitmapFrame.Create(stream, BitmapCreateOptions.DelayCreation, BitmapCacheOption.None);
        int w = metadata.PixelWidth, h = metadata.PixelHeight;
        if (Math.Min(w, h) < 1 || Math.Max(w, h) > 16000 || (long)w * h > 64000000 || Math.Max(w,h) > 10 * Math.Min(w,h))
            throw new InvalidDataException("Choose a smaller, less elongated picture.");
        stream.Position = 0;
        var source = LauncherSettings.ReadArtwork(stream, Math.Min(w, (int)Math.Round(320.0 * w / Math.Min(w,h))));
        int x, y, zoom;
        if (crop == null || !crop.TryGetValue("x", out x)) x = 500;
        if (crop == null || !crop.TryGetValue("y", out y)) y = 500;
        if (crop == null || !crop.TryGetValue("zoom", out zoom)) zoom = 100;
        w = source.PixelWidth; h = source.PixelHeight;
        int edge = Math.Max(1, Math.Min(w,h) * 100 / Math.Max(100, Math.Min(350, zoom)));
        var result = new CroppedBitmap(source, new Int32Rect(
            (w - edge) * Math.Max(0, Math.Min(1000, x)) / 1000,
            (h - edge) * Math.Max(0, Math.Min(1000, y)) / 1000, edge, edge));
        result.Freeze();
        return result;
    }

    internal string Pick(Window owner)
    {
        var picker = new OpenFileDialog { Title = "Choose an offline profile picture",
            Filter = "Pictures (*.jpg, *.jpeg, *.png, *.bmp)|*.jpg;*.jpeg;*.png;*.bmp" };
        if (picker.ShowDialog(owner) != true) return null;
        try
        {
            using (var stream = picker.OpenFile())
            using (var output = new MemoryStream())
            {
                if (stream.Length > 32L * 1024 * 1024) throw new InvalidDataException();
                var encoder = new JpegBitmapEncoder { QualityLevel = 92 };
                encoder.Frames.Add(BitmapFrame.Create(Square(stream, null)));
                encoder.Save(output);
                pending = Convert.ToBase64String(output.ToArray());
                return pending;
            }
        }
        catch (Exception) { throw new IOException("Choose a valid JPG, PNG or BMP picture under 32 MB."); }
    }

    internal void Save(Dictionary<string, object> args)
    {
        string display = ((string)args["name"]).Trim(), about = ((string)args["bio"]).Trim();
        string style = (string)args["theme"], change = (string)args["picture"];
        if (display.Length < 1 || display.Length > 24 || display.Any(char.IsControl) ||
            new UTF8Encoding(false, true).GetByteCount(display) > 40)
            throw new InvalidOperationException("Use a name of up to 24 characters and 40 UTF-8 bytes.");
        if (about.Length > 180 || !Themes.Contains(style) ||
            (change != "keep" && change != "remove" && (change != "picked" || pending == null)))
            throw new InvalidOperationException("Check your name, bio and profile picture.");
        var saved = new ClubPortrait { name = display, bio = about, theme = style,
            picture = change == "keep" ? picture : change == "picked" ? pending : null };
        var image = Decode(saved.picture, null);
        string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            File.WriteAllText(tmp, new JavaScriptSerializer().Serialize(saved));
            if (File.Exists(path)) File.Replace(tmp, path, null);
            else File.Move(tmp, path);
        }
        finally { if (File.Exists(tmp)) File.Delete(tmp); }
        name = saved.name; bio = saved.bio; theme = saved.theme; picture = saved.picture;
        Image = image;
        pending = null;
    }
}
