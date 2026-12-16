using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

// Only the isolated, stopped API 28 device and the local Club belong to this save.
internal static class OfflineSave
{
    private const long MiB = 1024L * 1024;
    private const string Device = "offline-device/";
    private const string Disk = Device + "avd/GravureRevivalOffline28.avd/";
    private const string Photos = Device + "collection-photos/";
    private const string Settings = "controller/settings.json";
    private const string Clock = "controller/offline-playtime";
    private const string Manifest = "TLR-Offline-v1.sha256";
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    private static readonly string[] Bases = { "userdata-qemu.img", "encryptionkey.img" };
    private static readonly string[] Disks = Bases.SelectMany(name => new[] { Disk + name, Disk + name + ".qcow2" }).ToArray();
    private static readonly string[] Preferences = {
        "BaseSuit", "EnglishMode", "SkipTutorial", "SkipGameplay", "UnlockQuests",
        "OfflineFreeShotCamera", "OfflinePanShotCamera", "AnimateHomeCharacter",
        "LocalPhotoPractice", "SeasonalEvents", "IncludeTrainingEvents"
    };
    private static readonly Dictionary<string, long> Files = new Dictionary<string, long>(StringComparer.Ordinal)
    {
        { Device + "story-unlocks.json", 4096 }, { Device + "club-activities.json", 65536 },
        { Device + "profile-settings.json", MiB }, { Device + "profile-snapshot.json", 4 * MiB },
        { Device + "profile-applied.txt", 256 }, { Device + "collection-badge.json", 1024 },
        { Device + "collection-snapshot.json", 16 * MiB }, { Device + "english-assets.flag", 256 },
        { Device + "native-english.flag", 256 }, { Device + "offline-catalog-english.flag", 256 },
        { "controller/offline-club.json", MiB / 2 }, { Clock, 32 }, { Settings, MiB }
    };

    // Filenames are exact, ordinal matches. The archive never supplies destination
    // directories, AVD definitions, credentials, command lines or SDK paths.
    private static long Limit(string name)
    {
        long limit;
        if (Files.TryGetValue(name, out limit)) return limit;
        if (Disks.Contains(name)) return name.Contains("encryptionkey") ? 8 * MiB : 9 * 1024 * MiB;
        if (name.StartsWith(Photos, StringComparison.Ordinal) &&
            Regex.IsMatch(name.Substring(Photos.Length), @"\A[a-f0-9]{64}\.jpg\z")) return 4 * MiB;
        throw new InvalidDataException("This backup contains an unexpected file.");
    }

