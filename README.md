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
| Shift + right drag | Pan in Free camera mode while playing offline |
| F10 | Focus the game toolbar |
| F11 | Toggle full screen |

Move the pointer to the top center of the game window to show the toolbar. Use **Stop** to end a session cleanly. If the screen stutters or stays black, try **Settings → Display → Graphics → Compatibility** and restart the game.

Choose **Settings → Gameplay → Offline camera** for your next offline session. **Standard** keeps the original Shot and Pro Shot controls. **360° rotation** lets you turn all the way around with a long left drag. **Free camera** also lets you hold **Shift** and drag with the right mouse button to pan. Combine panning, rotation and zoom to position the camera within the scene. Select **Reset** to recenter.

## Offline Player Club

Once the game files are installed, open **Edit offline profile**. Player Club and Settings can stay open while you use other windows. Animated loading screens appear as the Club and reader open.

In **Edit offline profile**, check the last stage you played and choose a story or battle skip beside the inventory. Select **Owned** to see items in your save, **Changes only** to review edits, or press **Ctrl+F** to search. **Advanced** opens the local editor directly.

| Edit offline profile | Offline Player Club |
| --- | --- |
| ![Offline progress, inventory and the Advanced shortcut](docs/screenshots/profile.png) | ![Local profile with story and saved card shortcuts](docs/screenshots/offline.png) |

| Read story | 3D photo mode |
| --- | --- |
| ![Unlocked episodes in the story selector](docs/screenshots/reader.png) | ![3D preview with camera controls and an Edit scene button](docs/screenshots/studio.png) |
| The reader opens in its own window. Choose a main episode, side story or event. Click or use the arrow keys to read. Character expressions follow the dialogue. Right-click a locked episode to unlock it for the reader. Quest progress stays unchanged. | Pick a character to open the starting scene. Resize the preview and open **Edit scene** on the right. Changing characters keeps compatible items. Choose **None** for the gym uniform, idle pose, neutral expression, empty backdrop or no accessory. Drag to orbit, right-drag to pan and scroll to zoom. Select **Center** to frame the model. |

**Viewer fixes in v1.0.7.** The 3D viewer now attaches accessories at the correct points and uses the matching hand grip. The eyelids also follow the selected expression more closely. The reader now places eyes and mouths at the correct coordinates. This fixes the duplicate features that appeared above the face in the Episode 13 epilogue.

Use **Player Club → Edit profile** to change your offline display name, bio, profile color or picture. **Choose from PC** saves a local copy. **Use team leader** restores the default picture. The name appears in the game on your next offline launch. Your custom picture stays in the launcher and Club.

**Game log** shows cleared stages, battle wins and saved cards. Filter quests by result or search your recent teams.

## Back up offline play

Close offline play, the offline Club, reader, 3D preview, Advanced and Settings. In **Edit offline profile**, select **Export save**. Keep the resulting `.tlrsave` private. It contains your game data, offline Club profile, photos, play time and gameplay preferences. Your online account and server settings stay on the PC.

To move your progress, install the game files on the destination PC and select **Import save** there. Only import a trusted file and allow several GB of free space. The launcher checks the backup and saves your previous progress under `offline-backups` before replacing it.

If the server requires a newer launcher for online play, choose **Settings → Check for updates**. Offline play remains available.

## Advanced and the offline Club

Open **Advanced** directly from **Edit offline profile**, from the offline **Player Club** or from **Edit profile**. This dedicated editor lets you add and remove entries for your local save. Open **Gacha**, **Events**, **Contests**, **Shop** or **Inbox** in the Club to play or collect rewards, even during an offline game.

| Page | What you can set up |
| --- | --- |
| Gacha | Create a banner, choose a currency and set a cost per draw. Set the cost to zero for free draws. Give each prize a quantity and a weight. A prize with weight 2 is twice as likely as one with weight 1. |
| Events | Set a start time, duration and goal for stages cleared or cards collected. Track your progress and claim the reward once you reach the goal. |
| Contests | Choose a theme, dates and an optional character. Set a limit of one to five cards and enter your own photo cards. Entries are private and stay on this PC. |
| Shop | Set up offers and packs for the offline Club. Choose an item or outfit, quantity, price and the number of hours between purchases. |
| Inbox | Send a gift manually or schedule a one-time, daily or weekly gift. Gifts go straight to your inventory. Open Inbox to review recent gifts and rewards. |

**Coin Shop** in Advanced controls which items appear in the in-game offline shop. Reopen that shop to see your selection. Hiding an item leaves the copies you own in your inventory.

**Welcome** displays your message for 15 seconds at game entry and when you open the Club. In **Notices**, choose a schedule and preview the font, color and formatting of each announcement. **Inbox** lists your last 24 rewards and gifts.

