# To Love Ru: Gravure Chance for Windows

Play the story in English, build a team of photo cards and clear timed puzzle battles. This unofficial Windows client runs the Android game in a desktop window. You can play offline with a local save or join a compatible community server.

**[Download the Windows client](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/latest/download/ToLoveRu-client.zip)** · [Release notes](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/latest) · [Game files](#game-files) · [Build from source](#build-from-source)

![Windows launcher with Play online, Play offline and Player Club shortcuts](docs/screenshots/launcher.png)

## First launch

Use **64-bit Windows on an x64 PC** with hardware virtualization enabled, .NET Framework 4.8 and the Microsoft Edge WebView2 Runtime. Allow several GB of free space. The launcher checks for Python and the Android Emulator and downloads missing components during setup.

1. Extract the **entire ZIP** to a folder you can write to, such as `Games\To Love Ru` in your home folder.
2. Open **To Love Ru.exe**. Keep your internet connection active during the first setup, even for offline play.
3. Choose **Play online** to join the [community server](https://toloveru.fitnessapp.win/) or **Play offline** to start a local game. The first launch can take several minutes while the launcher prepares the files and starts Android.

New installations use `https://toloveru.fitnessapp.win/` for online play. If your previous installation uses **On this PC**, open **Settings → Connection → Remote server** to switch. Check the address, select **Test connection** and save. You can also enter the HTTPS address of another compatible server here. The **Files** download URL is separate.

**Saves stay separate.** Offline progress lives on this PC. Online progress belongs to your account on the selected server. Switching modes does not transfer cards, items or story progress.

## From story to battle

Read the prologue, choose a leader and a friend, then match tiles before time runs out. **Settings → Gameplay → Play in English** controls the game language. For online play, choose the language used by your server.

| Story | Team selection | Puzzle battle |
| :---: | :---: | :---: |
| ![English prologue in the Sainan shopping district](docs/screenshots/story.png) | ![Stage one team with a leader, a friend and total HP](docs/screenshots/team.png) | ![Timed puzzle board with colored tiles and two enemies](docs/screenshots/battle.png) |

| Control | Action |
| --- | --- |
| Left click or drag | Tap a button or move a tile |
| Mouse wheel | Scroll a list |
| Right drag up or down | Zoom in or out in the camera |
| F10 | Focus the game toolbar |
| F11 | Toggle full screen |

Move the pointer to the top center of the game window to show the toolbar. Use **Stop** to end a session cleanly. If the screen stutters or stays black, try **Settings → Display → Graphics → Compatibility** and restart the game.

For continuous horizontal turns in Shot and Pro Shot, enable **Settings → Gameplay → Offline play → 360° Shot rotation**. Short drags keep the original precision and long drags turn faster. The option starts off and applies on your next offline launch.

## Player Club

Open **Profile** from the launcher or select your name or rank during a game. **Edit offline profile → Collection** shows your local collection. Sign in through the game on a compatible server to use the online features below.

New profiles start with **Everyone** visibility, which includes visitors without an account. Open **Privacy** to choose who can see each section. Your wallet, messages, game log and purchase history stay private.

The profile cover is your pinboard. Use **Edit profile** to crop your pictures, change the theme and arrange photos, stickers and notes. You can undo and redo changes before choosing **Save page**. The feed below the cover shows that player's shared photos and rare pulls.

On an updated server, new online players start with one basic outfit per character, one pose, one background and one accessory. Create your first photo card in the tutorial. Existing collections are preserved.

After the tutorial, open **Contests → Entry** during an active round to submit a card. You can enter up to five. Voting costs one unit of the same vote energy you use in the game. **Skip** is free. Check **Ranking** for standings and **History** for your own votes. Players who cannot see your cards and gallery get an outfit preview instead of your photo.

Open a photo from **Gallery**, **Feed** or a pinboard to like it or leave a comment. The three-dot menu includes card details when available.

| Coin Shop | Marketplace |
| :---: | :---: |
| ![Coin Shop with upgrade materials, energy and camera items](docs/screenshots/shop.png) | ![Marketplace listings with sellers, quantities and unit prices](docs/screenshots/marketplace.png) |
| Review item effects and your balance before buying. Look up previous orders in **Purchase history**. | Browse offers or list spare items for other players. |
| **Gacha** | **Groups** |
| ![Gacha draws with costs, ticket exchanges and drop rates](docs/screenshots/gacha.png) | ![A group post with an item from a member's collection](docs/screenshots/groups.png) |
| Choose a draw and compare rewards, costs and **Drop rates**. | Share photos, poses and items with group members. |

**Game log → All** groups activity by day. Search for a term, select a category or open **Dates** to set a range. Use the other tabs for team lineups, gifts, missions and quest history.

**Gem packs** recreates the original shop for display. This server will never accept payments. **Claim gems** uses your free allowance when the server offers one.

The screenshots use test profiles in the light **Studio** and dark **Sakura** themes. Your balances, event listings and available features depend on your save and server.

## Game files

Leave **Files → Download URL** blank to use GitHub. Version 1.0.4 downloads [prebuilt game files](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/v1.0.4) and the APK needed for your mode from [Game data v1](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/resources-v1). A fresh English setup uses about 576 MiB online or 580 MiB offline, plus any missing Python and Android components. The launcher verifies the downloads against the [startup index](tools/startup-packs.json) and [APK index](tools/resource-packs.json). If the new parts are unavailable, it can still prepare the files locally using Revival.

Online play can install 742 game files directly. Offline play extracts the same files from Revival, which also lets you switch to online play without downloading them again. Your device, settings and saves stay on your PC.

- **Interrupted download?** Open **Files** and click **Download** again. The launcher reuses verified parts.
- **Already have the game?** Choose **Import APK** or **Import folder** for the original 1.11.2 and Revival v014 packages.
- **Installing from another PC?** Put the 15 original APK parts in `resources\v1` and the four `tlr-104-english.pak.*` parts in `resources\startup-104` under the folder containing **To Love Ru.exe**. The twelve `tlr-104-assets.pak.*` parts are optional when you already have Revival. Keep the filenames unchanged.

## Updates

Open the original **To Love Ru.exe** each time. It checks for signed updates and applies them on the next launch.

Choose **Settings → Check for updates** to check manually. Once a signed update is ready, close any active game and use **Restart & update** next to the version number. Click the number to read the current release notes. **Older release notes** and **Credits** open separate pages.

To return to an earlier version, close the game and run `.\Rollback-Client.ps1` from Windows PowerShell in the installation folder. Use `.\Rollback-Client.ps1 -Restore` to re-enable the update. [Updates and rollback](Client-Updates.md) leave your saves intact.

## Build from source

From the repository root in Windows PowerShell, run the following commands with .NET Framework 4.8 installed.

```powershell
.\tools\launcher\Build.cmd
Copy-Item -LiteralPath '.\To Love Ru.exe' -Destination '.\Jugar To Love Ru.exe'
& '.\To Love Ru.exe'
```

Source builds use the same game data and have automatic client updates disabled. The second executable is a shortcut for starting a game directly. This repository contains the Windows client and shared gameplay libraries. Server deployment and the Windows administration app are maintained separately.

With 64-bit Python 3.11 or later, run `py -3 -B -m unittest discover -s tests -p test_startup_packs.py` and `py -3 -B -m unittest discover -s tests -p test_launcher_download.py` to test downloads and recovery. Run `.\tests\test_batch_assets_windows.ps1` to test Android transfers and `.\tests\test_client_updates_windows.ps1` to check signing, version switching and rollback with a temporary key.

## Credits

- **Made by Capoeira do code**, who led the project and made the key decisions.
- **aza (@azadonut on Discord)** provided the English APK.
- **ChatGPT (OpenAI)** handled technical development.
