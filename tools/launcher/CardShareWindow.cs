using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.WindowsRuntime;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;

internal sealed class CardShareWindow
{
    private readonly Window dialog;
    private readonly BitmapSource image;
    private readonly byte[] png;
    private readonly TextBlock status;
    private readonly Button save;
    private ShareSheet sheet;

    internal static void Show(Window owner, byte[] imageBytes, Func<byte[], Task> saveToGallery)
    {
        owner.Dispatcher.VerifyAccess();
        try
        {
            var popup = new CardShareWindow(owner, imageBytes, saveToGallery);
            try { popup.dialog.ShowDialog(); }
            finally { if (popup.sheet != null) popup.sheet.Dispose(); }
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            if (owner.IsVisible)
                MessageBox.Show(owner, "Could not open this photo card. Try capturing it again.",
                    "Photo card", MessageBoxButton.OK, MessageBoxImage.Warning);
        }
    }

    private CardShareWindow(Window owner, byte[] imageBytes, Func<byte[], Task> saveToGallery)
    {
        image = Decode(imageBytes);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(image));
        using (var buffer = new MemoryStream())
        {
            encoder.Save(buffer);
            png = buffer.ToArray();
        }

        using (var stream = typeof(CardShareWindow).Assembly.GetManifestResourceStream("CardShareWindow.xaml"))
            dialog = (Window)XamlReader.Load(stream);
        dialog.Owner = owner;
        dialog.Icon = owner.Icon;
        Display.Fit(dialog);
        ((Image)dialog.FindName("Preview")).Source = image;
        ((TextBlock)dialog.FindName("Dimensions")).Text = image.PixelWidth + " × " + image.PixelHeight + " px";
        status = (TextBlock)dialog.FindName("Status");
        save = (Button)dialog.FindName("SaveDesktop");
        save.Click += delegate { Save(); };
        if (saveToGallery != null)
        {
            var gallery = (Button)dialog.FindName("SaveGallery");
            var label = (TextBlock)dialog.FindName("GalleryState");
            var view = (Button)dialog.FindName("ViewGallery");
            var dimensions = (TextBlock)dialog.FindName("Dimensions");
            label.ToolTip = dimensions.Text;
            dimensions.Visibility = Visibility.Collapsed;
            Report("Your gallery privacy settings apply.");
            var game = owner as GameWindow;
            if (game != null && game.OpenGallery != null)
                view.Click += delegate { dialog.Close(); game.OpenGallery(); };

            // Once Share was confirmed in the game, save its in-memory frame
            // automatically. A failed transfer can be retried in this popup.
            bool started = false;
            Func<Task> store = async () =>
            {
                if (started) return;
                started = true;
                gallery.IsEnabled = false;
                gallery.Visibility = Visibility.Collapsed;
                label.Text = "Saving to gallery…";
                try
                {
                    byte[] jpeg = await Task.Run(() => EncodeCard(image));
                    await saveToGallery(jpeg);
                    label.SetResourceReference(TextBlock.ForegroundProperty, "UiOk");
                    label.Text = "✓  Saved to gallery";
                    if (game != null && game.OpenGallery != null) view.Visibility = Visibility.Visible;
                }
                catch (Exception error)
                {
                    Trace.WriteLine(error);
                    started = false;
                    label.Text = "";
                    gallery.Visibility = Visibility.Visible;
                    gallery.IsEnabled = true;
                    Report(error is InvalidOperationException ? error.Message :
                        "Could not save this card. Check the game connection and try again.");
                }
            };
            dialog.Loaded += async delegate { await store(); };
            gallery.Click += async delegate { await store(); };
        }
        ((Button)dialog.FindName("CopyImage")).Click += delegate { Copy(false); };
        ((Button)dialog.FindName("Share")).Click += delegate { Share(); };
        dialog.PreviewKeyDown += delegate(object sender, KeyEventArgs e)
        {
            if (Keyboard.Modifiers != ModifierKeys.Control || (e.Key != Key.C && e.Key != Key.S)) return;
            e.Handled = true;
            if (e.IsRepeat) return;
            if (e.Key == Key.C) Copy(false);
            else Save();
        };
    }

    internal static byte[] EncodeCapture(byte[] frame)
    {
        return EncodeCard(Decode(frame));
    }

    private static byte[] EncodeCard(BitmapSource source)
    {
        // Keep the entire signed-in launcher request under the 480 KiB limit.
        // The game exports portrait cards, including their original details.
        if (source.PixelWidth >= source.PixelHeight)
            throw new InvalidDataException("This is not a portrait photo card.");
        for (int height = Math.Min(1440, source.PixelHeight); height >= 64; height = height * 3 / 4)
        {
            double scale = (double)height / source.PixelHeight;
            BitmapSource frame = scale == 1 ? source :
                new TransformedBitmap(source, new ScaleTransform(scale, scale));
            if (frame.PixelWidth < 64) break;
            var encoder = new JpegBitmapEncoder { QualityLevel = 92 };
            encoder.Frames.Add(BitmapFrame.Create(frame));
            using (var buffer = new MemoryStream())
            {
                encoder.Save(buffer);
                if (buffer.Length <= 345000) return buffer.ToArray();
            }
        }
        throw new InvalidDataException("Invalid game card export.");
    }

    // Work from decoded pixels, without the original metadata or the scaled preview.
    private static BitmapSource Decode(byte[] encoded)
    {
        if (encoded == null || encoded.Length == 0 || encoded.Length > 32 * 1024 * 1024)
            throw new InvalidDataException("Invalid photo card size.");
        using (var stream = new MemoryStream(encoded, false))
        {
            var decoder = BitmapDecoder.Create(stream, BitmapCreateOptions.IgnoreColorProfile, BitmapCacheOption.None);
            var frame = decoder.Frames[0];
            int width = frame.PixelWidth, height = frame.PixelHeight;
            if (width <= 0 || height <= 0 || width > 8192 || height > 8192 || (long)width * height > 16000000)
                throw new InvalidDataException("Invalid photo card dimensions.");
            var pixels = new byte[width * height * 4];
            var source = new FormatConvertedBitmap(frame, PixelFormats.Bgra32, null, 0);
            source.CopyPixels(pixels, width * 4, 0);
            var result = BitmapSource.Create(width, height, 96, 96, PixelFormats.Bgra32, null, pixels, width * 4);
            result.Freeze();
            return result;
        }
    }

    private void Report(string message, string detail = null)
    {
        status.Text = message;
        status.ToolTip = detail;
    }

    private DataObject ClipboardData()
    {
        var data = new DataObject();
        data.SetImage(image);
        data.SetData("PNG", new MemoryStream(png, false), false);
        return data;
    }

    private void Copy(bool fallback)
    {
        try
        {
            Clipboard.SetDataObject(ClipboardData(), true);
            Report(fallback ? "Windows sharing unavailable. Image copied instead." : "Image copied. Paste it into a chat with Ctrl+V.");
        }
        catch (ExternalException)
        {
            Report("The clipboard is busy. Try Copy image again.");
        }
    }

    private static string SavePng(string directory, byte[] data)
    {
        if (string.IsNullOrEmpty(directory)) throw new DirectoryNotFoundException();
        var name = "Photo Card " + DateTime.Now.ToString("yyyy-MM-dd HHmmss", CultureInfo.InvariantCulture)
            + "-" + Guid.NewGuid().ToString("N").Substring(0, 8) + ".png";
        string path = Path.Combine(directory, name);
        using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            output.Write(data, 0, data.Length);
        return path;
    }

    private async void Save()
    {
        if (!save.IsEnabled) return;
        save.IsEnabled = false;
        Report("Saving to Desktop…");
        try
        {
            var path = await Task.Run(() => SavePng(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), png));
            Report("Saved to Desktop · " + Path.GetFileName(path), path);
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            Report("Could not save to Desktop. Check folder access and free space.");
        }
        finally { save.IsEnabled = true; }
    }

    private void Share()
    {
        try
        {
            if (sheet == null) sheet = new ShareSheet(dialog, delegate
            {
                dialog.Dispatcher.BeginInvoke(new Action(delegate { if (dialog.IsVisible) Copy(true); }));
            });
            Report("Choose a destination in Windows.");
            sheet.Open(png);
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            Copy(true);
        }
    }

    // Bind WinRT only on demand. This keeps the .NET Framework launcher independent
    // of installed Windows SDK versions and the share sheet bound to this HWND.
    private sealed class ShareSheet : IDisposable
    {
        [ComImport, Guid("3A3DCD6C-3EAB-43DC-BCDE-45671CE800C8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IDataTransferManagerInterop
        {
            IntPtr GetForWindow(IntPtr hwnd, ref Guid iid);
            void ShowShareUIForWindow(IntPtr hwnd);
        }

        private readonly IntPtr hwnd;
        private readonly IDataTransferManagerInterop factory;
        private readonly object manager, token;
        private readonly EventInfo requested;
        private readonly Action fallback;
        private object pending;

        private static Type WinRt(string name, string library)
        {
            return Type.GetType(name + ", " + library + ", ContentType=WindowsRuntime", true);
        }

        public ShareSheet(Window window, Action onFailure)
        {
            hwnd = new WindowInteropHelper(window).Handle;
            fallback = onFailure;
            var type = WinRt("Windows.ApplicationModel.DataTransfer.DataTransferManager", "Windows.ApplicationModel");
            var supported = type.GetMethod("IsSupported", Type.EmptyTypes);
            if (supported != null && !(bool)supported.Invoke(null, null)) throw new PlatformNotSupportedException();
            factory = (IDataTransferManagerInterop)WindowsRuntimeMarshal.GetActivationFactory(type);
            var iid = new Guid("A5CAEE9B-8708-49D1-8D36-67D25A8DA00C");
            IntPtr ptr = factory.GetForWindow(hwnd, ref iid);
            if (ptr == IntPtr.Zero) throw new InvalidOperationException("Windows sharing is unavailable.");
            try { manager = Marshal.GetObjectForIUnknown(ptr); }
            finally { Marshal.Release(ptr); }
            requested = type.GetEvent("DataRequested");
            var callback = Delegate.CreateDelegate(requested.EventHandlerType, this,
                typeof(ShareSheet).GetMethod("OnRequest", BindingFlags.Instance | BindingFlags.NonPublic));
            token = requested.GetAddMethod().Invoke(manager, new object[] { callback });
        }

        private static object Package(byte[] bytes)
        {
            // The recipient must be able to clone the stream after the window closes.
            // A plain .NET MemoryStream adapted to IRandomAccessStream cannot be cloned.
            var type = WinRt("Windows.Storage.Streams.InMemoryRandomAccessStream", "Windows.Storage");
            var stream = Activator.CreateInstance(type);
            var open = type.GetMethod("GetOutputStreamAt");
            var extensions = Type.GetType("System.IO.WindowsRuntimeStreamExtensions, System.Runtime.WindowsRuntime, " +
                "Version=4.0.0.0, Culture=neutral, PublicKeyToken=b77a5c561934e089", true);
            var wrap = extensions.GetMethod("AsStreamForWrite", new[] { open.ReturnType });
            var output = open.Invoke(stream, new object[] { 0UL });
            using (var writer = (Stream)wrap.Invoke(null, new[] { output }))
            {
                writer.Write(bytes, 0, bytes.Length);
                writer.Flush();
            }
            var reference = WinRt("Windows.Storage.Streams.RandomAccessStreamReference", "Windows.Storage")
                .GetMethod("CreateFromStream").Invoke(null, new[] { stream });
            var packageType = WinRt("Windows.ApplicationModel.DataTransfer.DataPackage", "Windows.ApplicationModel");
            var package = Activator.CreateInstance(packageType);
            var props = packageType.GetProperty("Properties").GetValue(package);
            props.GetType().GetProperty("Title").SetValue(props, "Photo card");
            packageType.GetMethod("SetBitmap").Invoke(package, new[] { reference });
            return package;
        }

        public void Open(byte[] bytes)
        {
            pending = Package(bytes);
            try { factory.ShowShareUIForWindow(hwnd); }
            catch { pending = null; throw; }
        }

        private void OnRequest(object sender, object args)
        {
            if (pending == null) return;
            try
            {
                var request = args.GetType().GetProperty("Request").GetValue(args);
                request.GetType().GetProperty("Data").SetValue(request, pending);
            }
            catch (Exception error)
            {
                Trace.WriteLine(error);
                fallback();
            }
            finally { pending = null; }
        }

        public void Dispose()
        {
            pending = null;
            try { requested.GetRemoveMethod().Invoke(manager, new[] { token }); }
            catch (Exception error) { Trace.WriteLine(error); }
        }
    }
}
