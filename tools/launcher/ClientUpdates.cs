using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

// Only builds explicitly packaged for a release channel can check GitHub.
// Versions are installed side by side. The original signed-in client and
// every open game continue to use their existing binaries and scripts.
internal static class ClientUpdates
{
    internal sealed class CheckResult
    {
        public string Message { get; private set; }
        public string ReadyVersion { get; private set; }
        public bool Failed { get; private set; }

        internal CheckResult(string message, string readyVersion = null, bool failed = false)
        {
            Message = message;
            ReadyVersion = readyVersion;
            Failed = failed;
        }
    }

    private sealed class Channel
    {
        public string version { get; set; }
        public string repository { get; set; }
        public string certificate { get; set; }
        public string serverUrl { get; set; }
        public string resourceBaseUrl { get; set; }
    }

    private sealed class Envelope
    {
        public string payload { get; set; }
        public string signature { get; set; }
    }

    private sealed class Release
    {
        public string product { get; set; }
        public string repository { get; set; }
        public string version { get; set; }
        public int size { get; set; }
        public string sha256 { get; set; }
        public Dictionary<string, string> files { get; set; }
    }

    private const string Manifest = "ToLoveRu-client.json";
    private const string Archive = "ToLoveRu-client.zip";
    private const string Cache = ".client-releases";
    private const int MaxManifest = 256 * 1024;
    private const int MaxPackage = 96 * 1024 * 1024;
    private const int MaxExpanded = 256 * 1024 * 1024;
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    private static readonly Channel channel = ReadChannel();
    internal static readonly string CodeDirectory = AppDomain.CurrentDomain.BaseDirectory;
    internal static readonly string Installation = FindInstallation();
    private static readonly string releases = Path.Combine(Installation, Cache);
    private static readonly object checkLock = new object();
    private static Task<CheckResult> activeCheck;
    private static bool forwarded;
    // The launcher polls this from its existing UI timer while the package downloads.
    private static volatile string availableVersion;
    internal static string AvailableVersion { get { return availableVersion; } }

    internal static string CurrentVersion { get { return channel.version; } }
    internal static string ServerUrl { get { return channel.serverUrl; } }
    internal static string ResourceBaseUrl { get { return channel.resourceBaseUrl; } }
    internal static bool Enabled
    {
        get
        {
            return !string.IsNullOrEmpty(channel.repository) && !string.IsNullOrEmpty(channel.certificate)
                && Environment.GetEnvironmentVariable("TLR_DISABLE_UPDATES") != "1";
        }
    }

    private static Channel ReadChannel()
    {
        using (var stream = typeof(ClientUpdates).Assembly.GetManifestResourceStream("ClientChannel.json"))
        using (var reader = new StreamReader(stream, Utf8))
        {
            var value = new JavaScriptSerializer().Deserialize<Channel>(reader.ReadToEnd());
            if (value == null || ParseVersion(value.version) == null ||
                (!string.IsNullOrEmpty(value.repository) &&
                !Regex.IsMatch(value.repository, @"\A[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\z")))
                throw new InvalidDataException("Invalid client update channel.");
            return value;
        }
    }

    private static string FindInstallation()
    {
        var folder = new DirectoryInfo(CodeDirectory);
        if (folder.Name == CurrentVersion && folder.Parent != null && folder.Parent.Name == Cache)
            return folder.Parent.Parent.FullName;
        return folder.FullName;
    }

    private static Version ParseVersion(string value)
    {
        Version parsed;
        return value != null && value.Length <= 32 && Version.TryParse(value, out parsed) &&
            parsed.Build >= 0 && parsed.Revision < 0 && parsed.ToString() == value ? parsed : null;
    }

