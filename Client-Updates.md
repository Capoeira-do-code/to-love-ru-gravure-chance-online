# Windows client updates

Keep the original installation folder and launch **To Love Ru.exe** or **Jugar To Love Ru.exe** from there. A release build checks GitHub on startup and every six hours. If the check fails, the client tries again after 30 minutes. You can continue playing during the download. The next launch uses the new version.

To update from **v1.0.6**, choose **Settings → Check for updates**. Once the launcher verifies the download, finish your game and choose **Restart & update**.

Click the installed version in the launcher to read individual topics. For earlier versions, open **Older release notes** and select a summary.

## What's new in v1.0.7

### Personal photo cards

- **My photo cards** brings together the cards you generated in the selected mode. Open the album from your profile or Collection. Filter by character and switch between newest and oldest. Shared screenshots stay in the gallery.
- **View in 3D** opens one of your saved scenes in a separate window without starting the game. With a saved scene, the viewer can show the pose even when the preview image is missing. **Full view** expands the visible area and **Card frame** restores the portrait crop.
- **Online** viewing is read-only. You need a compatible server, the local game files and your linked Windows launcher. A public profile or web login does not give access to a private 3D scene.
- **Offline** cards remain available after restarting. The album keeps original photos when available. If an older card opens with a centered view, play offline once and close the game normally to refresh the saved framing.

### Offline studio and in-game camera

- Open **3D photo mode** from your offline profile. Pick a character to open a starting scene. Resize the preview and open **Edit scene** beside it to choose an outfit, pose, expression, background and accessory. Move the frame slider to pause at a particular moment.
- Switching characters keeps compatible selections. The viewer uses character-specific scale, outfit colors, hair animation and saved gaze targets when available. **Restore card** returns to the saved setup.
- The 3D viewer now attaches accessories at the correct points and uses the matching hand grip. The eyelids also follow the selected expression more closely.
- **In the viewer**, drag to orbit, right-drag to pan and scroll to zoom. **Center** fits the character in the window.
- **In the game**, choose **Settings → Gameplay → Offline camera** before starting. **Standard** keeps the original controls. **360° rotation** removes the horizontal turn limit. **Free camera** adds **Shift + right drag** to pan in **Shot** and **Pro Shot**. Choose **Reset** to recenter.

### Story reader and game log

- **Read story** opens main episodes, side stories and events in a separate reader. Search by title, select an episode, then click or use the arrow keys to move through the dialogue. Character expressions follow the lines.
- The reader now places eyes and mouths at the correct coordinates. This fixes the duplicate features that appeared above the face in the Episode 13 epilogue.
- Right-click a locked episode to unlock it for the reader. Reading and reader unlocks leave quest completion and rewards unchanged.
- In **Game log**, search for a quest, filter by result or review a recent team. Check cleared stages, battle wins and saved cards from the profile.

### Profiles and launcher windows

- Right-click either launcher portrait to choose **Online** or **Offline**. Click normally to open the selected Club. Your online portrait uses the same picture and crop as your account.
- In the offline Club, open **Edit profile** to preview a name, bio, profile color or photo. **Choose from PC** saves a local picture for the Club. **Use team leader** restores the default. Your saved display name appears in the game on the next offline launch.
- In **Edit offline profile**, check the last stage you played and choose a story or battle skip beside the inventory. Select **Owned** to see items in your save, **Changes only** to review edits, or press **Ctrl+F** to search. **Advanced** opens the local editor directly.
- Keep Player Club and Settings open while using other windows. Animated loading screens appear while the Club and story reader prepare each view. Switch between **Studio** and **Sakura** in **Settings → Appearance → Theme** in either Club.
- **Gameplay** explains the effect of each option. **Transfer data** and other in-game dialogs follow the launcher theme.

### Offline wardrobe and shops

- With the game closed, open **Collection → Wardrobe**. Select **Show locked** or **Locked only** to find missing pieces. Click or right-click a piece to unlock it, remove it or edit an outfit quantity. Right-click editing is also available in **Items**.
- Keep up to 99 copies of one outfit and 1,000 outfits in total. Poses, backdrops and accessories stay unique. The 11 starter pieces and existing cards are preserved. Changes apply at the next offline launch.
- Click coins, gems or Friend Points at the top of the Club. Enter an amount or choose **Max**, check the new balance and confirm. You can adjust balances and collect rewards from the Club while playing offline. Once the main menu has loaded, you can do this without opening an in-game shop first. New outfits appear when the game reloads your inventory.
- Switch between **Coin Shop** and **Gem Shop** at the top of either shop. Choose a free gem pack or enter an amount. **Gem Shop → Offline options → Infinite gems** remembers your balance and refills it to 999,999,999 when your inventory loads or the shop reopens. Turn it off to restore the previous balance.

### Advanced and the offline Club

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

### Backups, updates and compatibility