- Set daily or lifetime draw limits in **Gacha**. Zero allows unlimited draws. Repeat events and contests to open new claims or start a fresh ranking each round.
- In **Shop offers**, set an hourly cooldown or renew an offer daily, every Monday or on the first day of each month. Set the price to zero for a free gem pack.
- **Daily rewards** lets you choose a reward for each of ten login days and repeat the cycle after day ten. It advances once per UTC login day, even if you open the game and Club several times.
- **Save changes** applies your settings to the local save. Pause a rule to keep it for later. Removing a rule keeps rewards already received.

| Advanced editor | Offline Gacha |
| --- | --- |
| ![Advanced settings for the local save](docs/screenshots/advanced.png) | ![Gacha banner and offline draw controls](docs/screenshots/draws.png) |
| **Events** | **Contests** |
| ![Progress toward an offline event reward](docs/screenshots/events.png) | ![Private contest for personal photo cards](docs/screenshots/contests.png) |

## Offline collection and shops

With offline play closed, open **Player Club → Collection → Wardrobe**. Click or right-click a piece to remove it or change the number of outfit copies. Choose **Show locked** or **Locked only** to find removed pieces, then **Unlock** to restore them. Revival v014 starts with all pieces unlocked. You can own up to 99 copies of one outfit and 1,000 outfits in total. Poses, backdrops and accessories are unique. The 11 starter pieces and existing cards stay intact. **Items** also supports right-click edits. Changes apply on your next offline launch.

In **Offline Player Club**, click your coins, gems or Friend Points (FP) at the top. Enter an amount or choose **Max**, check the new balance and confirm. Each balance is capped at 999,999,999. You can adjust balances and collect rewards from the Club while playing offline. Once the main menu has loaded, you can do this without opening an in-game shop first. New outfits appear when the game reloads your inventory. If the game is closed, you will see the new balance on your next offline launch.

While playing offline, use the button at the top of **Coin Shop** or **Gem Shop** to switch shops. Items are free. Enter a gem amount or choose a free bundle under **Gem packs**, then confirm. **Offline options → Infinite gems → Turn on** saves your balance and refills it to 999,999,999 whenever the game loads your inventory or you reopen Gem Shop. **Turn off** restores your previous balance.

## Player Club

Right-click either launcher portrait to select **Online** or **Offline**. Click the portrait or **Profile** to open the selected Club. You can also select your name or rank during a game. **Edit offline profile → Player Club** always opens the local collection. The launcher shows your linked online portrait or the team leader when you have no custom portrait.

In either mode, **Gallery → My photo cards** shows your own cards with a verified image. Use the arrow keys to browse and click a picture to zoom. Images from **Share** stay in the social gallery. Select **View in 3D** in the launcher to explore your card. **Full view** expands the view and **Card frame** restores the portrait format. For online cards this is a read-only preview requiring a compatible server and local game files. In the offline editor choose **Restore card** to return to the original settings. The viewer leaves your card unchanged. If an older scene opens centered, close offline play normally to refresh its saved camera.

Sign in through the game on a compatible server to use the online features below.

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

Online **Gem packs** are for display only. This server will never accept payments. **Claim gems** uses your free allowance when the server offers one.

Choose **Settings → Appearance → Theme** in either Club to switch between **Studio** (light) and **Sakura** (dark). The screenshots use test profiles. Your balances, event listings and available features depend on your save and server.

## Game files

Leave **Files → Download URL** blank to use GitHub. Version 1.0.4 downloads [prebuilt game files](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/v1.0.4) and the APK needed for your mode from [Game data v1](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/resources-v1). A fresh English setup uses about 576 MiB online or 580 MiB offline, plus any missing Python and Android components. The launcher verifies the downloads against the [startup index](tools/startup-packs.json) and [APK index](tools/resource-packs.json). If the new parts are unavailable, it can still prepare the files locally using Revival.

Online play can install 742 game files directly. Offline play extracts the same files from Revival, which also lets you switch to online play without downloading them again. Your device, settings and saves stay on your PC.

- **Interrupted download?** Open **Files** and click **Download** again. The launcher reuses verified parts.
- **Already have the game?** Choose **Import APK** or **Import folder** for the original 1.11.2 and Revival v014 packages.
- **Installing from another PC?** Put the 15 original APK parts in `resources\v1` and the four `tlr-104-english.pak.*` parts in `resources\startup-104` under the folder containing **To Love Ru.exe**. The twelve `tlr-104-assets.pak.*` parts are optional when you already have Revival. Keep the filenames unchanged.

## Updates

Open the original **To Love Ru.exe** each time. It checks for signed updates and applies them on the next launch.

Choose **Settings → Check for updates** to check manually. Once a signed update is ready, close any active game and use **Restart & update** next to the version number. Click the version number and choose a topic or **Read all changes**. **Older release notes** lists each earlier version with a short summary. Select one to read its details, then **Back to history** to return to the same spot. **Credits** opens a separate page.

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

- **Made with love by Capoeira do Code**
- **aza (@azadonut on Discord)** provided the English APK.
- **Coded by ChatGPT OpenAI**
