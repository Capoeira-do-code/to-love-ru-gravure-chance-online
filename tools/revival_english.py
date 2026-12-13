"""Prepare and load a local-only English option for the original client."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from urllib.request import urlopen

import msgpack

from revival_battle_labels_english import EXPANDED_SKILL_DESCRIPTIONS, EXPANDED_SKILL_NAMES, YUKATA_SKILL_FIELDS
from prepare_local_data import ARCHIVE_RECORD, PROJECT, directory, expand_compressed_archive, raw_archive, write_file
from revival_catalog import REVIVAL_APK_SHA256, RevivalCatalog, load_revival_catalog
from revival_chapter_english import CHAPTER_TRANSLATIONS
from revival_chapter_two_english import CHAPTER_TWO_TRANSLATIONS
from revival_event_message_english import EVENT_MESSAGE_OVERRIDES
from revival_final_event_stories_english import FINAL_EVENT_STORY_TRANSLATIONS
from revival_first_event_stories_english import FIRST_EVENT_STORY_TRANSLATIONS
from revival_following_chapter_english import FOLLOWING_CHAPTER_TRANSLATIONS
from revival_gravure_menu_english import WARDROBE_FAMILY_NAMES, costume_family_fields, costume_info
from revival_home_backdrop_english import BACKDROP_FIELDS
from revival_late_chapter_two_english import LATE_CHAPTER_TWO_TRANSLATIONS
from revival_late_chapter_three_english import LATE_CHAPTER_THREE_TRANSLATIONS
from revival_later_event_stories_english import LATER_EVENT_STORY_TRANSLATIONS
from revival_hangout_dialogue_english import HANGOUT_MESSAGES
from revival_pose_ui_english import POSE_CATALOG_NAMES
from revival_review_english import (
    GRAVURE_UNIFORM_BONUS_NAMES,
    CATALOG_OVERRIDES,
    NATIVE_OVERRIDES,
    REVIEWED_CATALOG_NAMES,
    REVIEWED_CATALOG_TEXT,
    REVIEWED_PHOTO_BONUS_NAMES,
    REVIEWED_SYSTEM_TEXT,
    SYSTEM_DIALOG_TEXT,
    localize_gift_box,
    localize_gravure_uniform_bonuses,
)
from revival_side_stories_english import SIDE_STORY_TRANSLATIONS
from revival_skill_english import (
    ACTIVE_SKILL_FIT_NAMES, REVIEWED_ORB_DESCRIPTIONS, REVIEWED_SKILL_FIELDS, translate_skill_description,
)
from revival_social_english import SOCIAL_MESSAGE_OVERRIDES
from revival_story_english import EARLY_STORY_TRANSLATIONS, PLOT_LINE_TRANSLATIONS


MODEL_URLS = (
    "https://data.argosopentech.com/argospm/v1/translate-ja_en-1_1.argosmodel",
    "https://argos-net.com/v1/translate-ja_en-1_1.argosmodel",
)
MODEL_SHA256 = "623e3477959a815eb0a5ef53e09079ae8f1f9d3bbcd230473baf28c03fb83335"
MESSAGE_SHA256 = "05a0e55bae9f2a44da43734b39e999859ed678562bff21f472b499001ef743a0"
STORY_SHA256 = "a4c41b0fcdcda3fc4a78920b4aa03d912092a0c28c96cd86fac3c322c887c0b9"
MODEL_MEMBERS = ("sentencepiece.model", "model/model.bin", "model/shared_vocabulary.txt")
ENGLISH_VERSION = 80
CATALOG_VERSION = 40
_REUSABLE_ENGLISH_MESSAGES = {
    **dict.fromkeys((79, 78, 77), "de93c3a6aef50bc7135dfb4e7f580ce6875508c7feed90761812d4afa959d56a"),
    **dict.fromkeys((76, 75, 74, 73, 72), "1677f82ee148c43e90334ec2c7077811bf156b52756ebe35578583822350b929"),
    71: "275601138ff1fa2eecff4ba193cc032211fa838dbb0c51804c455a2736461474",
    **dict.fromkeys((70, 69, 68), "d0ae6d36050d6376a6b49c6d021e1c1915e96d3c0da89ccca25ed6a0e9e7a4bb"),
    **dict.fromkeys((67, 66, 65, 64), "12aac9019855249158e6e4798f2d253ae9909f5c7def4f4c37e5d239bf0b9ae5"),
    63: "ee1b1868e1c140ff4d4511d5d23fe5ac8d3a87bd778e53a555ea085b0f919945",
    62: "995234dbf06fa86bb0cf1f24d4d200af5a6e92c1fe534a8ea8b7130221d68484",
    61: "88644d24202e55726c315ffa6b1b9a474b6c45f64c65cb0c8c8000999cd5fe53",
}
_REUSABLE_CATALOG_SHA256 = frozenset((
    "f15d0830cffd527d3771e8e8f5d7276c026ed6a0f052a7385da720c1dd5bb549",
    "46f5591c53d6c89f1973c66ebcc77d995ae08cdc393b47a1bd60cc2bfbf5a409",
    "731c545f13feb28d672dc9ef3fd10209c725506b6a1c718c9d80c7f1e2839d3e",
    "946f301e4759578f95f076496c58385d397f68deb465f7322d8586db4a945de0",
    "d795732f127732ac6fe0faa026f02a912b61b21663d5139c8c401143cbe039ec",
    "91f2a4366217ac97aa0e925803f8cd55cd9a7594bb598d9309de7e27f4f76d9e",
    "958afb49dfac9ddd1d6ff72273a63f25b7cc151bb423b953fa330135007445ee",
    "2653fa282b96b608bf66c6fa5c5180c24294f07bd1b8efa34df83ccfc9b863f7",
))
_PREVIOUS_STORY_SHA256 = "20f04f382ddff2136f8c9d2f7132565a34e3e3f6b5aef481bdb6e781ca43a4e4"
_SYSTEM_OVERRIDES = REVIEWED_SYSTEM_TEXT | SYSTEM_DIALOG_TEXT

CATALOG_FIELDS = frozenset((
    "name", "name_s", "description", "message", "card_name", "cos_name", "stage_name", "area_name", "category_name",
))
_JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff65-\uff9f]")
_CONTROL = re.compile(r"[%$\\<>{}\[\]\x00-\x09\x0b-\x1f]")
_FORMAT_TOKENS = (
    r"%(?:%|[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|ll|[hljztL])?[diuoxXfFeEgGaAcsp])"
    r"|(?<![0-9０-９])%[mYHM](?![A-Za-z])|(?<=[0-9０-９])%|\$C[A-Z]?|<COLOR(?:=[0-9A-Fa-f]{6,8}|/)>|\\[nrt]|\[|\]|\r\n|[\r\n\t]"
)
_TOKENS = re.compile(f"({_FORMAT_TOKENS})")
# Match a catalogue percentage before printf. Otherwise `120% of ATK`
# looks like a `% o` conversion that uses the printf space flag.
_CATALOG_TOKENS = re.compile(rf"((?<=[0-9０-９])%(?![A-Za-z0-9%])|{_FORMAT_TOKENS})")
_ASCII_ENGLISH = re.compile(r"[A-Za-z]")
_COUNTDOWN_LABEL = re.compile(r"[0-9]+\.{1,3}")
_SKILL_LINE_BREAK = re.compile(r"(?<=\S)(\r?\n)(?=\S)")
_STORY_EPISODE_TITLE = re.compile(r"第([0-9０-９]+)話(プロローグ|エピローグ)")
_PUNCTUATION = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
_DIALOG_BUTTONS = (
    "Delete", "Decline", "Accept", "Back", "OFF", "ON", "OK", "No", "Yes", "Search", "Confirm",
    "Challenge", "Buy", "Refresh", "Review", "Clear", "Receive", "Activate", "View Rewards", "Check Mask",
    "Options", "Retire", "Back to Game", "Clear Selection", "Exchange", "Sell", "Retry", "Skill Slots", "Upgrade",
    "Pro Shot", "Sell Items", "Sort", "Details", "Create Transfer Code", "Open Mail", "Enter Transfer Code",
    "Share Online", "Repair Data", "Start", "Volume Down", "Volume Up", "Low Snap", "High Snap", "Favorites",
    "Read Terms", "Agree to Terms", "Read Legal Notice", "Continue", "Download", "Use Gems", "Use Coins",
    "Use Friend Points", "Use Event Points", "Use Gacha Ticket", "Gacha Contents", "Restore Defaults",
)
_CHARACTER_NAMES = (
    "Lala", "Momo", "Nana", "Golden Darkness", "Mea", "Haruna", "Yui", "Mikan", "Nemesis", "Riko",
    "Rin", "Run", "Mikado", "Oshizu", "Kyoko", "Risa", "Young Lala", "Tearju", "Saki", "Celine", "Sephie",
)
_SYSTEM_TEXT = {
    1: "Enter your name.\nUp to 10 characters.",
    2: "Enter Name",
    3: "Enter your transfer code.",
    4: "Skip?",
    5: "Tap to return to the menu.",
    7: "Login streak bonus, day %d",
    8: "Gifts received.",
    14: "Upgrade?\n\nMaterials used will be consumed.",
    16: "Not enough materials.",
    17: "Reach the maximum level first.",
    19: "Not enough coins.",
    20: "Loading your save...",
    21: "Checking for updates...",
    22: "An update is ready to download.\n\nYou need these files to play. Wi-Fi is recommended.",
    23: "Downloading update...",
    24: "This download may take longer on mobile data. Wi-Fi is recommended.",
    25: "Increase your maximum energy to start this stage.",
    26: "Not enough energy to start. Spend gems or an item to restore it?",
    28: "Your energy is already full.",
    29: "Not enough gems. Buy more?",
    30: "Energy restored.",
    31: "Gem cost: $CR%d$CE\nAdd $CG%d$C slots each for cards and costumes?",
    33: "Inventory capacity increased.",
    52: "Your card inventory is over capacity.\n$CR%d$CE /$CY%d$CE\n\nExpand your inventory or use or sell spare cards and costumes.",
    54: "Your team is over the cost limit.\n$CR%d$CE /$CY%d$CE\n\nAdjust your team to fit within the limit.",
    60: "Give up this stage?\n\nYou will lose the EXP, coins, and costumes earned so far.",
    61: (
        "Enter your player ID and transfer code when you first start the game to transfer your save.\n"
        "The code is valid for one month. After transfer, the original device can no longer use the save.\n"
        "Some data, including team lineups, is transferred as it was when the code was created.\n\n"
        "Create a transfer code?"
    ),
    64: "Enter your player ID and transfer code.",
    66: "Repairing data redownloads your local game files. Use this if the game keeps crashing and you suspect damaged files.",
    67: "Your progress is kept.\nRepairing data uses a large download, so Wi-Fi is recommended.",
    68: "Repair game data?",
    71: "Your friend limit increased by $CG%d$CE.",
    72: "This gacha is temporarily unavailable. Try again later.",
    73: "Before playing Gravure Chance,\nplease review and accept the Terms of Use.",
    75: "Connecting...\nMake sure you have a stable signal.",
    76: "Confirm these choices?",
    77: "Spend gems or an item to restore energy?",
    79: "Use %s?\n\n%s",
    80: "Gifts %d/%d",
    82: "%dd left",
    83: "%dh left",
    84: "$CR%d$CEm left",
    85: "%ds left",
    86: "Mission progress: %d％",
    89: "Energy cost: %d",
    90: "Battles: %d",
    91: "First-clear reward",
    94: "Share this card?\nOther people can see the shared image. The operators may remove it.",
    95: "Updating photo data...",
    96: "%s is now available.",
    102: "Items you couldn't claim",
    105: "Affinity reward",
    107: "Pose level compensation",
    108: "A gift from the %s bonus.",
    122: "You earned an affinity reward for %s.",
    123: "%s's affinity\n%d\n\nNext affinity reward\n%d more to go\n%s",
    124: "%s's affinity\n%d\n\nAll affinity rewards have been claimed.",
    125: "An unfinished quest was found.\nResume where you left off?\n\n$CR(Leaving still uses the energy.)$CE",
    126: "Start this story?",
    127: "Start this quest?\n\nEnergy %d ➡ $CR%d$CE",
    128: "That character is already the leader.",
    129: "The pose you received is already at maximum level.\nYou received %s x%d instead.",
    130: "Which card do you want to keep?",
    131: "Go to the opening story.",
    132: "Start Fever?",
    134: "Confirm skill\n%s\n%s\n\nActivate this skill?",
    136: "Send this player a friend request?",
    137: "Accept this friend request?",
    138: "Decline this friend request?",
    139: "Remove this friend?",
    140: "Cancel this friend request?",
    141: "Friend request sent.",
    142: "Friend request accepted.",
    143: "Friend request declined.",
    144: "Friend removed.",
    145: "Friend request canceled.",
    146: "No friends",
    147: "No friend requests",
    148: "Spend %s x$CR%d$CE?\nDraw from %s (x%d).",
    149: "Spend %s x$CR%d$CE again?\nDraw from %s (x%d).",
    150: "$CRThis gacha is limited to %s.$CE\n\nSpend %s x$CR%d$CE?\nDraw from %s (x%d).",
    158: "Affinity %d reached!\nYou unlocked %s's exclusive pose, %s.\nStart a Gravure Shot?",
    160: "You can redraw $CRwithout spending gems$CE.",
    161: "Redraw?\nYou can redraw $CRwithout spending gems$CE.\n$CRRedrawing replaces your current results.$CE",
    167: "Games",
    168: "%d",
    170: "%d",
    171: "Entry Card %s",
    172: "[Replace this contest entry?]\n[Entry Card %s] already has a card.\n$CRReplacing [Entry Card %s] resets\n$CRits results for this season.",
    **REVIEWED_SYSTEM_TEXT,
    179: "Entries: %d",
    182: "Vote for [%s]?",
    183: "[Remove this contest entry?]\n$CRRemoving [Entry Card %s] resets\n$CRits results for this season.",
    184: "%dd %dh left",
    197: "You can only change your voting card while the contest is open.",
    199: "Gem cost: $CR%d$CE\nAdd $CG%d$C costume slots?\n$CRApplies to costumes only.$CE",
    205: "Skip",
    207: "Battle %u/%u\nCurrent turn: %s",
    209: "Turn Bonus\n[Target turn %s or earlier. Current %s]\n[%s]\n\nCards earned\n%s\n\nCoins earned\n[Ⓒ×%u]",
    210: "Challenge in progress",
    216: "Give up this quest?\n\nYou will lose the EXP, coins, and cards earned so far.",
    218: "Spend one gem to continue?\n\nGems owned: %d\n\nContinuing restores HP and fills skill gauges.",
    219: "Not enough gems",
    220: "You need a gem to continue.\n\nBuy gems?",
    221: "%s\n\nCurrent skill gauge: %d%%",
    223: "You can't activate this skill while your HP is full.",
    245: "Remove this friend?",
    250: "Login streak bonus, day %d",
    269: "<COLOR=FFFFFF>Ⓔ<COLOR/> Event Points x%dP",
    271: "<COLOR=FFFFFF>Ⓡ<COLOR/> Recycle Points x%dP",
    279: "You received %s.",
    297: "An update is ready to download.\n\nYou need these files to play. Wi-Fi is recommended.",
    299: "Downloading update...\n\nThis may take longer on mobile data.",
    352: "Your card inventory is over capacity.\n%u/%u\n\nExpand the card box or use, reshoot, or sell spare cards.",
    353: "Your card inventory is over capacity.\n%u/%u\n\nUse, reshoot, or sell spare cards.",
    355: "Your party is over the cost limit.\n\nAdjust your party to fit within the limit.",
    369: "This includes cards of rank 3 stars or higher. Upgrade anyway?\n\nMaterial cards will be consumed. Reshooting resets upgrade bonuses.",
    370: "This includes cards or costumes of rank 3 stars or higher. Sell them?",
    371: "Delete this letter?",
    391: "Rank-up bonus!",
    398: "From %m/%d",
    399: "%m/%d",
    405: "Automatic activation\n",
    409: "Gacha is closed.",
    411: "Gravure Chance Terms of Use",
    422: "Last gem purchase\n%Y/%m/%d %H:%M",
    463: "You missed the One Chance Shot.\nPress the shutter before time runs out.",
}
_STATUS_TEXT = {
    4: "HP +%d   Attack +%d   Recovery +%d",
    5: "Affinity",
    10: "Coins",
    13: "Cost",
    14: "Cost %d",
    17: "Team",
    28: "Total HP %d",
    33: "REC",
    34: "Recovery %d",
    43: "Draw x%d",
    49: "Owned x%d",
    50: "Owned: %d /$CY%d$CE",
    51: "Owned: $CR%d$CE /$CY%d$CE",
    52: "Cards and costumes %d/$CY%d$CE",
    53: "Cards and costumes $CR%d$CE/$CY%d$CE",
    54: "%s's affinity\n%d\n\nNext affinity reward\n%d for %s",
    56: "%d turns until activation",
    63: "Purple",
    64: "Pink",
    67: "Beauty",
    68: "Recovery",
    69: "Noble",
    70: "Evil",
    71: "Super",
    72: "Choose a skill slot to change.",
    73: "Select the materials to use.",
    74: "Use the selected materials to upgrade this card?",
    75: "Sell the selected items for %d coins?",
    76: "Sold for %d coins.",
    79: "Change sort order",
    80: "FP +%d",
    81: "Rank Up",
    84: "Items earned",
    85: "Friend Points",
    86: "Rank",
    93: "No skill",
    94: "No leader skill",
    95: "No friend skill",
    96: "No extra skill",
    97: "No extra slots",
}
_TUTORIAL_TEXT = {
    0: "Welcome to Gravure Chance!\nLet's take Momo's first photo.",
    1: "Tap Gravure at the bottom of the screen.",
    2: "This is the Gravure menu.\nChoose a character to make a photo card.",
    3: "Tap New Photo for Momo.",
    4: "Set up the scene for your photo.",
    5: "First, choose a costume for Momo.\nIt sets the card's stats and attributes.",
    6: "Tap the costume slot,\nthen choose Summer Uniform.",
    7: "Creating the card uses up the costume.",
    8: "Now choose a pose for the photo.\nPoses can add a stat bonus.",
    9: "Tap the pose slot and choose Standing 1.",
    10: "Finally, choose a backdrop for the photo.",
    11: "Tap Backdrop and choose Classroom.",
    12: "If you own an accessory,\nyou can add it to the photo.",
    13: "The scene is ready.\nTap Open Camera to frame the shot.",
    14: "This is the Gravure Shot screen.\nTake a photo using the scene you set up.",
    15: "Swipe with one finger\nto change the camera angle.",
    16: "Swipe with two fingers to move\nthe camera without turning it.",
    17: "Move the camera to earn\nan Angle Bonus.",
    18: "Try different camera angles.\nA higher bonus improves the card's stats.",
    19: "Some angles can trigger a light effect.",
    20: "That light lowers the card's stats.",
    21: "When you're ready, tap the shutter\nat the bottom of the screen.",
    22: "Your photo card is ready!",
    23: "Tap OK to continue.",
    24: "Tap Characters below.\nAdd a card before your first battle.",
    25: "This is the Characters menu.\nChoose Edit Team to set up your party.",
    26: "This is Edit Team.\nChoose your cards for battle.",
    27: "Tap Change below the leader slot.",
    28: "Choose Momo, then tap Select Card.",
    29: "Tap a Momo card to add it to your team.",
    30: "Momo is your leader.\nYour team can hold up to three cards.",
    31: "Each character can be on your team\nonly once.",
    32: "Your team is ready. Tap Quests to continue.",
    33: "Tap Quests at the bottom of the screen.",
    34: "Choose a quest area from Main or Events.",
    35: "Under Main, select Tutorial.",
    36: "Blue stages contain story scenes.\nRed stages are battles.",
    37: "Select Tutorial Stage.",
    38: "Choose a helper to join you in battle.",
    39: "Your team is ready. Tap Start.",
    40: "Resuming the puzzle tutorial.",
    41: "Battle is starting. Let's see the controls.",
    42: "The board contains colored orbs.\nMatch pink orbs to recover HP.",
    43: "Your team and helper are shown here.",
    44: "The HP bar shows your team's health.\nThe battle ends in defeat if it reaches zero.",
    45: "The timer shows how long\nyou can move an orb.",
    46: "This shows the enemy's HP.\nThe number shows turns until it attacks.",
    47: "This shows coins and items found so far.",
    48: "Use Menu to pause or adjust the volume.",
    49: "Try moving an orb.\nMatch 3 or more of one color\nin a row or column.",
    50: "Drag the rightmost red orb\nall the way to the left.",
    51: "Three red orbs triggered an attack.\nMore matches and combos do more damage.",
    52: "Match 5 or more orbs of one color\nto hit every enemy at once.",
    53: "Move the red orb on the right one space left.",
    54: "Matching five red orbs hit all enemies.\nUse this when facing a group.",
    55: "To attack with a color, your team\nneeds a card of that color.",
    56: "Next, let's see how enemies take their turns.",
    57: "The number by the enemy's HP bar\nshows the turns until it attacks.",
    58: "Moving an orb advances one turn.\nTry moving the orb in the upper right.",
    59: "The enemy attacked.\nYou lose the battle if your HP reaches zero.",
    60: "Match pink orbs to recover HP.\nMove the pink orb on the right to the left.",
    61: "Your team recovered HP.\nMatch pink orbs when your health is low.",
    62: "Next, let's use a skill.",
    63: "Skills take turns to charge.",
    64: "A flashing icon means a skill is ready.\nTap it to use the skill.",
    65: "Using a skill doesn't advance the turn.\nYou can use skills whenever they are ready.",
    66: "Next, let's try Fever Mode.",
    67: "Clear orbs to charge Fever.\nIts button is left of your team.",
    68: "The Fever button flashes when ready.",
    69: "Tap the Fever button.",
    70: "Fever Mode lasts 10 seconds.\nMake as many orb combos as you can.",
    71: "Your combos add up during Fever.\nYou deal all that damage when Fever ends.",
    72: "Finish the boss with a Fever Combo\nto see the victory animation.",
    73: "Now try it in battle.",
    74: "Use a spare costume\nto upgrade a Gravure card.",
    75: "Tap Characters.",
    76: "Tap Upgrade, Skill Slots, or Pro Shot.",
    77: "The upgrade materials are listed here.\nUse a costume for this upgrade.",
    78: "Select a material and tap Confirm.",
    79: "Combine cards or costumes with the\nsame skill to raise its level.",
    80: "Upgrade complete.",
    81: "At max level, a Gravure card\ncan be reshot with Pro Shot.",
    82: "(Insert a Pro Shot sample image)",
    83: "Next, let's look at the Gravure Contest.\nTap Home.",
    84: "Enter a photo card in the Gravure Contest.\nPlayers vote for their favorite entries.",
    85: "Open the contest from the Home screen.",
    86: "Let's look at the contest screen.",
    87: "Season Theme shows the contest,\nits entry count, and the time left.",
    88: "Tap Details to see the contest rules.",
    89: "Voting costs one point of Vote Energy.",
    90: "Vote Energy recovers over time.\nYou can spend one gem to refill it.",
    91: "The voting area shows two\nsample cards for practice.",
    92: "Tap Vote for the card you prefer.",
    93: "Tap Skip to see a different pair.",
    94: "After skipping, wait for the cooldown\nbefore tapping Skip again.",
    95: "Go to Entry and choose a photo card\nto enter in the contest.",
    96: "Rankings shows the last contest's results.",
    97: "History shows the cards you've voted for.\nYou can send friend requests from there.",
    98: "Earn Contest Points when you vote\nor when someone votes for your entry.",
    99: "Now vote for the card you like best.",
    100: "Vote submitted.",
    101: "Vote for cards you like.\nEnter a card of your own when it's ready.",
    102: "You've finished the tutorial.\nEnjoy Gravure Chance!",
}
_PROFILE_TEXT = {
    1: (
        "Birthday: July 7\nHeight: 165 cm\nWeight: 50.5 kg\nSize: B89-W57-H87\nBlood type: B\n\n"
        "Deviluke's first\nprincess. Cheerful and\nabsent-minded, she\nadores Rito. Her clever\ninventions can cause\ntrouble."
    ),
    2: (
        "Birthday: August 8\nHeight: 151 cm\nWeight: 45 kg\nSize: B80-W54-H79\nBlood type: B\n\n"
        "Deviluke's third\nprincess and Nana's\ntwin. She seems shy,\nbut plans to build\na harem for Rito."
    ),
    3: (
        "Birthday: August 8\nHeight: 151 cm\nWeight: 43 kg\nSize: B68-W54-H77\nBlood type: B\n\n"
        "Deviluke's second\nprincess and Momo's\ntwin. Close to Mea,\nshe's rather shy about\nher figure."
    ),
    4: (
        "Birthday: December 24\nHeight: 153 cm\nWeight: 45 kg\nSize: B75-W52-H77\nBlood type: AB\n\n"
        "An elite assassin who\ncan reshape her body.\nShe came to Sainan to\nkill Rito, then made\nSainan her home."
    ),
    5: (
        "Birthday: November 1\nHeight: 153 cm\nWeight: 44 kg\nSize: B75-W52-H77\nBlood type: O\n\n"
        "Yami's curious sister\nis a living weapon. She\ncan reshape herself,\nenter minds to control\nothers' bodies."
    ),
    6: (
        "Birthday: March 6\nHeight: 160 cm\nWeight: 50 kg\nSize: B79-W56-H82\nBlood type: O\n\n"
        "A top student and\nclass rep, Haruna is\nquiet, modest and kind.\nWhen she panics, she\ncan go wild."
    ),
    7: (
        "Birthday: May 3\nHeight: 162 cm\nWeight: 51 kg\nSize: B88-W59-H87\nBlood type: B\n\n"
        "Yui is strict and fair.\nOn the discipline\ncommittee, she hates\nrudeness. She has a\nsoft side and hides\nher feelings in love."
    ),
    8: (
        "Birthday: November 3\nHeight: 149 cm\nWeight: 41 kg\nSize: B70-W52-H73\nBlood type: O\n\n"
        "Rito's caring little\nsister. People rely on\nher. She gets lonely,\nbut trusts him fully."
    ),
    9: "Nemesis's profile",
    10: "Riko's profile",
    11: "Rin's profile",
    12: "Run's profile",
}
_NATIVE_TEXT = {
    "msg_APIError.bin": {
        76: "Your inventory is full.\nThis gift can't be claimed.",
        86: "You have reached the point limit.\nThese points can't be claimed.",
        88: "You have reached the gem limit.\nThese gems can't be claimed.",
    },
    "msg_Event.bin": {2: "%d times the normal skill level-up chance"},
    "msg_Profile.bin": _PROFILE_TEXT,
    "msg_Status.bin": _STATUS_TEXT,
    "msg_System.bin": _SYSTEM_TEXT,
    "msg_Tutorial.bin": _TUTORIAL_TEXT,
}
_STORY_LABELS = {
    "イントロダクション": "Introduction",
    "エピローグ": "Epilogue",
    "タイトル": "Title",
    "リト": "Rito",
    "「んん……」": '"Mmm..."',
    "唯 プロローグ": "Yui: Prologue",
    "唯 クライマックス": "Yui: Climax",
    "唯 エピローグ": "Yui: Epilogue",
    "美柑 プロローグ": "Mikan: Prologue",
    "美柑 クライマックス": "Mikan: Climax",
    "美柑 エピローグ": "Mikan: Epilogue",
    "ヤミ": "Yami",
    "古手川": "Kotegawa",
    "リト＆春菜": "Rito and Haruna",
    "？？？_ララ": "??? (Lala)",
    "？？？_ヤミ": "??? (Yami)",
    "？？？_ヤドリン星人": "??? (Yadorin Alien)",
    "？？？_ヤドリン王": "??? (King Yadorin)",
    "ヤドリン星人": "Yadorin Alien",
    "ヤドリン王": "King Yadorin",
    "彩南高 教室": "Sainan High classroom",
    "彩南高 昇降口": "Sainan High entrance",
    "「……って」": '"...Wait."',
}
_STORY_EPILOGUES = {
    "月夜のバニートラップ": "The Moonlit Bunny Trap",
    "ララのビキニング・サマー！": "Lala's Bikini Summer!",
    "モモ色ナースのお留守番": "Nurse Momo House-Sits",
    "春菜とエンジョイテニス♪": "Tennis with Haruna",
    "セクシー怪盗メア参上！": "Mea the Phantom Thief Arrives!",
    "唯のドキドキ仮装パーティ": "Yui's Exciting Costume Party",
    "勇者モモの電脳クエスト": "Hero Momo's Cyber Quest",
    "春菜とクリスマスデート": "Christmas Date with Haruna",
    "ララとの温泉旅行": "Hot Springs Trip with Lala",
    "ナナのスウィートバレンタイン": "Nana's Sweet Valentine",
    "ペロペロ天使とゆ～わく悪魔": "The Playful Angel and the Tempting Devil",
    "ラストグラビアチャンス": "The Final Gravure Chance",
}
_STORY_EVENT_PHASES = {
    "プロローグ": "Prologue",
    "クライマックス": "Climax",
    "エピローグ": "Epilogue",
}
_CATALOG_LABELS = {
    "初級": "Beginner",
    "フレポ": "Friend Points",
    "グリーンスキルシード": "Green Skill Seed",
    "パープルスキルシード": "Purple Skill Seed",
    "SR以上確定ガチャチケット": "Guaranteed SR or Better Ticket",
    "ガチャを１回引くチケット\nＳＲ以上が確定している": "One gacha draw with a guaranteed SR or better.",
    "赤ゴーレム": "Red Golem",
    "メイド服": "Maid Uniform",
    "巫女服": "Shrine Maiden Outfit",
    "アピール": "Appeal",
    "にゃんにゃん": "Meow",
    "おいで！": "Come Here!",
    "悩殺": "Charm",
    "ほっこり": "Warmth",
    "クラクラ": "Daze",
    "とんでけ": "Send It Flying",
    "ブツブツ": "Murmur",
    "痙攣": "Spasm",
    "緊縛": "Restraint",
    "気合い一発": "Burst of Spirit",
    "真ノーマル気合い一発": "True Normal Burst of Spirit",
    "真レア気合い一発": "True Rare Burst of Spirit",
    "ノーマル気合い一発": "Normal Burst of Spirit",
    "レア気合い一発": "Rare Burst of Spirit",
    "レアほっこり": "Rare Warmth",
    "すいとる": "Absorb",
    "キングヤドリンシャドー": "King Yadorin Shadow",
    "予備": "Reserved",
    "セクシーサキュバス": "Succubus Outfit",
    "誘惑の香り": "Alluring Scent",
    "出前おまちどー！": "Delivery's Here!",
    "モモニヤリ": "Momo (Grin)",
    "ナナ戸惑い": "Nana (Confused)",
    "唯戸惑い": "Yui (Confused)",
    "美柑呆れ": "Mikan (Exasperated)",
    "美柑微笑み": "Mikan (Smile)",
    "凛デフォルト": "Rin (Default)",
    "凛戸惑い": "Rin (Confused)",
    "凛惚れ": "Rin (Smitten)",
    "ルン戸惑い": "Run (Confused)",
    "キョーコ戸惑い": "Kyoko (Confused)",
    "キョーコ恥ずかしい": "Kyoko (Embarrassed)",
    "里紗戸惑い": "Risa (Confused)",
}
_COLOR_NAMES = dict(zip("赤青緑黄紫桃", ("red", "blue", "green", "yellow", "purple", "pink")))
_COLOR = f"[{''.join(_COLOR_NAMES)}]"
_VALUE = r"[0-9]+(?:\.[0-9]+)?"
_AMOUNT = rf"{_VALUE}(?:%?~{_VALUE})?%?"
_STAT_NAMES = {
    "HP": "HP", "攻撃": "ATK", "攻撃力": "ATK", "回復": "Recovery", "回復力": "Recovery",
    "攻撃と回復": "ATK and Recovery",
}
_NUMBERED_LABELS = {
    "ダミーメッセージ_": "Placeholder message ",
    "コスチューム名": "Costume ",
    "ステータス": "Status ",
    "イベント": "Event ",
}
_COSTUME_NAMES = {
    "マーメイドビキニ": "Mermaid Bikini",
    "レザースーツ": "Leather Suit",
    "夏制服": "Summer Uniform",
    "Ｙシャツ": "Dress Shirt",
    "セーラー服": "Sailor Uniform",
    "チャイナ": "Chinese Dress",
    "バニー": "Bunny Outfit",
    "リブセーター": "Ribbed Sweater",
    "ディバインドレス": "Divine Dress",
    "セクシーサキュバス": "Succubus Outfit",
    "白スクール水着": "White School Swimsuit",
    "白競泳水着": "White Racing Swimsuit",
    "競泳水着": "Racing Swimsuit",
    "エインシェントマミー": "Ancient Mummy",
    "デンジャラスマミー": "Dangerous Mummy",
    "メイド服": "Maid Uniform",
    "おしゃまな王女服": "Precocious Princess Outfit",
    "小悪魔ボーイッシュ": "Boyish Little Devil Outfit",
    "妹系な私服": "Little Sister's Casual Outfit",
    "妹系の私服": "Little Sister's Casual Outfit",
    "ブレスドドレス": "Blessed Dress",
    "フェロモンデビル": "Pheromone Devil",
    "ビーナスビスチェ": "Venus Bustier",
    "エプロン": "Apron",
    "清楚系な私服": "Modest Casual Outfit",
    "セレブレートドレス": "Celebration Dress",
    "空色ワンピース": "Sky Blue Dress",
    "ニンジャ": "Ninja Outfit",
    "クノイチ": "Kunoichi Outfit",
    "クロノスヒーロー": "Chronos Hero",
    "ホーリーエンジェル": "Holy Angel",
    "ラブビスチェ": "Love Bustier",
    "スクール水着": "School Swimsuit",
    "風紀警察": "Disciplinary Police Uniform",
    "おしゃま": "Precocious Outfit",
    "チアガール": "Cheerleader Outfit",
    "ブラッドロリータ": "Crimson Gothic Outfit",
    "パステルスコート": "Pastel Skort",
    "ブレイブビキニ": "Brave Bikini",
    "ボーダービキニ": "Striped Bikini",
    "ダッフルコート": "Duffle Coat",
    "清楚系": "Modest Outfit",
    "キャリアガール": "Office Outfit",
    "キティガール": "Kitty Outfit",
    "体操服": "Gym Uniform",
    "おてんば": "Tomboy Outfit",
    "エンジェルナース": "Angel Nurse",
    "小悪魔キュート": "Cute Little Devil Outfit",
    "キャットガール": "Cat Outfit",
    "ブルマ": "Gym Shorts",
    "アーマードビキニ": "Armored Bikini",
    "白スク": "White School Swimsuit",
    "ピンクメイド": "Pink Maid Uniform",
    "素敵": "Lovely Outfit",
    "カジュアル": "Casual Outfit",
    "巫女服": "Shrine Maiden Outfit",
    "小悪魔ガーリー": "Girly Little Devil Outfit",
    "メイド": "Maid Outfit",
    "変身": "Transformation",
    "黒チャイナ": "Black Chinese Dress",
    "ゴシックロリータ": "Gothic Outfit",
}
_SKILL_LABELS = {
    "プルルン": "Bounce",
    "プルプルン": "Tremble",
    "アゲアゲ": "Pump Up",
    "オートヒール": "Auto Heal",
    "ハイヒール": "High Heal",
    "一閃": "Flash Strike",
    "バーリア": "Barrier",
    "パワワン": "Power Boost",
    "一撃必中・悩殺の術": "Sure Hit Charm Technique",
    "キャッチ": "Catch",
    "サゲサゲ": "Bring Down",
    "幸運のクリスマスドロップツリー": "Lucky Christmas Orb Tree",
    "聖なるクリスマスドロップツリー": "Holy Christmas Orb Tree",
    "ミステリアスステップ": "Mysterious Step",
    "パッションドロップチェンジ": "Passion Orb Shift",
    "ビューティドロップチェンジ": "Beauty Orb Shift",
    "ウィッチズドロップトリック": "Witch's Orb Trick",
    "ホームメイドクッキング": "Home Cooking",
    "ディバインドロップチェンジ": "Divine Orb Shift",
    "真冬の一握りの勇気": "A Spark of Midwinter Courage",
    "コンビネーション…": "Combination...",
    "アタック！！！": "Attack!",
    "横恋慕": "Unrequited Love",
    "失恋": "Heartbreak",
    "すいきった": "Drained",
    "はきだす": "Spit Out",
    "チョキチョキ": "Snip Snip",
    "ちくちく": "Prickle",
    "連続チクチク": "Repeated Prickle",
    "ムチ": "Whip",
    "エクスタシー効果：ＨＰアップ": "Ecstasy Effect - HP Up",
    "エクスタシー効果：攻撃アップ": "Ecstasy Effect - ATK Up",
    "エクスタシー効果：回復アップ": "Ecstasy Effect - Recovery Up",
    "エクスタシー効果：状態異常無効（一度きり）": "Ecstasy Effect - Block One Status Ailment",
    "エクスタシー効果：フィーバー時間延長": "Ecstasy Effect - Extend Fever",
}
_OUTFIT_COLORS = {"茶": "Brown", "赤": "Red", "青": "Blue", "橙": "Orange"}
_AILMENTS = {
    "バインド": "Bind", "ダーク": "Dark", "スリープ": "Sleep", "スキルロック": "Skill Lock",
    "ドロップのオジャマ化": "orb conversion into jammer orbs",
}
_SKILL_PATTERNS = (
    (rf"敵(?P<enemies>全体|\d+体)に(?P<color>{_COLOR})属性の(?P<scale>攻撃の)?(?P<amount>{_AMOUNT})ダメージ",
     "Deal {amount}{scale} {color} damage to {enemies}"),
    (rf"HPを回復の(?P<amount>{_AMOUNT})回復",
     "Restore HP equal to {amount} of Recovery"),
    (rf"(?P<target>自分|{_COLOR}属性全員)のHPを(?P<amount>{_AMOUNT})回復",
     "Restore {amount} HP to {target}"),
    (rf"味方への(?P<color>{_COLOR})属性のダメージを(?P<amount>{_AMOUNT})軽減",
     "Reduce {color} damage taken by allies by {amount}"),
    (rf"自分へのダメージを(?P<amount>{_AMOUNT})軽減",
     "Reduce damage taken by this card by {amount}"),
    (rf"(?P<color>{_COLOR})属性の敵の攻撃を(?P<amount>{_AMOUNT})ダウン",
     "Lower {color} enemies' ATK by {amount}"),
    (rf"(?P<from_color>{_COLOR})色ドロップを、?全て(?P<to_color>{_COLOR})色ドロップに変化",
     "Change all {from_color} orbs to {to_color} orbs"),
    (rf"(?P<color>{_COLOR})色ドロップを、?いくつか同色の強化ドロップに変化",
     "Enhance some {color} orbs"),
    (rf"(?P<color>{_COLOR})ドロップを(?P<count>\d+)個以上消すと、自分の攻撃を(?P<amount>{_AMOUNT})アップ",
     "Matching at least {count} {color} orbs raises this card's ATK by {amount}"),
    (rf"(?P<count>\d+)色以上消すと、自分の攻撃を(?P<amount>{_AMOUNT})アップ",
     "Matching at least {count} colors raises this card's ATK by {amount}"),
    (rf"(?P<count>\d+)コンボ以上で、味方の(?P<color>{_COLOR})属性の攻撃を(?P<amount>{_AMOUNT})アップ",
     "At {count}+ combos, raise {color} allies' ATK by {amount}"),
    (rf"全ドロップに、桃ドロップの(?P<amount>{_AMOUNT})の回復能力を付与",
     "Give all orbs {amount} of a pink orb's healing effect"),
    (rf"(?P<turns>\d+)ターンの間、味方への(?:(?P<color>{_COLOR})属性の)?ダメージを(?P<amount>{_AMOUNT})軽減する",
     "For {duration}, reduce {attribute}damage taken by allies by {amount}"),
    (rf"(?P<turns>\d+)ターンの間、フィーバー時間を(?P<seconds>\d+)秒増やし、",
     "Add {seconds} seconds to Fever for {duration}, and"),
    (rf"敵の攻撃を(?P<turns>\d+)ターン遅延し、",
     "Delay enemy attacks by {duration}, and"),
    (rf"(?P<color>{_COLOR})属性の攻撃を(?P<turns>\d+)ターン(?P<amount>{_AMOUNT})アップ",
     "raise {color} ATK by {amount} for {duration}"),
    (rf"現HPの(?P<amount>{_AMOUNT})分のダメージを与える",
     "Deal damage equal to {amount} of current HP"),
    (rf"ポイズンの被ダメージを(?P<amount>{_AMOUNT})減少",
     "Reduce poison damage taken by {amount}"),
    (rf"親密度が(?P<amount>{_AMOUNT})アップする",
     "Increase affinity by {amount}"),
    (r"攻撃(?P<count>\d+)回目", "Attack {count}"),
)
_SKILL_BUFF = re.compile(
    rf"(?:(?P<turns>\d+)ターンの間、)?(?P<team>味方の|自分の)?(?:(?P<colors>{_COLOR}(?:、{_COLOR})*)属性の"
    rf"(?:味方の)?)?(?P<stat>攻撃と回復|攻撃力?|回復力?|HP)を(?P<amount>{_AMOUNT})アップ(?:する)?"
    rf"(?:,(?P<second>攻撃|回復)を(?P<second_amount>{_AMOUNT})アップ)?"
)


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _text_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _fragments(value: str, tokens: re.Pattern[str] = _TOKENS) -> list[str] | None:
    fragments = tokens.split(value)
    return None if any(_CONTROL.search(text) for text in fragments[::2]) else fragments


def _same_controls(source: str, target: str, tokens: re.Pattern[str] = _TOKENS) -> bool:
    original = _fragments(source, tokens)
    translated = _fragments(target, tokens)
    if original is None or translated is None:
        return False
    return [token for token in original[1::2] if not token.isspace()] == [
        token for token in translated[1::2] if not token.isspace()
    ]


def _catalog_controls_match(source: str, target: str, version: int) -> bool:
    if version >= 3:
        # A full-width percent after a number is a catalogue glyph, not a format specifier.
        source = re.sub(r"(?<=\d)％", "%", source)
        target = re.sub(r"(?<=\d) percent\b", "%", target, flags=re.IGNORECASE)
    return _same_controls(source, target, _CATALOG_TOKENS if version >= 5 else _TOKENS)


def _numbered_label(text: str) -> str | None:
    for prefix, label in _NUMBERED_LABELS.items():
        if text.startswith(prefix) and text[len(prefix):].isascii() and text[len(prefix):].isdecimal():
            return label + text[len(prefix):]
    return None


def _skill_description(line: str) -> str | None:
    line = unicodedata.normalize("NFKC", line)
    if line == "敵全体にポイズンの状態異常を付与":
        return "Poison all enemies"
    if line == "全員のデバフの状態異常を解除":
        return "Remove debuffs from all allies"
    if line == "指定キャラ攻撃%色ドロップを、全てオジャマドロップに変化":
        return "Convert all orbs of the selected character's attack color into jammer orbs"
    if line == "クエスト終了後にバトル参戦キャラが得られる":
        return "Obtain the participating character after the quest"
    resistance = re.fullmatch(rf"(.+?)(?:の付与)?を({_AMOUNT})の確率で回避", line)
    if resistance and resistance[1] in _AILMENTS:
        return f"{resistance[2]} chance to avoid {_AILMENTS[resistance[1]]}"
    for pattern, english in _SKILL_PATTERNS:
        match = re.fullmatch(pattern, line)
        if not match:
            continue
        fields = match.groupdict()
        for key in ("color", "from_color", "to_color"):
            if key in fields:
                fields[key] = _COLOR_NAMES.get(fields[key], "")
        if "turns" in fields:
            turns = fields["turns"]
            fields["duration"] = f"{turns} {'turn' if turns == '1' else 'turns'}"
        if "{attribute}" in english:
            fields["attribute"] = fields["color"] + " " if fields["color"] else ""
        if "enemies" in fields:
            count = fields["enemies"]
            fields["enemies"] = "all enemies" if count == "全体" else ("one enemy" if count == "1体" else f"{count[:-1]} enemies")
            fields["scale"] = " of ATK as" if fields["scale"] else ""
        if "target" in fields:
            target = fields["target"]
            fields["target"] = "this card" if target == "自分" else f"all {_COLOR_NAMES[target[0]]} cards"
        if "amount" in fields:
            fields["amount"] = fields["amount"].replace("~", "-")
        return english.format_map(fields)

    buff = _SKILL_BUFF.fullmatch(line)
    if not buff:
        return None
    turns, team, colors, stat, amount, second, second_amount = buff.groups()
    if colors:
        color_names = "/".join(_COLOR_NAMES[color] for color in colors.split("、"))
        subject = f"{color_names} allies'" if team != "自分の" else f"this {color_names} card's"
    else:
        subject = {"味方の": "allies'", "自分の": "this card's"}.get(team)
    english = f"Raise {subject + ' ' if subject else ''}{_STAT_NAMES[stat]} by {amount.replace('~', '-')}"
    if second:
        english += f" and {_STAT_NAMES[second]} by {second_amount.replace('~', '-')}"
    return english + (f" for {turns} {'turn' if turns == '1' else 'turns'}" if turns else "")


def _catalog_label(source: str, character_names: dict[str, str]) -> str | None:
    combined = source.split("＆")
    if len(combined) > 1 and all(name in _CATALOG_LABELS or name in _SKILL_LABELS for name in combined):
        return " + ".join(_CATALOG_LABELS.get(name) or _SKILL_LABELS[name] for name in combined)
    for character in character_names:
        if source.startswith(character + "の"):
            outfit, _, action = source[len(character) + 1:].partition("で")
            label = _outfit_name(outfit) or _SKILL_LABELS.get(outfit)
            move = _CATALOG_LABELS.get(action) or _SKILL_LABELS.get(action)
            if label and (not action or move):
                return f"{character_names[character]}'s {label}" + (f" - {move}" if move else "")
            return None
    rarity = re.fullmatch(r"スキルロックガード([NRS])", unicodedata.normalize("NFKC", source))
    if rarity:
        return f"Skill Lock Guard ({rarity[1]})"
    debug = re.fullmatch(rf"デバッグ仕様殲滅ダメージ_({_COLOR})", source)
    if debug:
        return f"Debug Annihilation Damage - {_COLOR_NAMES[debug[1]].title()}"
    return None


def _outfit_name(source: str) -> str | None:
    if source in _COSTUME_NAMES:
        return _COSTUME_NAMES[source]
    variant = re.fullmatch(r"(.+)[(（]([茶赤青橙])[)）]", source)
    if variant and variant[1] in _COSTUME_NAMES:
        return f"{_COSTUME_NAMES[variant[1]]} ({_OUTFIT_COLORS[variant[2]]})"
    return None


def _skill_text(source: str) -> str | None:
    normalized = unicodedata.normalize("NFKC", source)
    tradeoff = re.fullmatch(
        rf"(\d+)ターンの間、味方の({_COLOR})属性の攻撃が({_AMOUNT})\s*アップするが、敵からの攻撃も({_AMOUNT})アップする",
        normalized,
    )
    if tradeoff:
        turns, color, allies, enemies = tradeoff.groups()
        return (f"For {turns} turns, raise {_COLOR_NAMES[color]} allies' ATK by {allies.replace('~', '-')}.\n"
                f"Enemy attacks also increase by {enemies}.")
    double_attack = re.fullmatch(
        rf"敵(\d+)体に攻撃力の({_AMOUNT})ダメージの\s*({_COLOR})、({_COLOR})属性二回攻撃", normalized
    )
    if double_attack:
        count, amount, first, second = double_attack.groups()
        enemy = "one enemy" if count == "1" else f"{count} enemies"
        return (f"Attack {enemy} twice, with {_COLOR_NAMES[first]} and {_COLOR_NAMES[second]},\n"
                f"for {amount.replace('~', '-')} of ATK damage.")
    lines = [_skill_description(line) for line in source.splitlines()]
    if lines and all(lines):
        return "\n".join(lines)
    return None


def _catalog_curated(catalog: RevivalCatalog, character_names: dict[str, str]) -> dict[str, str]:
    entries = {**_CATALOG_LABELS, **_SKILL_LABELS}
    entries["イチャラブ級【高難度】"] = "Lovey-Dovey Tier (High Difficulty)"
    for table_id in (1, 10, 14, 24, 28):
        rows = msgpack.unpackb(catalog.tables[table_id].payload, raw=False, strict_map_key=False)["data"]["data"]
        for row in rows:
            for field in row.keys() & CATALOG_FIELDS:
                source = row[field]
                if not isinstance(source, str):
                    continue
                target = None
                if table_id == 14 and field == "description":
                    target = translate_skill_description(source) or _skill_text(source)
                elif table_id in (1, 14) and field in ("card_name", "cos_name", "name"):
                    target = _catalog_label(source, character_names)
                elif table_id == 10 and field == "description":
                    gift = re.fullmatch(r"スキルアップアイテムと\n(.+)へのプレゼントが入手できます", source)
                    if gift and gift[1] in character_names:
                        target = f"Obtain skill-up items and gifts for {character_names[gift[1]]}."
                elif table_id == 24:
                    color = re.fullmatch(rf"強化タマゴ獲得【({_COLOR})】", source)
                    event = re.fullmatch(rf"緊急開催！\s+クリアで({_COLOR})属性の強化素材をゲット！", source)
                    if color:
                        target = f"{_COLOR_NAMES[color[1]].title()} Upgrade Eggs"
                    elif event:
                        target = f"Limited event! Clear for {_COLOR_NAMES[event[1]]} upgrade materials."
                elif table_id == 28 and field == "description":
                    outfit = re.fullmatch(r"(普通の|神ってる)(.+)", source)
                    if outfit and (label := _outfit_name(outfit[2])):
                        quality = "Standard" if outfit[1] == "普通の" else "Divine"
                        target = f"{quality} {label}"
                if target and _catalog_controls_match(source, target, CATALOG_VERSION):
                    entries[source] = target
    entries.update(CATALOG_OVERRIDES)
    return entries


def _english_line(text: str) -> str | None:
    text = unicodedata.normalize("NFKC", text).translate(_PUNCTUATION).strip()
    if text.isascii() and _ASCII_ENGLISH.search(text) and not _CONTROL.search(text) and "??" not in text:
        return text
    return None


def _is_catalog_source(value: object, version: int) -> bool:
    return isinstance(value, str) and (
        _JAPANESE.search(value) is not None or (version >= 5 and value in CATALOG_OVERRIDES)
    )


def _catalog_text(catalog: RevivalCatalog) -> set[str]:
    return {
        value
        for table in catalog.tables.values()
        for row in msgpack.unpackb(table.payload, raw=False, strict_map_key=False)["data"]["data"]
        for field, value in row.items()
        if field in CATALOG_FIELDS and _is_catalog_source(value, CATALOG_VERSION)
    }


def _costume_families(catalog: RevivalCatalog, translations: dict[str, str], version: int) -> dict[tuple[int, int], str]:
    payload = catalog.tables[28].payload
    rows = msgpack.unpackb(payload, raw=False, strict_map_key=False)["data"]["data"]
    names: dict[tuple[int, int], set[str]] = {}
    for row in rows:
        name = row["name"]
        revised = WARDROBE_FAMILY_NAMES.get(row["cos_type"]) if version >= 36 else None
        label = revised or _english_line(translations.get(_text_key(name), name))
        if label:
            names.setdefault((row["cos_type"], row["cos_color"]), set()).add(label)
    return {key: next(iter(labels)) for key, labels in names.items() if len(labels) == 1}


def apply_english_catalog(catalog: RevivalCatalog, cache: Path) -> RevivalCatalog:
    """Apply prepared English catalog text."""
    saved = json.loads(cache.read_text(encoding="utf-8"))
    version = saved.get("format") if isinstance(saved, dict) else None
    if type(version) is not int or not 1 <= version <= CATALOG_VERSION or saved.get("apk_sha256") != REVIVAL_APK_SHA256:
        raise ValueError("The English cache does not match the pinned Revival catalog.")
    pose_names = saved.get("pose_names") if version >= 29 else {}
    if version >= 29 and pose_names != POSE_CATALOG_NAMES:
        raise ValueError("The English cache does not match the pinned pose names.")
    hangout_messages = saved.get("hangout_messages") if version >= 31 else {}
    if version >= 31 and hangout_messages != HANGOUT_MESSAGES:
        raise ValueError("The English cache does not match the pinned Hangout dialogue.")
    translations = saved.get("translations")
    tokens = _CATALOG_TOKENS if version >= 5 else _TOKENS
    if not isinstance(translations, dict) or any(
        re.fullmatch(r"[a-f0-9]{64}", key) is None or not isinstance(value, str) or not value
        or not value.isascii()
        or not (_ASCII_ENGLISH.search(value) or (version >= 5 and _COUNTDOWN_LABEL.fullmatch(value)))
        or _fragments(value, tokens) is None
        for key, value in translations.items()
    ):
        raise ValueError("The English cache contains an invalid translation.")

    families = _costume_families(catalog, translations, version) if version >= 25 else {}
    scene_and_skill_fields = {6: BACKDROP_FIELDS, 14: REVIEWED_SKILL_FIELDS} if version >= 36 else {}
    tables = {}
    for table_id, table in catalog.tables.items():
        reply = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)
        reviewed_names = REVIEWED_CATALOG_NAMES.get(table_id, {}) if version >= 34 else {}
        photo_bonus_names = REVIEWED_PHOTO_BONUS_NAMES.get(table_id, {}) if version >= 35 else {}
        if version >= 39 and table_id == 9:
            photo_bonus_names = photo_bonus_names | GRAVURE_UNIFORM_BONUS_NAMES
        reviewed_fields = scene_and_skill_fields.get(table_id, {})
        new_families = version >= 36 and table_id == 28
        compact_skills = version >= 37 and table_id == 14
        orb_descriptions = REVIEWED_ORB_DESCRIPTIONS if version >= 38 and table_id == 14 else {}
        for row in reply["data"]["data"]:
            family_fields = costume_family_fields(row, families) if new_families else {}
            for field in row.keys() & CATALOG_FIELDS:
                value = row[field]
                if _is_catalog_source(value, version):
                    if table_id == 30 and field == "message" and str(row["id"]) in hangout_messages:
                        target = hangout_messages[str(row["id"])]
                    elif field == "description" and value in orb_descriptions:
                        target = orb_descriptions[value]
                    else:
                        target = translations.get(_text_key(value))
                    if target is not None:
                        if not _catalog_controls_match(value, target, version):
                            raise ValueError(f"English text in master table {table_id} changes the game's formatting.")
                        if version >= 6 and table_id == 14 and field == "description":
                            # The combat scroller removes line breaks before drawing.
                            # Keep a word boundary for it and the break for full panels.
                            target = _SKILL_LINE_BREAK.sub(r" \1", target)
                        row[field] = target
            if version >= 33 and table_id == 14 and row["type"] == 3:
                if expanded_name := EXPANDED_SKILL_NAMES.get(row["id"]):
                    row["name"] = expanded_name
                if expanded_description := EXPANDED_SKILL_DESCRIPTIONS.get(row["id"]):
                    row["description"] = expanded_description
            if table_id == 4 and (pose_name := pose_names.get(str(row["id"]))):
                row["name"] = pose_name
            if version >= 32 and table_id == 1:
                character_id = row["use_chara_id"]
                placeholder = f"Character {character_id}"
                if 1 <= character_id <= len(_CHARACTER_NAMES) and row["card_name"] == placeholder:
                    character_name = _CHARACTER_NAMES[character_id - 1]
                    row["card_name"] = character_name
                    if row["cos_name"] == f"{placeholder} costume":
                        row["cos_name"] = f"{character_name}'s Costume"
            if version >= 25 and table_id == 1 and row.get("cos_description") == "":
                row["cos_description"] = costume_info(row, families, _CHARACTER_NAMES)
            if version >= 38 and table_id == 1 and row["id"] == 20023100:
                row["cos_name"] = "Momo's Summer Uniform"
            if reviewed_names and (names := reviewed_names.get(row["id"])):
                row.update(names)
            if photo_bonus_names and (photo_bonus_name := photo_bonus_names.get(row["id"])):
                row["name"] = photo_bonus_name
            fields = reviewed_fields.get(row.get("id"), family_fields)
            row.update(fields)
            if version >= 40 and table_id == 14 and row["id"] == 243870001:
                # The Friend Points result displays this leader skill in a one-line field.
                row["description"] = "5+ combo: Yel ATK/REC+400/50%"
            if table_id == 14 and "description" in fields:
                row["description"] = _SKILL_LINE_BREAK.sub(r" \1", row["description"])
            if compact_skills:
                skill_id = row["id"]
                if label := ACTIVE_SKILL_FIT_NAMES.get(skill_id):
                    row["name"] = label
                row.update(YUKATA_SKILL_FIELDS.get(skill_id, {}))
        # The stock client caches tables by their decimal last_date.
        # Advance only tables changed by each English cache format.
        if version >= 40 and table_id == 14:
            revision_offset = 41
        elif version >= 39 and table_id == 9:
            revision_offset = 40
        elif version >= 38 and table_id in (1, 14):
            revision_offset = 39
        elif version >= 37 and table_id == 14:
            revision_offset = 38
        elif version >= 36 and table_id in (1, 6, 14, 28):
            revision_offset = 37
        elif photo_bonus_names:
            revision_offset = 36
        elif table_id == 14:
            # Local Help reserves the first master table's date plus one.
            # Skip that shared offset so the live English client reloads T14.
            revision_offset = 34 if version >= 33 else 32 if version == 32 else min(version, 28)
        elif version >= 34 and table_id in REVIEWED_CATALOG_NAMES:
            revision_offset = 35
        elif table_id == 1 and version >= 32:
            revision_offset = 32
        elif table_id == 30 and version >= 31:
            revision_offset = 31
        elif table_id == 18 and version >= 30:
            revision_offset = 30
        elif table_id == 4 and version >= 29:
            revision_offset = 29
        elif table_id == 6 and version >= 28:
            revision_offset = 28
        else:
            revision_offset = min(version, 25)
        revision = str(int(table.revision) + revision_offset)
        reply["data"]["last_date"] = revision
        # The native 1.11.2 reader predates MessagePack's str8 marker (0xd9).
        tables[table_id] = replace(table, revision=revision, payload=msgpack.packb(reply, use_bin_type=False))
    return replace(catalog, tables=MappingProxyType(tables))


def _message_archive(source: Path, digest: str = MESSAGE_SHA256) -> list[tuple[str, int, bytes]]:
    packed = source.read_bytes()
    if hashlib.sha256(packed).hexdigest() != digest:
        raise ValueError(f"The original {source.name} does not match the supported version.")
    return _message_members(packed)


def _message_members(packed: bytes) -> list[tuple[str, int, bytes]]:
    """Unpack an already verified message archive, including in-memory overlays."""
    declared_size, = struct.unpack_from("<I", packed)
    if declared_size & 0x80000000:
        expanded = packed[4:]
        expanded_size = len(expanded)
        if declared_size != (0x80000000 | expanded_size):
            raise ValueError("Invalid raw message archive size.")
    else:
        expanded_size = declared_size
        expanded = expand_compressed_archive(packed, expanded_size)

    count, = struct.unpack_from("<H", expanded)
    members = []
    for index in range(count):
        _, kind, offset, length, member_id, tag = ARCHIVE_RECORD.unpack_from(expanded, index * ARCHIVE_RECORD.size)
        if member_id != index or offset + length > expanded_size:
            raise ValueError("Invalid original message archive index.")
        name = tag.split(b"\0", 1)[0].decode("ascii")
        members.append((name, kind, bytes(expanded[offset:offset + length])))
    return members


def _message_strings(payload: bytes) -> list[str]:
    first_offset, = struct.unpack_from("<I", payload)
    offsets = (*struct.unpack_from(f"<{first_offset // 4}I", payload), len(payload))
    texts = []
    for start, end in zip(offsets, offsets[1:]):
        text = payload[start:end].decode("utf-16-le")
        if not text.endswith("\0") or "\0" in text[:-1]:
            raise ValueError("Unsupported UTF-16 message record.")
        texts.append(text[:-1])
    return texts


def _pack_strings(texts: list[str]) -> bytes:
    entries = [text.encode("utf-16-le") + b"\0\0" for text in texts]
    offset = 4 * len(entries)
    table = bytearray()
    for entry in entries:
        table.extend(struct.pack("<I", offset))
        offset += len(entry)
    return bytes(table) + b"".join(entries)


def _prepare_model(state: Path) -> Path:
    package = state / "translate-ja_en-1_1.argosmodel"
    runtime = PROJECT / "runtime"
    if (runtime / "portable.txt").is_file():
        package = runtime / "translation" / package.name
        if not package.is_file():
            raise ValueError(f"The Gravure bundle is missing the translation model: {package}")
    if not package.is_file():
        print("Downloading the Japanese to English model", flush=True)
        with tempfile.NamedTemporaryFile(dir=state, prefix=".model-", delete=False) as file:
            staged = Path(file.name)
        try:
            for url in MODEL_URLS:
                try:
                    with urlopen(url, timeout=30) as source, staged.open("wb") as output:
                        shutil.copyfileobj(source, output)
                    if _digest(staged) != MODEL_SHA256:
                        raise ValueError("The downloaded language model failed SHA-256 verification.")
                except (OSError, ValueError) as error:
                    download_error = error
                    continue
                staged.replace(package)
                break
            else:
                raise ValueError(f"Could not download the verified language model. {download_error}") from download_error
        finally:
            staged.unlink(missing_ok=True)
    if _digest(package) != MODEL_SHA256:
        raise ValueError("The cached language model failed SHA-256 verification.")

    with zipfile.ZipFile(package) as archive:
        for member in MODEL_MEMBERS:
            file = state / "ja_en" / member
            directory(file.parent)
            write_file(file, archive.read("ja_en/" + member), preserve=True)
    return state / "ja_en"


def _translate(texts: set[str], model: Path, packages: Path, *, installed_dependencies: bool = False) -> dict[str, str]:
    if not installed_dependencies and not (PROJECT / "runtime" / "portable.txt").is_file():
        if not (packages / "ctranslate2").is_dir() or not (packages / "sentencepiece").is_dir():
            subprocess.run([
                sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:",
                "--target", str(packages), "ctranslate2==4.9.1", "sentencepiece==0.2.3",
            ], check=True)
        sys.path.insert(0, str(packages))
    from ctranslate2 import Translator
    from sentencepiece import SentencePieceProcessor

    tokenizer = SentencePieceProcessor(model_file=str(model / "sentencepiece.model"))
    translator = Translator(str(model / "model"), device="cpu", compute_type="int8", intra_threads=4)
    candidates = {}
    for text in sorted(texts):
        fragments = _fragments(text)
        if fragments is not None and len(text) <= 700:
            candidates[text] = fragments
    lines = sorted({line.strip() for parts in candidates.values() for line in parts[::2] if _JAPANESE.search(line)})
    localized = {}
    print(f"Translating {len(lines)} unique lines locally", flush=True)
    for start in range(0, len(lines), 96):
        batch = lines[start:start + 96]
        translations = translator.translate_batch(tokenizer.encode(batch, out_type=str), beam_size=1, max_decoding_length=128)
        for source, result in zip(batch, translations, strict=True):
            target = _english_line(tokenizer.decode(result.hypotheses[0]))
            if target is not None:
                localized[source] = target
        if start and start % 960 == 0:
            print(f"Translated {min(start + len(batch), len(lines))}/{len(lines)} lines", flush=True)
    result = {}
    missing = [line for line in lines if line not in localized]
    for start in range(0, len(missing), 96):
        batch = missing[start:start + 96]
        alternatives = translator.translate_batch(
            tokenizer.encode(batch, out_type=str), beam_size=4, num_hypotheses=4, max_decoding_length=128,
        )
        for source, options in zip(batch, alternatives, strict=True):
            for option in options.hypotheses:
                target = _english_line(tokenizer.decode(option))
                if target is not None and target.lower() not in {"home", "close", "contact us"}:
                    localized[source] = target
                    break
    for source, fragments in candidates.items():
        if all(not _JAPANESE.search(text) or text.strip() in localized for text in fragments[::2]):
            for index in range(0, len(fragments), 2):
                text = fragments[index]
                trimmed = text.strip()
                if trimmed in localized:
                    leading = text[:len(text) - len(text.lstrip())]
                    trailing = text[len(text.rstrip()):]
                    fragments[index] = leading + localized[trimmed] + trailing
            target = "".join(fragments)
            if _same_controls(source, target):
                result[source] = target
    return result


def _reuse_previous_english(previous: Path, digest: str, cache: Path, messages: Path) -> bool:
    prior_cache = previous / "catalog.json"
    prior_messages = previous / "message" / "msg_System.lzs"
    if (
        not prior_cache.is_file() or not prior_messages.is_file()
        or _digest(prior_cache) not in _REUSABLE_CATALOG_SHA256
        or _digest(prior_messages) != digest
    ):
        return False

    assets = []
    for name, kind, payload in _message_archive(prior_messages, digest):
        if name == "msg_System.bin":
            strings = _message_strings(payload)
            for index, replacement in _SYSTEM_OVERRIDES.items():
                if not _same_controls(strings[index], replacement):
                    raise ValueError(f"Unexpected reviewed system message format at row {index}.")
                strings[index] = replacement
            localize_gift_box(strings)
            payload = _pack_strings(strings)
        elif name == "msg_GravureShot.bin":
            strings = _message_strings(payload)
            localize_gravure_uniform_bonuses(strings)
            payload = _pack_strings(strings)
        elif name == "msg_Tutorial.bin":
            strings = _message_strings(payload)
            replacement = _TUTORIAL_TEXT[13]
            if not _same_controls(strings[13], replacement):
                raise ValueError("Unexpected formatting in the camera setup tutorial.")
            strings[13] = replacement
            payload = _pack_strings(strings)
        assets.append((name, kind, payload))
    write_file(messages, raw_archive(assets), preserve=True)
    previous_cache = json.loads(prior_cache.read_bytes())
    previous_cache["format"] = CATALOG_VERSION
    write_file(cache, json.dumps(previous_cache, ensure_ascii=True, separators=(",", ":")).encode("ascii"), preserve=True)
    return True


def prepare_english(
    state: Path, apk: Path, *, refresh: bool = False, installed_dependencies: bool = False,
) -> tuple[Path, Path]:
    state = state.resolve()
    if state.is_relative_to(PROJECT):
        raise ValueError("Select a state directory outside the project for the local translation.")
    working = directory(state / "localization")
    target = directory(working / "en" / f"v{ENGLISH_VERSION}")
    cache_path = target / "catalog.json"
    message_path = directory(target / "message") / "msg_System.lzs"
    if not refresh:
        if cache_path.is_file() and message_path.is_file():
            return cache_path, message_path
        for version, digest in _REUSABLE_ENGLISH_MESSAGES.items():
            previous = target.parent / f"v{version}"
            if _reuse_previous_english(previous, digest, cache_path, message_path):
                return cache_path, message_path

    catalog = load_revival_catalog(apk)
    members = _message_archive(state / "data" / "recovered-assets" / "message" / "msg_System.lzs")
    lists = {name: _message_strings(payload) for name, _, payload in members if name.endswith(".bin")}
    labels = lists["msg_DialogButton.bin"]
    if len(labels) != len(_DIALOG_BUTTONS):
        raise ValueError("Unexpected number of original dialog buttons.")
    catalog_texts = _catalog_text(catalog)
    native_texts = {text for strings in lists.values() for text in strings if _JAPANESE.search(text)}
    character_names = dict(zip(lists["msg_Character.bin"][1:], _CHARACTER_NAMES))
    curated = _catalog_curated(catalog, character_names)
    curated.update(character_names)
    for filename, messages in _NATIVE_TEXT.items():
        curated.update({lists[filename][index]: english for index, english in messages.items()})
    for text in native_texts | catalog_texts:
        if label := _numbered_label(text):
            curated[text] = label
    curated["コイン"] = "Coins"
    area_rows = msgpack.unpackb(catalog.tables[24].payload, raw=False, strict_map_key=False)["data"]["data"]
    tutorial = next(row["area_name"] for row in area_rows if row["id"] == 1)
    curated[tutorial] = "Tutorial"
    translated = _translate(
        (catalog_texts | native_texts) - curated.keys(), _prepare_model(working), working / "python",
        installed_dependencies=installed_dependencies,
    )
    translated.update(curated)

    counts = {"catalog": 0, "native": len(labels)}
    cache = {"format": CATALOG_VERSION, "apk_sha256": REVIVAL_APK_SHA256, "translations": {}}
    for source in sorted(catalog_texts & (translated.keys() | REVIEWED_CATALOG_TEXT.keys())):
        target_text = REVIEWED_CATALOG_TEXT.get(source) or translated[source]
        if target_text.isascii() and _catalog_controls_match(source, target_text, CATALOG_VERSION):
            cache["translations"][_text_key(source)] = target_text
    cache["pose_names"] = POSE_CATALOG_NAMES
    cache["hangout_messages"] = HANGOUT_MESSAGES
    counts["catalog"] = len(cache["translations"]) + len(cache["pose_names"]) + len(cache["hangout_messages"])

    assets = []
    for name, kind, payload in members:
        if name == "msg_DialogButton.bin":
            payload = _pack_strings(list(_DIALOG_BUTTONS))
        elif name in lists:
            strings = lists[name]
            reviewed = (NATIVE_OVERRIDES.get(name, {}) | SOCIAL_MESSAGE_OVERRIDES.get(name, {})
                        | EVENT_MESSAGE_OVERRIDES.get(name, {}))
            if name == "msg_System.bin":
                reviewed.update((strings[index], english) for index, english in _SYSTEM_OVERRIDES.items())
            localized = []
            for text in strings:
                target_text = reviewed.get(text) or translated.get(text)
                localized.append(target_text if target_text and _same_controls(text, target_text) else text)
            counts["native"] += sum(source != target for source, target in zip(strings, localized, strict=True))
            if name == "msg_System.bin":
                localize_gift_box(localized)
            elif name == "msg_GravureShot.bin":
                localize_gravure_uniform_bonuses(localized)
            payload = _pack_strings(localized)
        assets.append((name, kind, payload))
    write_file(message_path, raw_archive(assets), preserve=not refresh)
    write_file(cache_path, json.dumps(cache, ensure_ascii=True, separators=(",", ":")).encode("ascii"), preserve=not refresh)
    print(f"English prepared: {counts['catalog']} unique catalog texts and {counts['native']} game messages", flush=True)
    return cache_path, message_path


def _story_entries(data: bytes) -> list[bytes]:
    first, = struct.unpack_from("<I", data)
    if first <= 0 or first % 44 or first >= len(data):
        raise ValueError("Unexpected story table size.")
    offsets = (*struct.unpack_from(f"<{first // 4}I", data), len(data))
    if any(start >= end or start % 4 or end % 4 for start, end in zip(offsets, offsets[1:])):
        raise ValueError("Unexpected story table offsets.")
    return [data[start:end] for start, end in zip(offsets, offsets[1:])]


def _story_display_text(raw: bytes) -> str:
    text = raw.decode("utf-16-le").rstrip("\x00")
    if "\x00" in text or not raw.endswith(b"\x00\x00"):
        raise ValueError("Unexpected text field in the story table.")
    return text


def _story_text(entries: list[bytes]):
    # Each record has eleven fields. Voice, motion and timing occupy fields 2–9.
    for index, raw in enumerate(entries):
        if index % 11 in (0, 1, 10):
            text = _story_display_text(raw)
            if _JAPANESE.search(text):
                yield index, text


def _pack_story_entries(entries: list[bytes]) -> bytes:
    offset = len(entries) * 4
    header = bytearray()
    for payload in entries:
        header.extend(struct.pack("<I", offset))
        offset += len(payload)
    return bytes(header) + b"".join(entries)


def prepare_english_story(state: Path, *, refresh: bool = False, installed_dependencies: bool = False) -> Path:
    state = state.resolve()
    working = directory(state / "localization")
    english = directory(working / "en" / f"v{ENGLISH_VERSION}")
    archive = directory(english / "adv") / "Plot.lzs"
    if not refresh:
        if archive.is_file():
            return archive
        for version in _REUSABLE_ENGLISH_MESSAGES:
            previous = english.parent / f"v{version}" / "adv" / "Plot.lzs"
            if previous.is_file() and _digest(previous) == _PREVIOUS_STORY_SHA256:
                write_file(archive, previous.read_bytes(), preserve=True)
                return archive

    root = state / "data" / "recovered-assets" / "adv"
    members = _message_archive(root / "Plot.lzs", STORY_SHA256)
    if len(members) != 119 or any(
        kind != 0 or not re.fullmatch(r"Plotmsg_(?:[0-9]+|BetaPlot)\.bin", name) for name, kind, _ in members
    ):
        raise ValueError("Unexpected members in the recovered story archive.")
    tables = [(name, kind, _story_entries(data)) for name, kind, data in members]
    inputs = {text for _, _, entries in tables for _, text in _story_text(entries)}
    curated = dict(_STORY_LABELS)
    curated.update({f"{name}\nエピローグ": f"{title}\nEpilogue" for name, title in _STORY_EPILOGUES.items()})
    source_messages = _message_archive(state / "data" / "recovered-assets" / "message" / "msg_System.lzs")
    character_names = next(_message_strings(data) for name, _, data in source_messages if name == "msg_Character.bin")
    curated.update(zip(character_names[1:], _CHARACTER_NAMES))
    for name, _, entries in tables:
        overrides = PLOT_LINE_TRANSLATIONS.get(name)
        if overrides is None:
            continue
        source_lines = dict(_story_text(entries))
        for index, english in overrides.items():
            source = source_lines.get(index)
            if source is None or not _same_controls(source, english):
                raise ValueError(f"Unexpected story format in {name}, field {index}.")
            curated[source] = english
    for text in inputs:
        if label := _numbered_label(text):
            curated[text] = label
    translations = _translate(
        inputs - curated.keys(), _prepare_model(working), working / "python", installed_dependencies=installed_dependencies,
    )
    translations.update(curated)
    for text in inputs:
        if episode := _STORY_EPISODE_TITLE.fullmatch(text):
            number = unicodedata.normalize("NFKC", episode[1])
            part = "Prologue" if episode[2] == "プロローグ" else "Epilogue"
            translations[text] = f"Episode {number} {part}"

    count = 0
    assets = []
    reviewed_events = {
        **FIRST_EVENT_STORY_TRANSLATIONS, **LATER_EVENT_STORY_TRANSLATIONS, **FINAL_EVENT_STORY_TRANSLATIONS,
    }
    reviewed_chapters = {
        **EARLY_STORY_TRANSLATIONS,
        **CHAPTER_TRANSLATIONS,
        **FOLLOWING_CHAPTER_TRANSLATIONS,
        **CHAPTER_TWO_TRANSLATIONS,
        **LATE_CHAPTER_TWO_TRANSLATIONS,
        **LATE_CHAPTER_THREE_TRANSLATIONS,
        **SIDE_STORY_TRANSLATIONS,
        **reviewed_events,
    }
    for name, kind, entries in tables:
        reviewed = reviewed_chapters.get(name, {})
        if name in reviewed_events:
            title, _, phase = _story_display_text(entries[10]).partition("\n")
            if title not in _STORY_EPILOGUES or phase not in _STORY_EVENT_PHASES:
                raise ValueError(f"Unexpected event title in {name}.")
            reviewed = {**reviewed, 10: f"{_STORY_EPILOGUES[title]}\n{_STORY_EVENT_PHASES[phase]}"}
        source_lines = dict(_story_text(entries))
        for index, target_text in reviewed.items():
            if not 0 <= index < len(entries) or index % 11 not in (0, 1, 10):
                raise ValueError(f"Unexpected story format in {name}, field {index}.")
            text = _story_display_text(entries[index])
            if not _same_controls(text, target_text):
                raise ValueError(f"Unexpected story formatting controls in {name}, field {index}.")
            source_lines[index] = text
        for index, text in source_lines.items():
            translated = reviewed.get(index) or translations.get(text)
            if translated is None:
                continue
            raw = translated.encode("utf-16-le") + b"\0\0"
            entries[index] = raw + b"\0" * (-len(raw) % 4)
            count += 1
        assets.append((name, kind, _pack_story_entries(entries)))
    write_file(archive, raw_archive(assets), preserve=not refresh)
    print(f"English story prepared: {count} translated fields in {len(tables)} plot tables", flush=True)
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root", required=True, type=Path)
    parser.add_argument("--revival-apk", required=True, type=Path)
    parser.add_argument("--stock-apk", type=Path, help="Original 1.11.2 APK for the title and pause text")
    parser.add_argument("--refresh", action="store_true", help="Regenerate the local English cache")
    args = parser.parse_args()
    try:
        from revival_menu_english import prepare_english_menu
        from revival_offline_title_english import prepare_offline_english_title
        from revival_pause_text_english import prepare_pause_text_english

        paths = prepare_english(args.state_root, args.revival_apk, refresh=args.refresh)
        story = prepare_english_story(args.state_root, refresh=args.refresh)
        menus = prepare_english_menu(
            args.state_root, paths[0].parent, stock_apk=args.stock_apk, revival_apk=args.revival_apk,
            refresh=args.refresh,
        )
        offline_title = prepare_offline_english_title(args.state_root, paths[0].parent, args.revival_apk, refresh=args.refresh)
        pause_libraries = [prepare_pause_text_english(
            args.state_root, paths[0].parent, apk=args.revival_apk, offline=True,
            include_card_actions=True, include_gacha_held=True, include_battle_prompts=True, refresh=args.refresh,
        )]
        if args.stock_apk:
            pause_libraries.append(prepare_pause_text_english(
                args.state_root, paths[0].parent, apk=args.stock_apk, offline=False,
                include_card_actions=True, include_gacha_held=True, include_battle_prompts=True, refresh=args.refresh,
            ))
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({"catalog": str(paths[0]), "messageArchive": str(paths[1]), "storyArchive": str(story),
                      "menuArchives": [str(path) for path in menus], "offlineTitleArchive": str(offline_title),
                      "pauseLibraries": [str(path) for path in pause_libraries]}))


if __name__ == "__main__":
    main()
