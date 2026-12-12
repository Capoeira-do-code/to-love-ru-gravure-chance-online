using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Windows.Media.Imaging;

internal static class LauncherArtwork
{
    private const string StockApk = "gravure-chance-1.11.2.apk";
    private const string RevivalApk = "tologra-revival-v014.apk";
    private const long StockLength = 67529719;
    private const long RevivalLength = 531688420;
    private const string ArtworkEntry = "res/mipmap-xxxhdpi-v4/ic_launcher.png";
    private const int ArtworkLength = 54335;
    private const string ArtworkHash = "B85E2CF338CB24F4B965FE7FBD03079FA1CDE91B56E2567BAC1D3161FC3CCBB6";
    private const string SchoolArchive = "bg_img/bg_img_009.lzs";
    private const int SchoolArchiveLength = 20868;
    private const string SchoolArchiveHash = "DB641331DB47FCFF7A5E9D5308E09972B0134ED7820406E0FD28D84346F76463";
    // The verified raw archive contains one JPEG, bg005_a.jpg, in its first slot.
    private const int SchoolImageOffset = 132;
    private const int SchoolImageLength = 20690;

    public static BitmapSource ReadGameArtwork(string state, string project)
    {
        var cache = Path.Combine(state, "data", "apks");
        var candidates = new[] { Path.Combine(cache, RevivalApk), Path.Combine(cache, StockApk),
            Path.Combine(project, RevivalApk), Path.Combine(project, StockApk) };
        try
        {
            foreach (var apk in candidates.Concat(Directory.EnumerateFiles(project, "*1.11.2*.apk")).Distinct())
            {
                var art = ReadPackageAsset(apk, ArtworkEntry, ArtworkLength, ArtworkHash);
                if (art != null)
                    using (var stream = new MemoryStream(art, false))
                        return LauncherSettings.ReadArtwork(stream, 192);
            }
        }
        catch (IOException failure) { Trace.WriteLine(failure); }
        catch (UnauthorizedAccessException failure) { Trace.WriteLine(failure); }
        return null;
    }

    public static BitmapSource ReadGameScene(string state, string project)
    {
        var data = Path.Combine(state, "data");
        var archivePath = Path.Combine(data, "recovered-assets", SchoolArchive);
        byte[] archive = null;
        if (File.Exists(archivePath))
        {
            try
            {
                using (var stream = File.Open(archivePath, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
                    if (stream.Length == SchoolArchiveLength)
                        archive = ReadVerifiedAsset(stream, SchoolArchiveLength, SchoolArchiveHash);
            }
            catch (IOException failure) { Trace.WriteLine(failure); }
            catch (UnauthorizedAccessException failure) { Trace.WriteLine(failure); }
        }
        if (archive == null)
        {
            const string assetPath = "assets/offline/dl/res/assets/" + SchoolArchive;
            archive = ReadPackageAsset(Path.Combine(data, "apks", RevivalApk), assetPath, SchoolArchiveLength, SchoolArchiveHash)
                ?? ReadPackageAsset(Path.Combine(project, RevivalApk), assetPath, SchoolArchiveLength, SchoolArchiveHash);
        }
        if (archive == null)
            return null;
        try
        {
            using (var image = new MemoryStream(archive, SchoolImageOffset, SchoolImageLength, false))
                return LauncherSettings.ReadArtwork(image, 300);
        }
        catch (FileFormatException failure) { Trace.WriteLine(failure); }
        catch (NotSupportedException failure) { Trace.WriteLine(failure); }
        return null;
    }

    private static byte[] ReadPackageAsset(string path, string entryName, int length, string digest)
    {
        if (!File.Exists(path))
            return null;
        try
        {
            using (var file = File.Open(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            {
                if (file.Length != StockLength && file.Length != RevivalLength)
                    return null;
                using (var apk = new ZipArchive(file, ZipArchiveMode.Read))
                {
                    var member = apk.GetEntry(entryName);
                    if (member == null || member.Length != length)
                        return null;
                    using (var entry = member.Open())
                        return ReadVerifiedAsset(entry, length, digest);
                }
            }
        }
        catch (InvalidDataException failure) { Trace.WriteLine(failure); }
        catch (IOException failure) { Trace.WriteLine(failure); }
        catch (UnauthorizedAccessException failure) { Trace.WriteLine(failure); }
        return null;
    }

    private static byte[] ReadVerifiedAsset(Stream stream, int length, string digest)
    {
        using (var reader = new BinaryReader(stream))
        using (var sha = SHA256.Create())
        {
            var bytes = reader.ReadBytes(length);
            if (bytes.Length != length || stream.ReadByte() != -1 ||
                BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "") != digest)
                return null;
            return bytes;
        }
    }
}
