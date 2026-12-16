using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

// Only the embedded launcher WebView can request these named, pinned archives.
// Nothing is extracted to disk or sent to the server.
internal sealed class ClubScene
{
    private readonly string state, project;
    private readonly Dictionary<string, string> expected = new Dictionary<string, string>();
    private readonly object gate = new object();
    private byte[] animations;

    internal ClubScene(string state, string project)
    {
        this.state = state;
        this.project = project;
        using (var stream = Resource("SceneResources.txt"))
        using (var reader = new StreamReader(stream))
        {
            string line;
            while ((line = reader.ReadLine()) != null)
            {
                string[] fields = line.Split('\t');
                if (fields.Length == 3) expected[fields[2]] = fields[0];
            }
        }
    }

    private static Stream Resource(string name)
    {
        return typeof(ClubScene).Assembly.GetManifestResourceStream(name);
    }

    private static string Art(string name)
    {
        using (var input = Resource(name))
        using (var output = new MemoryStream())
        {
            input.CopyTo(output);
            return Convert.ToBase64String(output.ToArray());
        }
    }

    private byte[] Archive(string file)
    {
        string relative = file.Substring(0, 2) + "/" + file + ".lzs";
        string name = "dl/res/assets/" + relative;
        string digest;
        if (!expected.TryGetValue(name, out digest)) throw new IOException("Unknown 3D resource.");
        string recovered = Path.Combine(state, "data", "recovered-assets", relative);
        byte[] raw = null;
        if (File.Exists(recovered) && new FileInfo(recovered).Length <= 12 * 1024 * 1024)
            raw = File.ReadAllBytes(recovered);
        if (raw == null)
        {
            const string apk = "tologra-revival-v014.apk";
            string path = Path.Combine(state, "data", "apks", apk);
            if (!File.Exists(path)) path = Path.Combine(project, apk);
            if (!File.Exists(path)) throw new IOException("Import Revival v014 in Game files to open 3D photo mode.");
            using (var input = File.OpenRead(path))
            using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
            {
                var member = zip.GetEntry("assets/offline/" + name);
                if (member == null || member.Length > 12 * 1024 * 1024) throw new IOException("Missing 3D resource.");
                using (var entry = member.Open())
                using (var reader = new BinaryReader(entry)) raw = reader.ReadBytes((int)member.Length);
            }
        }
        using (var hash = SHA256.Create())
            if (!String.Equals(BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", ""), digest,
                    StringComparison.OrdinalIgnoreCase))
                throw new IOException("Game files changed. Reimport the original Revival resources.");
        return Expand(raw);
    }

    // Same 4 KiB sliding dictionary as prepare_local_data.expand_compressed_archive.
    private static byte[] Expand(byte[] raw)
    {
        int length = BitConverter.ToInt32(raw, 0) & Int32.MaxValue;
        if (length < 64 || length > 24 * 1024 * 1024) throw new InvalidDataException();
        var output = new byte[length];
        if ((raw[3] & 128) != 0)
        {
            Buffer.BlockCopy(raw, 4, output, 0, length);
            return output;
        }
        var ring = new byte[4096];
        int i = 4, pos = 4078, n = 0;
        while (n < length)
        {
            int flags = raw[i++];
            for (int bit = 1; bit <= 128 && n < length; bit <<= 1)
            {
                int offset = 0, count = 1;
                if ((flags & bit) == 0)
                {
                    offset = raw[i] | ((raw[i+1] & 240) << 4);
                    count = 3 + (raw[i+1] & 15);
                    i += 2;
                }
                for (int j = 0; j < count; ++j)
                {
                    byte value = count == 1 ? raw[i++] : ring[(offset+j) & 4095];
                    output[n++] = ring[pos++ & 4095] = value;
                }
            }
        }
        if (i != raw.Length) throw new InvalidDataException();
        return output;
    }

    internal object Read(string asset, bool suit)
    {
        if (!Regex.IsMatch(asset, @"\A(ch0[1-8]|co[0-9]{2,3}|bg0[1-7]|ac[0-9]{2}|(?:gs|gf|os|gscp|wait)[0-9]{2})\z"))
            throw new IOException("Invalid 3D resource.");
        bool shared = !Regex.IsMatch(asset, "^(ch|co|bg)");
        byte[] data;
        lock (gate)
        {
            if (shared && animations == null) animations = Archive("co_motion");
            data = shared ? animations : Archive(asset);
        }
        var files = new Dictionary<string, string>();
        int count = BitConverter.ToUInt16(data, 0);
        for (int i = 0; i < count; ++i)
        {
            int start = i * 64;
            string name = Encoding.ASCII.GetString(data, start + 16, 48).Split('\0')[0];
            if (shared)
            {
                if (name != "co_com_" + asset + ".bum" && name != "ch_com_" + asset + ".bum" &&
                    name != asset + ".bum" && name != "tex_" + asset + "_01.png") continue;
            }
            else if (!name.EndsWith(".png") && !(name.EndsWith(".bum") &&
                (name == asset + ".bum" || name.StartsWith(asset + "_") && !asset.StartsWith("ch") ||
                 name.StartsWith("co_" + asset + "_gsup") || name.StartsWith(asset + "_gsup")))) continue;
            int offset = BitConverter.ToInt32(data, start + 4);
            int length = BitConverter.ToInt32(data, start + 8);
            files[name] = Convert.ToBase64String(data, offset, length);
        }
        if (suit && asset == "co33")
        {
            files["tex_co33_cos_11.png"] = Art("SuitFabric.png");
            files["tex_co33_collar.png"] = Art("SuitCollar.png");
        }
        if (files.Count == 0) throw new IOException("This pose is unavailable.");
        return files;
    }
}
