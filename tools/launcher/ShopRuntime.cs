using System;
using System.IO;
using System.Linq;
using System.Reflection;

// Keep both launcher entry points self-contained. Resolve only the two SDK
// assemblies shipped as resources. The WebView itself loads on first use.
internal static class ShopRuntime
{
    private static readonly Assembly Client = typeof(ShopRuntime).Assembly;
    private static readonly string Root = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Gravure", "CoinShop");
    internal static readonly string Profile = Path.Combine(Root, "WebView");

    internal static void Register()
    {
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object sender, ResolveEventArgs args)
        {
            string name = new AssemblyName(args.Name).Name;
            if (name != "Microsoft.Web.WebView2.Wpf" && name != "Microsoft.Web.WebView2.Core") return null;
            return Assembly.Load(Bytes(name + ".dll"));
        };
    }

    private static byte[] Bytes(string name)
    {
        using (var stream = Client.GetManifestResourceStream(name))
        using (var buffer = new MemoryStream())
        {
            if (stream == null) throw new FileNotFoundException(name);
            stream.CopyTo(buffer);
            return buffer.ToArray();
        }
    }

    private static bool initialized;
    internal static System.Threading.Tasks.Task<Microsoft.Web.WebView2.Core.CoreWebView2Environment> EnvironmentAsync()
    {
        if (!initialized)
        {
            Microsoft.Web.WebView2.Core.CoreWebView2Environment.SetLoaderDllFolderPath(Loader());
            initialized = true;
        }
        return Microsoft.Web.WebView2.Core.CoreWebView2Environment.CreateAsync(null, Profile);
    }

    internal static string Loader()
    {
        var arch = IntPtr.Size == 4 ? "x86" : Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE") == "ARM64" ? "arm64" : "x64";
        var directory = Path.Combine(Root, "1.0.3179.45", arch);
        Directory.CreateDirectory(directory);
        var path = Path.Combine(directory, "WebView2Loader.dll");
        var expected = Bytes("loader." + arch);
        if (!File.Exists(path))
        {
            string temp = path + "." + Guid.NewGuid().ToString("N");
            try
            {
                File.WriteAllBytes(temp, expected);
                try { File.Move(temp, path); }
                catch (IOException) { if (!File.Exists(path)) throw; }
            }
            finally { if (File.Exists(temp)) File.Delete(temp); }
        }
        if (new FileInfo(path).Length != expected.Length || !expected.SequenceEqual(File.ReadAllBytes(path)))
            throw new InvalidDataException("The local WebView2 loader does not match the launcher.");
        return directory;
    }
}
