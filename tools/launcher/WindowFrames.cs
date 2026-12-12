using System;
using System.IO;
using System.IO.MemoryMappedFiles;
using System.Text;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

// Accessed only by the UI thread. The bridge owns and writes the mapping.
internal sealed class WindowFrames : IDisposable
{
    private const int SlotBytes = 1920 * 1080 * 3 + 8;
    private MemoryMappedFile file;
    private MemoryMappedViewAccessor view;
    private WriteableBitmap image;
    private string key;

    public BitmapSource Read(byte[] data)
    {
        if (data.Length != 45) return null;
        int width = BitConverter.ToUInt16(data, 1), height = BitConverter.ToUInt16(data, 3);
        long number = BitConverter.ToInt64(data, 5);
        if (width <= 0 || height <= 0 || width > 4096 || height > 4096 ||
            width * height * 3 > SlotBytes - 8 || number <= 0) return null;
        string token = Encoding.ASCII.GetString(data, 13, 32);
        if (view == null)
        {
            Guid id;
            if (!Guid.TryParseExact(token, "N", out id)) return null;
            file = MemoryMappedFile.OpenExisting(@"Local\GravureFrames-" + token, MemoryMappedFileRights.Read);
            view = file.CreateViewAccessor(0, SlotBytes * 3, MemoryMappedFileAccess.Read);
            key = token;
        }
        long offset = number % 3 * SlotBytes;
        if (key != token || view.ReadInt64(offset) != number) return null;
        if (image == null || image.PixelWidth != width || image.PixelHeight != height)
            image = new WriteableBitmap(width, height, 96, 96, PixelFormats.Rgb24, null);
        // WritePixels alone can wait for WPF's previous GPU upload. Take a
        // nonblocking outer lock so a busy compositor drops a frame without
        // stalling the UI thread, its input queue or the socket reader.
        if (!image.TryLock(new Duration(TimeSpan.Zero))) return null;
        try
        {
            IntPtr pixels = IntPtr.Add(view.SafeMemoryMappedViewHandle.DangerousGetHandle(), (int)offset + 8);
            image.WritePixels(new Int32Rect(0, 0, width, height), pixels, width * height * 3, width * 3);
            GC.KeepAlive(view);
        }
        finally { image.Unlock(); }
        return view.ReadInt64(offset) == number ? image : null;
    }

    public void Dispose()
    {
        if (view != null) view.Dispose();
        if (file != null) file.Dispose();
    }
}
