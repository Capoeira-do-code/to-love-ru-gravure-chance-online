# Windows client updates

Keep the original installation folder and launch **To Love Ru.exe** or **Jugar To Love Ru.exe** from there. A release build checks GitHub on startup and every six hours. If the check fails, the client tries again after 30 minutes. You can continue playing during the download. The next launch uses the new version.

## What's new in v1.0.4

**The first English offline launch took 57.7% less time** on our test PC. The median fell from 177.9 to 75.2 seconds, saving 102.6 seconds.

- The launcher installs 113 prepared files, including English dialogue, menu graphics and catalogs. A fresh setup can skip downloading the translation model and generating the English files locally.
- Online play can install 742 game files directly. Offline play uses the copies inside Revival. The launcher transfers new files to Android in batches and verifies them against SHA-256 hashes.
- If a part is unavailable, the launcher can use the previous setup process. It keeps existing saves and settings.

We measured three fresh installations per version, from starting Play Offline setup to the launcher's game-ready signal. The packages, Android image and runtime dependencies were already available locally. Internet download time varies and is outside this measurement.

## What's new in v1.0.3

- Choose **Settings → Check for updates** to check for a new release at any time.
- Click the version number in the launcher, such as **v1.0.3**, to open **Release notes** and **Credits**.

## Roll back an update

If an update fails verification or cannot initialize, the original launcher tries an earlier version. To hold back the most recent update manually, close the game and run the first command in Windows PowerShell from the original installation folder. Use the second command to undo the hold.

```powershell
.\Rollback-Client.ps1
.\Rollback-Client.ps1 -Restore
```

Add `-Version 1.0.4` to target a specific installed update. To start the original version once, set `$env:TLR_DISABLE_UPDATES = '1'` and open the launcher from that PowerShell window.

The client keeps each verified update under `.client-releases`. Your saves, settings, game files and Android tools live outside those folders. Rolling back changes the code that runs and leaves your progress alone.

## Build a release for your own channel

Use Windows PowerShell 5.1 and .NET Framework 4.8. The regular source build has automatic updates disabled. To distribute updates, choose a public GitHub repository and keep the same signing key for the life of that channel.

1. For a **new channel only**, create a signing key outside the repository. Back it up securely and keep its password separate.

```powershell
$key = Join-Path $HOME 'TLR-signing.pfx'
$password = Read-Host 'Signing password' -AsSecureString
.\New-ClientSigningKey.ps1 -Path $key -Password $password
```

2. From the repository root, build a version with three numeric components. Replace the sample repository with your own and choose a new output directory. For an existing channel, set `$key` and `$password` to the original credentials.

```powershell
.\New-ClientRelease.ps1 -Version 1.0.4 -Repository 'owner/client' -SigningKey $key -Password $password -OutputDirectory "$HOME\TLR-1.0.4"
```

Use `-ServerUrl` to override the default HTTPS game server, `https://toloveru.fitnessapp.win/`. New profiles and older automatic saves without a server pick up this default. The launcher keeps existing custom addresses, CA certificates and saved **On this PC** selections.

The optional `-ResourceBaseUrl` sets a download folder. For numbered parts use an HTTPS directory ending in `/resources/v1/` or a GitHub Release ending in `/releases/download/resources-v1/`. The built-in source is the [game data release](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/resources-v1). Existing player preferences take precedence.

3. For this channel, attach all 16 numbered `tlr-104-*.pak.*` files to the **v1.0.4** GitHub Release with **ToLoveRu-client.zip** and **ToLoveRu-client.json**. Keep the names unchanged. Mark the completed release **Latest**. Keep both `resources-v1` and `v1.0.4` available when publishing later clients. A custom mirror can serve the new parts alongside its original parts in `/resources/v1/`. The build script creates local files only. Never publish your PFX or password.
4. For subsequent updates, increase the version and repeat steps 2 and 3. Switching signing keys or repositories requires a new trusted installation.

## Verification

Download the first ZIP from a trusted source. The launcher checks later updates using a pinned RSA public key and SHA-256. It verifies the signature, repository, version, ZIP size and digest, then each extracted file. This signature covers the update manifest and is independent of Windows Authenticode.

Updates are limited to 512 files, 96 MiB compressed and 256 MiB extracted. The launcher rejects older versions, duplicate entries, links and unexpected paths. It activates a version only after verification finishes.

## Credits

- **Made by Capoeira do code**, who led the project and made the key decisions.
- **aza (@azadonut on Discord)** provided the English APK.
- **ChatGPT (OpenAI)** handled technical development.