    private static string Digest(Stream data)
    {
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(data)).Replace("-", "").ToLowerInvariant();
    }

    private static bool Allowed(string name)
    {
        if (name == "To Love Ru.exe" || name == "Jugar To Love Ru.exe" || name == "Start-Local.ps1"
            || name == "Rollback-Client.ps1" || name == "Client-Updates.md"
            || name == "WebView2.LICENSE.txt" || name == "WebView2.NOTICE.txt") return true;
        // Only a narrow set of client files is legal even in a signed archive.
        return Regex.IsMatch(name, @"\Atools/(?:launcher/|fixtures/(?:base-suit/)?)?[A-Za-z0-9_-][A-Za-z0-9_.-]{0,100}\.(?:py|ps1|css|html|js|json|txt|bin|png|jpg)\z")
            && !Regex.IsMatch(Path.GetFileName(name), @"\A(?:con|nul|prn|aux|com[0-9]|lpt[0-9])\.", RegexOptions.IgnoreCase);
    }

    private static Release Verify(byte[] bytes)
    {
        if (bytes.Length == 0 || bytes.Length > MaxManifest) throw new InvalidDataException("Invalid update descriptor.");
        var json = new JavaScriptSerializer { MaxJsonLength = MaxManifest, RecursionLimit = 8 };
        var envelope = json.Deserialize<Envelope>(Utf8.GetString(bytes));
        if (envelope == null || string.IsNullOrEmpty(envelope.payload) || string.IsNullOrEmpty(envelope.signature))
            throw new InvalidDataException("Incomplete update descriptor.");
        var payload = Convert.FromBase64String(envelope.payload);
        var signature = Convert.FromBase64String(envelope.signature);
        // The trust anchor comes exclusively from the installed executable.
        using (var certificate = new X509Certificate2(Convert.FromBase64String(channel.certificate)))
        using (var rsa = certificate.GetRSAPublicKey())
        {
            if (rsa == null || rsa.KeySize < 3072 ||
                !rsa.VerifyData(payload, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1))
                throw new CryptographicException("Update signature rejected.");
        }
        var result = json.Deserialize<Release>(Utf8.GetString(payload));
        if (result == null || result.product != "TLR-Windows-client-v1" || result.repository != channel.repository ||
            ParseVersion(result.version) == null || result.size <= 0 || result.size > MaxPackage ||
            !Regex.IsMatch(result.sha256 ?? "", @"\A[a-f0-9]{64}\z") ||
            result.files == null || result.files.Count > 512 || !result.files.ContainsKey("Start-Local.ps1") ||
            !result.files.ContainsKey("To Love Ru.exe") || !result.files.ContainsKey("Jugar To Love Ru.exe") ||
            result.files["To Love Ru.exe"] != result.files["Jugar To Love Ru.exe"] ||
            !result.files.ContainsKey("tools/game_window_bridge.py") || !result.files.ContainsKey("tools/start_local_android.ps1"))
            throw new InvalidDataException("Wrong client, channel or release format.");
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var item in result.files)
            if (!Allowed(item.Key) || !paths.Add(item.Key) || !Regex.IsMatch(item.Value ?? "", @"\A[a-f0-9]{64}\z"))
                throw new InvalidDataException("Invalid release file.");
        return result;
    }

    private static void Regular(string path)
    {
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException("Linked update files are not allowed.");
    }

    private static void CheckFolder(string folder, string prefix, Dictionary<string, string> expected, ref long remaining)
    {
        foreach (var path in Directory.EnumerateFileSystemEntries(folder))
        {
            Regular(path);
            string key = prefix + Path.GetFileName(path);
            if (Directory.Exists(path))
            {
                if (!expected.Keys.Any(k => k.StartsWith(key + "/", StringComparison.Ordinal)))
                    throw new InvalidDataException("Unexpected release directory.");
                CheckFolder(path, key + "/", expected, ref remaining);
                continue;
            }
            if (key == Manifest) continue;
            string hash;
            if (!expected.TryGetValue(key, out hash)) throw new InvalidDataException("Unexpected client file.");
            using (var input = File.OpenRead(path))
            {
                remaining -= input.Length;
                if (remaining < 0 || hash != Digest(input))
                    throw new InvalidDataException("Client file verification failed.");
            }
            expected.Remove(key);
        }
    }

    private static void CheckInstalled(string directory, string version)
    {
        Regular(directory);
        var manifest = Path.Combine(directory, Manifest);
        Regular(manifest);
        if (new FileInfo(manifest).Length > MaxManifest) throw new InvalidDataException();
        var release = Verify(File.ReadAllBytes(manifest));
        if (release.version != version) throw new InvalidDataException("Unexpected client version.");
        long budget = MaxExpanded;
        CheckFolder(directory, "", release.files, ref budget);
        if (release.files.Count > 0) throw new InvalidDataException("Incomplete client.");
    }

    private static void CopyBounded(Stream from, Stream to, long limit)
    {
        byte[] buffer = new byte[65536];
        var clock = Stopwatch.StartNew();
        int count;
        while ((count = from.Read(buffer, 0, buffer.Length)) != 0)
        {
            if ((limit -= count) < 0 || clock.Elapsed.TotalMinutes > 5)
                throw new InvalidDataException("Update download exceeded its limits.");
            to.Write(buffer, 0, count);
        }
    }

    private static void Download(string asset, Stream output, int limit)
    {
        // Older Framework hosts may default to TLS 1.0 even on modern Windows.
        // Leave the system default untouched when the OS already chooses TLS.
        if (ServicePointManager.SecurityProtocol != SecurityProtocolType.SystemDefault &&
            (ServicePointManager.SecurityProtocol & SecurityProtocolType.Tls12) == 0)
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var uri = new Uri("https://github.com/" + channel.repository + "/releases/latest/download/" + asset);
        for (int step = 0; step < 5; step++)
        {
            if (uri.Scheme != "https" || !uri.IsDefaultPort || !string.IsNullOrEmpty(uri.UserInfo) ||
                !(uri.Host == "github.com" || uri.Host == "release-assets.githubusercontent.com" ||
                  uri.Host == "objects.githubusercontent.com" || uri.Host == "github-releases.githubusercontent.com"))
                throw new InvalidDataException("Unexpected release redirect.");
            var request = (HttpWebRequest)WebRequest.Create(uri);
            request.UserAgent = "ToLoveRu-Client/" + CurrentVersion;
            request.AllowAutoRedirect = false;
            request.Timeout = request.ReadWriteTimeout = 15000;
            using (var response = (HttpWebResponse)request.GetResponse())
            {
                if ((int)response.StatusCode >= 300 && (int)response.StatusCode <= 399)
                {
                    uri = new Uri(uri, response.Headers[HttpResponseHeader.Location]);
                    continue;
                }
                if (response.StatusCode != HttpStatusCode.OK || response.ContentLength > limit)
                    throw new InvalidDataException("Invalid release response.");
                using (var stream = response.GetResponseStream()) CopyBounded(stream, output, limit);
                return;
            }
        }
        throw new InvalidDataException("Too many redirects for update.");
    }

    // This method is shared by the updater and the disconnected packaging
    // tests. The old installation is never edited, even if extraction fails.
    internal static string Stage(string installation, byte[] descriptor, Stream package)
    {
        var release = Verify(descriptor);
        if (ParseVersion(release.version) <= ParseVersion(CurrentVersion) || package.Length != release.size)
            throw new InvalidDataException("Stale or incomplete update.");
        package.Position = 0;
        if (Digest(package) != release.sha256) throw new InvalidDataException("Invalid package digest.");
        package.Position = 0;
        var cache = Directory.CreateDirectory(Path.Combine(installation, Cache)).FullName;
        Regular(cache);
        var target = Path.Combine(cache, release.version);
        var staging = Path.Combine(cache, ".incoming-" + Guid.NewGuid().ToString("N"));
        if (Directory.Exists(target) || File.Exists(target + ".hold"))
            throw new InvalidOperationException("This version has already been installed or rolled back.");
        Directory.CreateDirectory(staging);
        try
        {
            Regular(staging);
            using (var zip = new ZipArchive(package, ZipArchiveMode.Read, true))
            {
                if (zip.Entries.Count != release.files.Count) throw new InvalidDataException("Unexpected file count.");
                long remaining = MaxExpanded;
                foreach (var item in zip.Entries)
                {
                    if (!release.files.Remove(item.FullName) || item.Length < 0 ||
                        (remaining -= item.Length) < 0 || (item.ExternalAttributes & (int)FileAttributes.ReparsePoint) != 0 ||
                        ((item.ExternalAttributes >> 16) & 0xF000) == 0xA000)
                        throw new InvalidDataException("Unexpected ZIP entry.");
                    var path = Path.Combine(staging, item.FullName.Replace('/', Path.DirectorySeparatorChar));
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    using (var source = item.Open())
                    using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    {
                        CopyBounded(source, output, item.Length);
                        if (output.Length != item.Length) throw new InvalidDataException("Incomplete ZIP entry.");
                    }
                }
            }
            File.WriteAllBytes(Path.Combine(staging, Manifest), descriptor);
            CheckInstalled(staging, release.version);
            Directory.Move(staging, target);
            return release.version;
        }
        finally
        {
            // Only our private, newly generated staging directory is eligible.
            if (Directory.Exists(staging))
            {
                Regular(cache);
                Regular(staging);
                Directory.Delete(staging, true);
            }
        }
    }

    // The Settings button can join an automatic check already in progress.
    // Only the active task is shared. A later manual check always contacts GitHub.
    internal static Task<CheckResult> CheckForUpdateAsync()
    {
        lock (checkLock)
        {
            if (activeCheck == null || activeCheck.IsCompleted)
                activeCheck = Task.Run(() => CheckRelease(Installation, Download));
            return activeCheck;
        }
    }

    private static CheckResult CheckRelease(string installation, Action<string, Stream, int> download)
    {
        if (!Enabled)
            return new CheckResult(Environment.GetEnvironmentVariable("TLR_DISABLE_UPDATES") == "1"
                ? "Updates are disabled by TLR_DISABLE_UPDATES."
                : "This build has no signed update channel.");
        try
        {
            // Separate launcher processes can share an installation with different saves.
            var folder = Path.GetFullPath(installation).TrimEnd(Path.DirectorySeparatorChar).ToUpperInvariant();
            using (var bytes = new MemoryStream(Utf8.GetBytes(folder)))
            using (var gate = new Mutex(false, @"Global\TLR-Update-" + Digest(bytes)))
            {
                try
                {
                    if (!gate.WaitOne(0))
                        return new CheckResult("Another launcher is checking for updates. Try again shortly.", failed: true);
                }
                catch (AbandonedMutexException) { } // We acquired the lock after a previous process exited.
                try { return DownloadRelease(installation, download); }
                finally { gate.ReleaseMutex(); }
            }
        }
        catch (WebException error)
        {
            Trace.WriteLine(error);
            if (error.Response != null) error.Response.Close();
            return new CheckResult("Could not download from GitHub. Check your connection and try again.", failed: true);
        }
        catch (Exception error)
        {
            Trace.WriteLine(error);
            if (error is IOException || error is UnauthorizedAccessException)
                return new CheckResult("Could not read or save the update. Check folder permissions and free space.", failed: true);
            return new CheckResult("Could not verify the client update. Your current version is unchanged.", failed: true);
        }
    }

    private static CheckResult DownloadRelease(string installation, Action<string, Stream, int> download)
    {
        byte[] descriptor;
        using (var data = new MemoryStream())
        {
            download(Manifest, data, MaxManifest);
            descriptor = data.ToArray();
        }
        var release = Verify(descriptor);
        availableVersion = null;
        if (ParseVersion(release.version) <= ParseVersion(CurrentVersion))
            return new CheckResult("Version " + CurrentVersion + " is up to date.");
        var cache = Directory.CreateDirectory(Path.Combine(installation, Cache)).FullName;
        Regular(cache);
        var target = Path.Combine(cache, release.version);
        if (File.Exists(target + ".hold"))
            return new CheckResult("Version " + release.version + " is on hold. Use Rollback-Client.ps1 -Restore to enable it.");
        availableVersion = release.version;
        if (Directory.Exists(target))
        {
            CheckInstalled(target, release.version);
            return new CheckResult("Version " + release.version + " is already verified. Select Restart & update on Home.", release.version);
        }
        var temporary = Path.Combine(cache, ".download-" + Guid.NewGuid().ToString("N"));
        using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None,
            65536, FileOptions.DeleteOnClose))
        {
            download(Archive, stream, release.size);
            var version = Stage(installation, descriptor, stream);
            return new CheckResult("Version " + version + " is ready. Select Restart & update on Home.", version);
        }
    }

    internal static ProcessStartInfo PrepareRestart(string installation, string version, string[] args)
    {
        var target = ParseVersion(version);
        if (!Enabled || target == null || target <= ParseVersion(CurrentVersion))
            throw new InvalidOperationException("No newer client is ready.");
        var cache = Path.Combine(installation, Cache);
        Regular(cache);
        var directory = Path.Combine(cache, version);
        if (File.Exists(directory + ".hold"))
            throw new InvalidOperationException("This update is on hold.");
        CheckInstalled(directory, version);
        // Go through the installed launcher so that normal verification, fallback
        // and rollback still apply, even when running from a version directory.
        var path = Path.Combine(installation, "To Love Ru.exe");
        if (!File.Exists(path)) throw new FileNotFoundException("The installed launcher is missing.");
        var start = new ProcessStartInfo(path, string.Join(" ", args.Select(Launcher.Quote)))
        {
            WorkingDirectory = installation, UseShellExecute = false
        };
        start.EnvironmentVariables.Remove("TLR_CLIENT_RECOVERED");
        return start;
    }

    internal static bool TryForward(string[] args)
    {
        // A child never starts another child. Version folders stay immutable
        // while in use. Multiple launchers may share them without a writer.
        if (!Enabled || new DirectoryInfo(CodeDirectory).FullName != Installation || !Directory.Exists(releases))
            return false;
        try
        {
            Regular(releases);
            foreach (var candidate in Directory.EnumerateDirectories(releases)
                .Select(p => ParseVersion(Path.GetFileName(p))).Where(v => v != null && v > ParseVersion(CurrentVersion))
                .OrderByDescending(v => v).ToArray())
            {
                var path = Path.Combine(releases, candidate.ToString());
                if (File.Exists(path + ".hold")) continue;
                try
                {
                    CheckInstalled(path, candidate.ToString());
                    if (StartVersion(path, args)) return true;
                    // The new client exited before its launcher was ready.
                    File.WriteAllText(path + ".hold", "Startup failed", Utf8);
                }
                catch (Exception error) { Trace.WriteLine(error); }
                forwarded = true;
            }
        }
        catch (Exception error) { Trace.WriteLine(error); }
        return false;
    }

    private const string ReadyVariable = "TLR_CLIENT_READY";
    internal static bool RolledBack
    {
        get { return forwarded || Environment.GetEnvironmentVariable("TLR_CLIENT_RECOVERED") == "1"; }
    }

    private static bool StartVersion(string directory, string[] args)
    {
        var filename = Path.GetFileName(Assembly.GetExecutingAssembly().Location);
        var application = string.Equals(filename, "Jugar To Love Ru.exe", StringComparison.OrdinalIgnoreCase)
            ? "Jugar To Love Ru.exe" : "To Love Ru.exe";
        var start = new ProcessStartInfo(Path.Combine(directory, application), string.Join(" ", args.Select(Launcher.Quote)))
        {
            WorkingDirectory = directory, UseShellExecute = false
        };
        var id = Guid.NewGuid().ToString("N");
        start.EnvironmentVariables[ReadyVariable] = id;
        if (forwarded) start.EnvironmentVariables["TLR_CLIENT_RECOVERED"] = "1";
        using (var ready = new EventWaitHandle(false, EventResetMode.ManualReset, @"Local\TLR-" + id))
        using (var process = Process.Start(start))
        {
            var clock = Stopwatch.StartNew();
            while (!ready.WaitOne(120))
            {
                if (process.HasExited) return ready.WaitOne(0);
                // Never terminate a slow application or start a second game.
                if (clock.Elapsed.TotalSeconds > 30) return true;
            }
            return true;
        }
    }

    internal static bool IsForwarded
    {
        get { return !string.IsNullOrEmpty(Environment.GetEnvironmentVariable(ReadyVariable)); }
    }

    internal static void Ready()
    {
        var id = Environment.GetEnvironmentVariable(ReadyVariable);
        Environment.SetEnvironmentVariable(ReadyVariable, null);
        if (id == null || !Regex.IsMatch(id, @"\A[a-f0-9]{32}\z")) return;
        try
        {
            using (var ready = EventWaitHandle.OpenExisting(@"Local\TLR-" + id)) ready.Set();
        }
        catch (WaitHandleCannotBeOpenedException) { }
    }
}