- Close offline play, the Club, reader, 3D viewer, Advanced and Settings. In **Edit offline profile**, select **Export save**. Keep the `.tlrsave` file private. It contains your game progress, local profile, photos, play time and gameplay preferences.
- On the destination PC, install the game files, leave several GB free and select **Import save**. Choose a trusted backup. The launcher checks it and keeps your previous save in `offline-backups`.
- Updated servers check the launcher version before online play. If yours is too old, open **Settings → Check for updates**. Finish your game and choose **Restart & update** when ready. Offline play remains available.
- Click the installed version in the launcher to read notes offline. Choose a topic or **Read all changes**. **Older release notes** lists each version with a short summary. Select one to read its details. **Back to history** returns to your reading position.

## What's new in v1.0.6

- **Launcher.** Home has new angled buttons. For future updates, use **Restart & update** next to the version number once the download is verified. Finish any game sessions and file installations first. Click the version number to read the current notes, then open **Older release notes** or **Credits** separately.
- **Offline camera.** Turn on **Gameplay → Offline play → 360° Shot rotation** to rotate the camera horizontally without a drag limit in **Shot** and **Pro Shot**. This option starts off and applies on your next offline launch.
- **Player Club.** Your pinboard is now your profile cover. Undo and redo edits before saving. Scroll down to see the photos and rare pulls that a player has shared with you.
- **Game log.** Browse activity by day. Open **Dates** to set a range, or narrow the list by category or keyword.
- **Gem packs.** Preview the original pack sizes and prices in the shop. Payments are disabled. Free gem claims still depend on the server's allowance.

**On updated servers**

- **Contests.** After the tutorial, enter up to five photo cards in an active round. The game and Player Club share vote energy. Each vote costs one unit. **Skip** is free.
- **New online accounts.** Start with eight basic outfits, one pose, one background and one accessory. Create your first photo card in the tutorial. Existing players keep their collections.

## What's new in v1.0.5

- Explore redesigned profiles, pinboards, galleries and Feed. Open a photo to like it, comment or use the three-dot menu.
- New online profiles start with **Everyone** visibility, including visitors without an account. Adjust each section in **Privacy**. Your saved choices stay in place.
- Check item effects and your remaining balance before buying. Look up orders in **Shop → Purchase history** and filter your activity in **Game log → All**.
- Compare rewards, costs and drop rates before each Gacha draw.
- Missing English menu labels are back. Updated in-game guides and notices explain how the current service works.

## What's new in v1.0.4

**Faster first launch**

- English menus and dialogue are ready to install. In testing, the first offline launch took 57.7% less time with downloads complete.
- Online play downloads only the game files it needs.
- Interrupted downloads resume from the last verified part. Your saves and settings stay in place.

## What's new in v1.0.3

- Choose **Settings → Check for updates** to check for a new release at any time.
- Click the version number in the launcher, such as **v1.0.3**, to open **Release notes** and **Credits**.

## What's new in v1.0.2

- New installations select the community server at `toloveru.fitnessapp.win` for online play.
- Existing installations keep their saved addresses, certificates and local play preferences.

## What's new in v1.0.1

- The first Windows release brought English play and desktop controls.
- A separate offline profile keeps local progress on your PC. Your online account provides access to Player Club, the shop and trading.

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
.\New-ClientRelease.ps1 -Version 1.0.7 -Repository 'owner/client' -SigningKey $key -Password $password -OutputDirectory "$HOME\TLR-1.0.7"
```

Use `-ServerUrl` to override the default HTTPS game server, `https://toloveru.fitnessapp.win/`. New profiles and older automatic saves without a server pick up this default. The launcher keeps existing custom addresses, CA certificates and saved **On this PC** selections.

The optional `-ResourceBaseUrl` sets a download folder. For numbered parts use an HTTPS directory ending in `/resources/v1/` or a GitHub Release ending in `/releases/download/resources-v1/`. The built-in source is the [game data release](https://github.com/Capoeira-do-code/to-love-ru-gravure-chance-online/releases/tag/resources-v1). Existing player preferences take precedence.

3. For this channel, attach all 16 numbered `tlr-104-*.pak.*` files to the **v1.0.4** GitHub Release with **ToLoveRu-client.zip** and **ToLoveRu-client.json**. Keep the names unchanged. Mark the completed release **Latest**. Keep both `resources-v1` and `v1.0.4` available when publishing later clients. A custom mirror can serve the new parts alongside its original parts in `/resources/v1/`. The build script creates local files only. Never publish your PFX or password.
4. For **v1.0.5** and later updates, increase the version and attach only **ToLoveRu-client.zip** and **ToLoveRu-client.json** to the corresponding GitHub Release. Mark it **Latest** once both files are verified. Switching signing keys or repositories requires a new trusted installation.

## Verification

Download the first ZIP from a trusted source. The launcher checks later updates using a pinned RSA public key and SHA-256. It verifies the signature, repository, version, ZIP size and digest, then each extracted file. This signature covers the update manifest and is independent of Windows Authenticode.

Updates are limited to 512 files, 96 MiB compressed and 256 MiB extracted. The launcher rejects older versions, duplicate entries, links and unexpected paths. It activates a version only after verification finishes.

## Credits

- **Made with love by Capoeira do Code**
- **aza (@azadonut on Discord)** provided the English APK.
- **Coded by ChatGPT OpenAI**