    private static string Local(string root, string name)
    {
        string path = root;
        foreach (var part in name.Split('/'))
        {
            path = Path.Combine(path, part);
            try
            {
                if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Offline saves cannot use redirected files or folders.");
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
        return path;
    }

    private static List<string> Current(string root)
    {
        var names = Files.Keys.Concat(Disks).Where(n => File.Exists(Local(root, n))).ToList();
        string folder = Local(root, Photos.TrimEnd('/'));
        if (Directory.Exists(folder))
            foreach (var file in Directory.EnumerateFiles(folder, "*.jpg"))
                if (Regex.IsMatch(Path.GetFileName(file), @"\A[a-f0-9]{64}\.jpg\z"))
                    names.Add(Photos + Path.GetFileName(file));
        return names;
    }

    private static Dictionary<string, object> ReadObject(string path)
    {
        var json = new JavaScriptSerializer { MaxJsonLength = 16 * (int)MiB, RecursionLimit = 64 };
        var data = json.Deserialize<Dictionary<string, object>>(File.ReadAllText(path, Utf8));
        if (data == null) throw new InvalidDataException("The saved profile is empty.");
        return data;
    }

    private static byte[] ExportSettings(string path)
    {
        // Include implicit defaults too. Restoring an older profile must reset
        // options that the player on the destination PC previously enabled.
        var json = new JavaScriptSerializer();
        var settings = LauncherSettings.Read(path, json);
        var local = Preferences.ToDictionary(key => key,
            key => (bool)typeof(LauncherSettings).GetProperty(key).GetValue(settings, null));
        return Utf8.GetBytes(json.Serialize(local));
    }

    // Only selected gameplay booleans travel between PCs. Preserve the local
    // endpoint, artwork paths and all other destination-specific settings.
    private static void MergeSettings(string state, string stage)
    {
        var source = Local(stage, Settings);
        if (!File.Exists(source)) return;
        var current = Local(state, Settings);
        var json = new JavaScriptSerializer();
        var merged = File.Exists(current) ? ReadObject(current)
            : json.Deserialize<Dictionary<string, object>>(json.Serialize(LauncherSettings.Defaults()));
        foreach (var pair in ReadObject(source))
        {
            if (!Preferences.Contains(pair.Key) || !(pair.Value is bool))
                throw new InvalidDataException("The offline preferences are invalid.");
            merged[pair.Key] = pair.Value;
        }
        File.WriteAllText(source, json.Serialize(merged), Utf8);
        LauncherSettings.Read(source, json);
    }

    private static long Big(byte[] data, int start, int count = 4)
    {
        long value = 0;
        for (int i = start; i < start + count; ++i) value = (value << 8) | data[i];
        return value;
    }

    private static void CheckDevice(string root, List<string> names)
    {
        if (!Disks.Any(names.Contains)) return; // Local profile before the very first game.
        if (!Disks.All(names.Contains)) throw new InvalidDataException("The offline device is missing part of its save.");
        foreach (string image in Bases)
        {
            string path = Local(root, Disk + image);
            long size = new FileInfo(path).Length;
            if (image == Bases[0] ? size != 4096 * MiB && size != 6144 * MiB && size != 8192 * MiB : size != MiB)
                throw new InvalidDataException("Unexpected offline device size.");
            // The managed emulator uses QCOW2 v3 with a raw sibling as its
            // sole backing store. Reject absolute paths, URIs, alternate data
            // files and incompatible features before a disk can reach QEMU.
            using (var raw = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.None))
            using (var overlay = new FileStream(path + ".qcow2", FileMode.Open, FileAccess.Read, FileShare.None))
            {
                byte[] h = new BinaryReader(overlay).ReadBytes(65536);
                if (h.Length < 65536 || Big(h, 0) != 0x514649fb || Big(h, 4) != 3 ||
                    Big(h, 20) != 16 || Big(h, 24, 8) != size || Big(h, 32) != 0 ||
                    Big(h, 60) != 0 || Big(h, 72, 8) != 0 || Big(h, 100) != 104 ||
                    Big(h, 8, 8) != 280 || Big(h, 16) != image.Length ||
                    Encoding.ASCII.GetString(h, 280, image.Length) != image ||
                    Big(h, 104) != 0xe2792aca || Big(h, 108) != 3 || Encoding.ASCII.GetString(h, 112, 3) != "raw" ||
                    Big(h, 120) != 0x6803f857 || Big(h, 124) != 144 || Big(h, 272, 8) != 0)
                    throw new InvalidDataException("The offline disk format or backing file is incompatible.");
            }
        }
    }

    private static void CheckSize(string name, long size)
    {
        if (size <= 0 || size > Limit(name))
            throw new InvalidDataException("An offline save file has an invalid size.");
    }

    private sealed class CopyProgress
    {
        private readonly IProgress<string> progress;
        private readonly string label;
        private readonly long total;
        private long copied;
        private long last = -1;
        private readonly byte[] buffer = new byte[1024 * 1024];
        public CopyProgress(IProgress<string> progress, string label, long total)
        {
            this.progress = progress;
            this.label = label;
            this.total = Math.Max(1L, total);
        }
        internal string Copy(Stream source, Stream output, long size)
        {
            using (var hash = new SHA256Cng())
            {
                int read;
                while ((read = source.Read(buffer, 0, buffer.Length)) > 0)
                {
                    if ((size -= read) < 0) throw new InvalidDataException("The save exceeds its advertised size.");
                    hash.TransformBlock(buffer, 0, read, null, 0);
                    output.Write(buffer, 0, read);
                    copied += read;
                    long percent = Math.Min(100L, 100L * copied / total);
                    if (percent != last && progress != null)
                    {
                        last = percent;
                        progress.Report(label + "  " + percent + "%");
                    }
                }
                if (size != 0) throw new InvalidDataException("The save is incomplete.");
                hash.TransformFinalBlock(buffer, 0, 0);
                return BitConverter.ToString(hash.Hash).Replace("-", "").ToLowerInvariant();
            }
        }
    }

    private static void Pack(string state, string path, List<string> names, IProgress<string> progress, string label)
    {
        if (!names.Any(n => n != Settings)) throw new InvalidOperationException("No offline save yet. Play offline or save a profile first.");
        CheckDevice(state, names);
        var sizes = names.ToDictionary(n => n, n => new FileInfo(Local(state, n)).Length);
        foreach (var pair in sizes) CheckSize(pair.Key, pair.Value);
        byte[] preferences = ExportSettings(Local(state, Settings));
        sizes[Settings] = preferences.Length;
        CheckBudget(sizes);
        var copy = new CopyProgress(progress, label, sizes.Values.Sum());
        string temp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var file = new FileStream(temp, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None))
            {
                using (var zip = new ZipArchive(file, ZipArchiveMode.Create, true))
                {
                    var hashes = new StringBuilder();
                    foreach (string name in sizes.Keys)
                    {
                        string local = Local(state, name);
                        using (Stream input = name == Settings ? (Stream)new MemoryStream(preferences)
                            : new FileStream(local, FileMode.Open, FileAccess.Read, FileShare.Read))
                        using (var item = zip.CreateEntry(name, CompressionLevel.Fastest).Open())
                        {
                            string digest = copy.Copy(input, item, sizes[name]);
                            if (name.StartsWith(Photos, StringComparison.Ordinal) && name != Photos + digest + ".jpg")
                                throw new InvalidDataException("A saved card photo is damaged.");
                            hashes.Append(digest).Append(' ').Append(name).Append('\n');
                        }
                    }
                    using (var manifest = new StreamWriter(zip.CreateEntry(Manifest).Open(), Utf8))
                        manifest.Write(hashes);
                }
                file.Flush(true);
            }
            if (File.Exists(path)) File.Replace(temp, path, null);
            else File.Move(temp, path);
        }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }

    private static void CheckBudget(Dictionary<string, long> sizes)
    {
        if (sizes.Count > 8192 || sizes.Where(p => !Disks.Contains(p.Key)).Sum(p => p.Value) > 1024 * MiB)
            throw new InvalidDataException("Too much data in this offline profile.");
    }

    private static List<string> Unpack(string stage, string path, IProgress<string> progress)
    {
        using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read))
        using (var zip = new ZipArchive(file, ZipArchiveMode.Read))
        {
            var manifest = zip.GetEntry(Manifest);
            if (manifest == null || manifest.Length > 2 * MiB || zip.Entries.Count > 8193 ||
                zip.Entries.Count(item => item.FullName == Manifest) != 1)
                throw new InvalidDataException("This file is not a supported offline save.");
            var hashes = new Dictionary<string, string>(StringComparer.Ordinal);
            using (var raw = new MemoryStream())
            using (var stream = manifest.Open())
            {
                new CopyProgress(null, null, 0).Copy(stream, raw, manifest.Length);
                foreach (string line in Utf8.GetString(raw.ToArray()).Split(new[] {'\n'}, StringSplitOptions.RemoveEmptyEntries))
                {
                    if (line.Length < 66 || line[64] != ' ' || hashes.ContainsKey(line.Substring(65)))
                        throw new InvalidDataException("The save manifest is damaged.");
                    hashes.Add(line.Substring(65), line.Substring(0, 64));
                }
            }
            var sizes = new Dictionary<string, long>(StringComparer.Ordinal);
            foreach (var entry in zip.Entries)
            {
                string name = entry.FullName;
                if (name == Manifest) continue;
                CheckSize(name, entry.Length);
                if (sizes.ContainsKey(name) || !hashes.ContainsKey(name))
                    throw new InvalidDataException("The offline save has duplicate or unexpected files.");
                sizes.Add(name, entry.Length);
            }
            if (sizes.Count != hashes.Count || !sizes.Keys.Any(n => n != Settings))
                throw new InvalidDataException("The offline save is incomplete.");
            CheckBudget(sizes);
            long total = sizes.Values.Sum();
            var volume = Path.GetPathRoot(stage);
            if (volume.Length == 3 && new DriveInfo(volume).AvailableFreeSpace < total)
                throw new IOException("Free at least " + Math.Ceiling(total / (1024d * MiB)) + " GB on the game data drive to import this save.");
            var copy = new CopyProgress(progress, "Verifying save", total);
            foreach (var pair in sizes)
            {
                string name = pair.Key;
                string target = Local(stage, name);
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                using (var input = zip.GetEntry(name).Open())
                using (var output = new FileStream(target, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    string digest = copy.Copy(input, output, pair.Value);
                    if (digest != hashes[name] || (name.StartsWith(Photos, StringComparison.Ordinal) && name != Photos + digest + ".jpg"))
                        throw new InvalidDataException("An offline file failed its integrity check.");
                }
                if (name == Device + "story-unlocks.json")
                {
                    var grants = new JavaScriptSerializer().DeserializeObject(File.ReadAllText(target, Utf8)) as object[];
                    if (grants == null || grants.Length > 91 || grants.Any(id => !(id is int) || (int)id <= 0))
                        throw new InvalidDataException("Invalid story unlocks in offline save.");
                }
                else if (name.EndsWith(".json", StringComparison.Ordinal)) ReadObject(target);
                long seconds;
                if (name == Clock && (!long.TryParse(File.ReadAllText(target), NumberStyles.None, CultureInfo.InvariantCulture, out seconds)
                    || seconds > TimeSpan.MaxValue.TotalSeconds))
                    throw new InvalidDataException("The saved play time is invalid.");
            }
            var names = sizes.Keys.ToList();
            CheckDevice(stage, names);
            return names;
        }
    }

    // Keep originals on the same volume until every replacement has completed.
    // The portable backup is retained separately after a successful import.
    private static void ReplaceFiles(string state, string stage, List<string> current, List<string> incoming, ref bool keepStage)
    {
        string previous = Path.Combine(stage, "previous");
        var undo = new Stack<Action>();
        try
        {
            var replacing = new HashSet<string>(incoming, StringComparer.Ordinal);
            foreach (string name in current.Union(incoming))
            {
                bool install = replacing.Contains(name);
                if (name == Settings && !install) continue;
                string target = Local(state, name);
                string source = Local(stage, name);
                if (File.Exists(target))
                {
                    string old = Local(previous, name);
                    Directory.CreateDirectory(Path.GetDirectoryName(old));
                    if (install)
                    {
                        File.Replace(source, target, old);
                        undo.Push(() => File.Replace(old, target, null));
                    }
                    else
                    {
                        File.Move(target, old);
                        undo.Push(() => File.Move(old, target));
                    }
                }
                else if (install)
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    File.Move(source, target);
                    undo.Push(() => File.Move(target, source));
                }
            }
        }
        catch
        {
            Exception failure = null;
            while (undo.Count > 0)
            {
                try { undo.Pop()(); }
                catch (Exception ex) { failure = ex; }
            }
            if (failure != null)
            {
                keepStage = true;
                throw new IOException("Could not undo every change. Check offline-backups and " + previous, failure);
            }
            throw;
        }
    }

    internal static string Transfer(string state, bool import, string path, IProgress<string> progress)
    {
        state = Path.GetFullPath(state);
        path = Path.GetFullPath(path);
        if (!path.EndsWith(".tlrsave", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Choose a To Love Ru offline save (.tlrsave).");
        foreach (string folder in new[] { "controller", "offline-device" })
            if (path.StartsWith(Path.Combine(state, folder) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Choose a location outside the active profile.");
        Directory.CreateDirectory(state);
        using (new FileStream(Local(state, ".offline-transfer.lock"), FileMode.OpenOrCreate,
            FileAccess.ReadWrite, FileShare.None, 4096, FileOptions.DeleteOnClose))
        {
            var current = Current(state);
            if (!import)
            {
                Pack(state, path, current, progress, "Exporting offline save");
                return "Saved to " + path;
            }
            string stage = Local(state, ".offline-import-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(stage);
            string backup = null;
            bool keepStage = false;
            try
            {
                var incoming = Unpack(stage, path, progress);
                MergeSettings(state, stage);
                if (current.Any(n => n != Settings))
                {
                    var history = Directory.CreateDirectory(Local(state, "offline-backups"));
                    backup = Path.Combine(history.FullName, "Offline-" +
                        DateTime.Now.ToString("yyyyMMdd-HHmmss-fff", CultureInfo.InvariantCulture) + ".tlrsave");
                    Pack(state, backup, current, progress, "Backing up previous save");
                }
                if (progress != null) progress.Report("Restoring offline profile…");
                CheckDevice(state, current);
                ReplaceFiles(state, stage, current, incoming, ref keepStage);
                return backup == null ? "Offline save imported." : "Imported. Previous save in " + backup;
            }
            finally
            {
                try { if (!keepStage) Directory.Delete(stage, true); }
                catch (IOException ex) { System.Diagnostics.Trace.WriteLine(ex); }
                catch (UnauthorizedAccessException ex) { System.Diagnostics.Trace.WriteLine(ex); }
            }
        }
    }
}
