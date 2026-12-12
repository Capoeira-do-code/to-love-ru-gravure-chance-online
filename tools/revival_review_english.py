"""Reviewed English text for the pinned Revival v014 catalog and UI."""

from revival_item_english import ITEM_TEXT_OVERRIDES


REVIEWED_SYSTEM_TEXT = {
    176: "Votes %d",
    177: "#%d",
    413: "Gem Purchase Notice",
    461: "Cancel One Chance Shot?",
    462: "Start the shoot with this setup?",
    464: "Try again when another One Chance Shot appears.",
}

# Keep text within the width of the native confirmation dialog.
SYSTEM_DIALOG_TEXT = {
    99: "Some gifts need more room.",
    100: "This gift needs more room.",
    101: "No gifts fit in your inventory.",
    52: "Inventory is full.\n$CR%d$CE /$CY%d$CE\n\nExpand storage, or use or sell\nspare cards and costumes.",
    352: "Card storage is full.\n%u/%u\n\nExpand storage, use cards for upgrades\nor Pro Shot, or sell spare cards.",
    353: "Card storage is full.\n%u/%u\n\nUse cards for upgrades or Pro Shot,\nor sell spare cards.",
    393: "Max team cost increased by %d.",
    415: "Your Balances",
    416: "Paid Gems: %d",
    417: "Free Gems: %d",
    418: "Gacha Tickets: %d",
    420: "Event Points: %d",
    421: "Recycling Points: %d",
    423: "Not enough points.",
    424: "This item cannot be exchanged.",
    425: "Exchanges left: %d",
    433: "Spend %d coins?\n\nCoins available: %d",
    434: "Spend %d Friend Points?\n\nFriend Points available: %d",
    435: "Spend %d Event Points?\n\nEvent Points available: %d",
}


# Keep the photo card names clear of the type badge and correct the bonus label
# without renaming other uses of the same original string.
REVIEWED_CATALOG_NAMES = {
    1: {
        20013100: {"cos_name": "Lala's Winter Uniform"},
        40201400: dict.fromkeys(("card_name", "cos_name"), "Momo's Morph Suit"),
        40202400: dict.fromkeys(("card_name", "cos_name"), "Momo's Imp Dress"),
        40203400: dict.fromkeys(("card_name", "cos_name"), "Momo's Dark Sailor"),
    },
    8: {4: {"name": "Underarms"}},
}

# Keep bonus labels scoped to the rows rendered by the camera and Photo Result.
GRAVURE_UNIFORM_BONUS_NAMES = {1: "Winter Uniform", 2: "Summer Uniform"}


def localize_gravure_uniform_bonuses(strings: list[str]) -> None:
    # These message rows mirror the uniform, Standing 1 and Classroom combinations in Master 9.
    strings[16] = GRAVURE_UNIFORM_BONUS_NAMES[1]
    strings[17] = GRAVURE_UNIFORM_BONUS_NAMES[2]


REVIEWED_PHOTO_BONUS_NAMES = {
    8: {
        1: "Half Face",
        3: "Hands",
        6: "Belly Button",
        9: "Soles of Feet",
    },
    9: {
        **dict.fromkeys((9, 10, 11, 12, 13, 19, 22, 26), "Best Coordination"),
        4: "Swim School!?",
        5: "Outdoor Lesson",
        6: "Outdoor Lesson!?",
        7: "School Idol!",
        8: "School Idol?",
        17: "Cheer Practice",
        23: "House Call Angel!",
        24: "House Call Nurse!",
        25: "Eve's Memory",
        28: "Inner Darkness",
        33: "Listening Princess",
        34: "True Hero",
        36: "Pure White Darkness",
    },
}

REVIEWED_CATALOG_TEXT = {
    # Use the same reviewed Master 14 wording when building the cache from scratch.
    "必殺攻撃（通常攻撃と名前が違うだけ）": "Special Attacks (Regular Attacks and Names)",
    **ITEM_TEXT_OVERRIDES,
    # Master 6 backdrop shown in the Chapter 3 reward preview.
    "浜辺": "Beach",
    "浜辺です": "A beach backdrop.",
    # Master 14 leader skills that help the team survive or heal.
    "気合い一発": "Endure",
    "ノーマル気合い一発": "N Endure",
    "真ノーマル気合い一発": "N Endure+",
    "レア気合い一発": "R Endure",
    "真レア気合い一発": "R Endure+",
    "スーパーレア気合い一発": "SR Endure",
    "真スーパーレア気合い一発": "SR Endure+",
    "スーパーズレア気合い一発": "SZR Endure",
    "真スーパーズレア気合い一発": "SZR Endure+",
    "ウルトラレア気合い一発": "UR Endure",
    "真ウルトラレア気合い一発": "UR Endure+",
    "ノーマルほっこり": "N Orb Heal",
    "真ノーマルほっこり": "N Orb Heal+",
    "レアほっこり": "R Orb Heal",
    "真レアほっこり": "R Orb Heal+",
    "スーパーレアほっこり": "SR Orb Heal",
    "真スーパーレアほっこり": "SR Orb Heal+",
    "スーパーズレアほっこり": "SZR Orb Heal",
    "真スーパーズレアほっこり": "SZR Orb Heal+",
    "ウルトラレアほっこり": "UR Orb Heal",
    "真ウルトラレアほっこり": "UR Orb Heal+",
    "被ダメージで、ＨＰが0になった場合、\n確率でＨＰ1で耐える": "A fatal hit may leave\n1 HP",
    "色に関係なく、ドロップを消すとＨＰを回復": "Match any color to heal",
    "全ドロップに、桃ドロップの10％の回復能力を付与": "All orbs gain 10% pink healing",
    "全ドロップに、桃ドロップの15％の回復能力を付与": "All orbs gain 15% pink healing",
    "全ドロップに、桃ドロップの20％の回復能力を付与": "All orbs gain 20% pink healing",
    "全ドロップに、桃ドロップの25％の回復能力を付与": "All orbs gain 25% pink healing",
    "全ドロップに、桃ドロップの30％の回復能力を付与": "All orbs gain 30% pink healing",
    "全ドロップに、桃ドロップの35％の回復能力を付与": "All orbs gain 35% pink healing",
    "全ドロップに、桃ドロップの40％の回復能力を付与": "All orbs gain 40% pink healing",
    "全ドロップに、桃ドロップの45％の回復能力を付与": "All orbs gain 45% pink healing",
    "全ドロップに、桃ドロップの50％の回復能力を付与": "All orbs gain 50% pink healing",
    # Master 14 names and descriptions for skills that alter battle turn counters.
    "サッパリ": "Quick Charge",
    "ネットリ": "Enemy Delay",
    "ララの春色ワンピースでサッパリ": "Lala's Spring Dress Charge",
    "モモの春色ワンピースでサッパリ": "Momo's Spring Dress Charge",
    "ナナの春色ワンピースでサッパリ": "Nana's Spring Dress Charge",
    "金色の闇の春色ワンピースでサッパリ": "Golden Darkness' Spring Dress Charge",
    "メアの春色ワンピースでサッパリ": "Mea's Spring Dress Charge",
    "春菜の春色ワンピースでサッパリ": "Haruna's Spring Dress Charge",
    "唯の春色ワンピースでサッパリ": "Yui's Spring Dress Charge",
    "美柑の春色ワンピースでサッパリ": "Mikan's Spring Dress Charge",
    "ネメシスの春色ワンピースでサッパリ": "Nemesis' Spring Dress Charge",
    "リコの春色ワンピースでサッパリ": "Riko's Spring Dress Charge",
    "ララの空色ワンピースでサッパリ": "Lala's Sky Dress Charge",
    "モモの空色ワンピースでサッパリ": "Momo's Sky Dress Charge",
    "ナナの空色ワンピースでサッパリ": "Nana's Sky Dress Charge",
    "金色の闇の空色ワンピースでサッパリ": "Golden Darkness' Sky Dress Charge",
    "メアの空色ワンピースでサッパリ": "Mea's Sky Dress Charge",
    "春菜の空色ワンピースでサッパリ": "Haruna's Sky Dress Charge",
    "唯の空色ワンピースでサッパリ": "Yui's Sky Dress Charge",
    "美柑の空色ワンピースでサッパリ": "Mikan's Sky Dress Charge",
    "ネメシスの空色ワンピースでサッパリ": "Nemesis' Sky Dress Charge",
    "リコの空色ワンピースでサッパリ": "Riko's Sky Dress Charge",
    "ララのホットレースクイーンでネットリ": "Lala's Hot Race Queen Delay",
    "モモのホットレースクイーンでネットリ": "Momo's Hot Race Queen Delay",
    "ナナのホットレースクイーンでネットリ": "Nana's Hot Race Queen Delay",
    "金色の闇のホットレースクイーンでネットリ": "Golden Darkness' Hot Race Queen Delay",
    "メアのホットレースクイーンでネットリ": "Mea's Hot Race Queen Delay",
    "春菜のホットレースクイーンでネットリ": "Haruna's Hot Race Queen Delay",
    "唯のホットレースクイーンでネットリ": "Yui's Hot Race Queen Delay",
    "美柑のホットレースクイーンでネットリ": "Mikan's Hot Race Queen Delay",
    "ネメシスのホットレースクイーンでネットリ": "Nemesis' Hot Race Queen Delay",
    "リコのホットレースクイーンでネットリ": "Riko's Hot Race Queen Delay",
    "ララのビビッドレースクイーンでネットリ": "Lala's Vivid Race Queen Delay",
    "モモのビビッドレースクイーンでネットリ": "Momo's Vivid Race Queen Delay",
    "ナナのビビッドレースクイーンでネットリ": "Nana's Vivid Race Queen Delay",
    "金色の闇のビビッドレースクイーンでネットリ": "Golden Darkness' Vivid Race Queen Delay",
    "メアのビビッドレースクイーンでネットリ": "Mea's Vivid Race Queen Delay",
    "春菜のビビッドレースクイーンでネットリ": "Haruna's Vivid Race Queen Delay",
    "唯のビビッドレースクイーンでネットリ": "Yui's Vivid Race Queen Delay",
    "美柑のビビッドレースクイーンでネットリ": "Mikan's Vivid Race Queen Delay",
    "ネメシスのビビッドレースクイーンでネットリ": "Nemesis' Vivid Race Queen Delay",
    "リコのビビッドレースクイーンでネットリ": "Riko's Vivid Race Queen Delay",
    "味方1体のスキルターンを1～2短縮": "Cut one ally's cooldown by 1-2 turns",
    "敵1体の攻撃ターンを1～2遅延": "Delay one enemy attack by 1-2 turns",
    "紫属性の敵の攻撃ターンを1～3遅延": "Delay purple enemy attacks by 1-3 turns",
    "緑属性の味方のスキルターンを1～2短縮": "Cut green allies' cooldowns by 1-2 turns",
    "緑属性の敵の攻撃ターンを1～3遅延": "Delay green enemy attacks by 1-3 turns",
    "青,緑属性の味方のスキルターンを1～2短縮": "Cut blue and green allies' cooldowns by 1-2 turns",
    "青,黄属性の味方のスキルターンを1～2短縮": "Cut blue and yellow allies' cooldowns by 1-2 turns",
    "青属性の味方のスキルターンを1～2短縮": "Cut blue allies' cooldowns by 1-2 turns",
    "青属性の敵の攻撃ターンを1～2遅延": "Delay blue enemy attacks by 1-2 turns",
    # Master 14 boost names whose source text the translation model left unresolved.
    "ＨＰアゲアゲＮ": "HP Boost N",
    "攻撃アゲアゲＮ": "ATK Boost N",
    "回復アゲアゲＮ": "REC Boost N",
    "ＨＰアゲアゲＲ": "HP Boost R",
    "攻撃アゲアゲＲ": "ATK Boost R",
    "回復アゲアゲＲ": "REC Boost R",
    "ＨＰアゲアゲＳ": "HP Boost S",
    "攻撃アゲアゲＳ": "ATK Boost S",
    "回復アゲアゲＳ": "REC Boost S",
    "ララの冬制服でアゲアゲ": "Lala's Winter Boost",
    "モモの冬制服でアゲアゲ": "Momo's Winter Boost",
    "ナナの冬制服でアゲアゲ": "Nana's Winter Boost",
    "金色の闇の冬制服でアゲアゲ": "Golden Darkness's Winter Boost",
    "メアの冬制服でアゲアゲ": "Mea's Winter Boost",
    "春菜の冬制服でアゲアゲ": "Haruna's Winter Boost",
    "唯の冬制服でアゲアゲ": "Yui's Winter Boost",
    "美柑の冬制服でアゲアゲ": "Mikan's Winter Boost",
    "ネメシスの冬制服でアゲアゲ": "Nemesis's Winter Boost",
    "リコの冬制服でアゲアゲ": "Riko's Winter Boost",
    "ノーマルアゲアゲ色個数": "N Orb Boost",
    "真ノーマルアゲアゲ色個数": "N Orb Boost+",
    "レアアゲアゲ色個数": "R Orb Boost",
    "真レアアゲアゲ色個数": "R Orb Boost+",
    "スーパーレアアゲアゲ色個数": "SR Orb Boost",
    "真スーパーレアアゲアゲ色個数": "SR Orb Boost+",
    "スーパーズレアアゲアゲ色個数": "SZR Orb Boost",
    "真スーパーズレアアゲアゲ色個数": "SZR Orb Boost+",
    "ウルトラレアアゲアゲ色個数": "UR Orb Boost",
    "真ウルトラレアアゲアゲ色個数": "UR Orb Boost+",
    "ノーマルアゲアゲコンボ": "N Combo Boost",
    "真ノーマルアゲアゲコンボ": "N Combo Boost+",
    "レアアゲアゲコンボ": "R Combo Boost",
    "真レアアゲアゲコンボ": "R Combo Boost+",
    "スーパーレアアゲアゲコンボ": "SR Combo Boost",
    "真スーパーレアアゲアゲコンボ": "SR Combo Boost+",
    "スーパーズレアアゲアゲコンボ": "SZR Combo Boost",
    "真スーパーズレアアゲアゲコンボ": "SZR Combo Boost+",
    "ウルトラレアアゲアゲコンボ": "UR Combo Boost",
    "真ウルトラレアアゲアゲコンボ": "UR Combo Boost+",
    "ノーマルアゲアゲ色種類": "N Color Boost",
    "真ノーマルアゲアゲ色種類": "N Color Boost+",
    "レアアゲアゲ色種類": "R Color Boost",
    "真レアアゲアゲ色種類": "R Color Boost+",
    "スーパーレアアゲアゲ色種類": "SR Color Boost",
    "真スーパーレアアゲアゲ色種類": "SR Color Boost+",
    "スーパーズレアアゲアゲ色種類": "SZR Color Boost",
    "真スーパーズレアアゲアゲ色種類": "SZR Color Boost+",
    "ウルトラレアアゲアゲ色種類": "UR Color Boost",
    "真ウルトラレアアゲアゲ色種類": "UR Color Boost+",
    "ノーマルアゲアゲ": "N Stat Boost",
    "真ノーマルアゲアゲ": "N Stat Boost+",
    "レアアゲアゲ": "R Stat Boost",
    "真レアアゲアゲ": "R Stat Boost+",
    "スーパーレアアゲアゲ": "SR Stat Boost",
    "真スーパーレアアゲアゲ": "SR Stat Boost+",
    "スーパーズレアアゲアゲ": "SZR Stat Boost",
    "真スーパーズレアアゲアゲ": "SZR Stat Boost+",
    "ウルトラレアアゲアゲ": "UR Stat Boost",
    "真ウルトラレアアゲアゲ": "UR Stat Boost+",
    "初めてのアゲアゲコンボ": "First Combo Boost",
    "ホットレースクイーンでアゲアゲコンボ": "Race Queen Combo",
    "ハロウィンソーサラーでアゲアゲ": "Sorcerer Boost",
    "セーターでほっこり＆アゲアゲ": "Cozy Sweater",
    "マミーズブルーアゲアゲコンボ": "Mommy's Blue Combo",
    "クロノスヒーローでアゲアゲ": "Chronos Boost",
    "茶色のセーターでほっこり＆アゲアゲ": "Brown Sweater Up",
    "クエストヒーローでアゲアゲ": "Quest Hero Boost",
    "ビビッドレースクイーンでアゲアゲコンボ": "Vivid Queen Combo",
    "ハロウィンウィッチでアゲアゲ": "Witch Boost",
    "アゲアゲブラックチャイナ": "Black Qipao Boost",
    "マミーズパープルアゲアゲコンボ": "Mommy's Purple Combo",
    "金色の闇の湯けむり浴衣で安らぎマッサージ": "Golden Darkness's Relaxing Bath Yukata Massage",
    "イントロダクション": "Introduction",
    "ストーリー プロローグ": "Story Prologue",
    "ストーリー エピローグ": "Story Epilogue",
    "赤属性の敵が多く登場します": "Many red enemies appear.",
    "青属性の敵が多く登場します": "Many blue enemies appear.",
    "緑属性の敵が多く登場します": "Many green enemies appear.",
    "黄属性の敵が多く登場します": "Many yellow enemies appear.",
    "紫属性の敵が多く登場します": "Many purple enemies appear.",
    "初級": "Beginner",
    "中級": "Intermediate",
    "上級": "Advanced",
    "超級": "Expert",
    "バトルの基本を覚えましょう": "Learn the battle controls.",
    "青属性の強めの敵が多く登場します": "Many strong blue enemies appear.",
    "緑属性の強めの敵が多く登場します": "Many strong green enemies appear.",
    "赤属性の強めの敵が多く登場します": "Many strong red enemies appear.",
    "赤属性のかなり強めの敵が多く登場します": "Very strong red enemies appear.",
    "青属性のかなり強めの敵が多く登場します": "Very strong blue enemies appear.",
    "緑属性のかなり強めの敵が多く登場します": "Very strong green enemies appear.",
    "赤と黄属性の敵が多く登場します": "Many red and yellow enemies appear.",
    "さまざまな属性の敵が登場します": "Enemies of several colors appear.",
    "モモの小悪魔ガーリーが手に入ります": "Earn Momo's Little Devil Girly outfit.",
    "小悪魔ガーリーを強化しましょう": "Upgrade the Little Devil Girly outfit.",
    "レベルＭＡＸにした小悪魔ガーリーで\nガチショットしましょう": "Max out the Little Devil Girly outfit.\nThen take a Pro Shot.",
    "新しい背景が手に入ります": "Earn a new backdrop.",
    "グラビア撮影に使用できる\nアクセサリ「ほうき」が入手できます": "Earn the Broom accessory\nfor photo shoots.",
    "グラビア撮影に使用できる\nアクセサリ「たい焼き」が入手できます": "Earn the Taiyaki accessory\nfor photo shoots.",
    "グラビア撮影に使用できる\nアクセサリ「デダイヤル」が入手できます": "Earn the Dial accessory\nfor photo shoots.",
    "グラビア撮影に使用できる\nアクセサリ「キャンディ」が入手できます": "Earn the Candy accessory\nfor photo shoots.",
    "グラビア撮影に使用できる\nアクセサリ「花束」が入手できます": "Earn the Bouquet accessory\nfor photo shoots.",
    "アクセサリ「マイク」が入手できます\n※緑ドロップが出現しない特別ステージです": "Earn the Microphone accessory.\nGreen orbs do not appear.",
    "片思い級": "Secret Crush",
    "イチャラブ級【高難度】": "Lovebirds (Hard)",
    "親密度が多く入手できるクエストです": "Earn a lot of affinity.",
    "親密度がかなり多く入手できるクエストです": "Earn even more affinity.",
    "緊急開催！ コインを大量ゲット！": "Earn extra coins.",
    "緊急開催！ クリアでプラス付きコスをゲット！": "Earn costumes with bonus stats.",
    "期間限定開催！限定コスをゲットしよう": "Earn exclusive costumes.",
    "小悪魔ガーリーとガチショット素材が入手できます": "Earn an outfit and Pro Shot materials.",
    "親密度が大量に入手できるクエストです": "Earn extra affinity.",
    "お正月限定クエスト。毎日報酬が変わります": "New rewards each day.",
    "スキルアップアイテムと\nモモへのプレゼントが入手できます": "Skill-up items\nand a gift for Momo.",
    "スキルアップアイテムと\nララへのプレゼントが入手できます": "Skill-up items\nand a gift for Lala.",
    "スキルアップアイテムと\nナナへのプレゼントが入手できます": "Skill-up items\nand a gift for Nana.",
    "スキルアップアイテムと\n春菜へのプレゼントが入手できます": "Skill-up items\nand a gift for Haruna.",
    "スキルアップアイテムと\n金色の闇へのプレゼントが入手できます": "Skill-up items\nand a gift for Golden Darkness.",
    "スキル変化アイテムと\nメアへのプレゼントが入手できます": "Skill-change items\nand a gift for Mea.",
    "再撮影アイテムと\n唯へのプレゼントが入手できます": "Photo retake items\nand a gift for Yui.",
    "換金アイテムと\n美柑へのプレゼントが入手できます": "Items to sell\nand a gift for Mikan.",
    "巫女さんのご加護コンボ": "Shrine Maiden's Blessing",
}

CATALOG_OVERRIDES = {
    "３・・・": "3...",
    "２・・": "2..",
    "１・": "1.",
    "ラビリンス【一】": "Labyrinth (I)",
    "ラビリンス【Ｗ】": "Labyrinth (W)",
    "ラビリンス【蛇】": "Labyrinth (Snake)",
    "文字だけ": "Text only",
    "盤面を全て青ドロップに変化": "Turn all orbs on the board blue.",
    "キメッ☆": "Strike a Pose!",
    "ぺたん": "Sit Flat",
    "あぐら": "Sit Cross-Legged",
    "ねそべりおっぱい": "Reclining Bust Pose",
    "だっちゅーの": "Lean and Squeeze",
    "胸ぎゅっ！": "Bust Squeeze",
    "プレシャスタイムで獲得できるモモ専用モーション1": "Momo's exclusive pose 1, earned in Precious Time.",
    "プレシャス：美柑専用1": "Precious: Mikan Exclusive 1",
    "おシリ": "Buttocks",
    "フトモモ": "Thighs",
    "スキル変化アイテムと\nメアへのプレゼントが入手できます": "Earn skill-change items and gifts for Mea.",
    "創りましょう…ハーレムを！": "Let's build a harem!",
    "メリークリスマス！\nふふっ…とっておきのサンタ姿\nお見せしますね": "Merry Christmas!\nHehe... I'll show you my special Santa outfit.",
    "うぅ…お腹空いたぁ…": "Ugh... I'm so hungry...",
    "ん～おやすみぃ…": "Mmm... Good night...",
    "おやすみ～": "Good night!",
    "ＲＰＧ": "RPG",
    "風紀委員": "Disciplinary Committee",
    "フレンドガチャを引くポイント\n": "Points for the Friend Gacha.\n",
    "メインストーリー": "Main Story",
    "メインストーリーを進めよう": "Continue the main story.",
    "古手川唯　登場！": "Yui Kotegawa Appears!",
    "キャラ追加ストーリー": "Character Side Stories",
    "追加されたキャラのストーリーを見よう": "Play stories featuring the added characters.",
    "美柑の追加ストーリー": "Mikan's Side Story",
    "ウィークエリア": "Weekly Quests",
    "赤属性のガチショット素材が入手できる": "Earn red Pro Shot materials.",
    "青属性のガチショット素材が入手できる": "Earn blue Pro Shot materials.",
    "緑属性のガチショット素材が入手できる": "Earn green Pro Shot materials.",
    "黄属性のガチショット素材が入手できる": "Earn yellow Pro Shot materials.",
    "紫属性のガチショット素材が入手できる": "Earn purple Pro Shot materials.",
    "土日曜エリア": "Weekend",
    "コインが入手できる": "Earn coins.",
    "ゲリラエリア": "Flash Events",
    "コイン獲得": "Coin Quest",
    "緊急開催！ コインを大量ゲット！": "Flash event! Earn a large amount of coins.",
    "プラスポイント獲得": "Plus Point Quest",
    "緊急開催！ クリアでプラス付きコスをゲット！": "Flash event! Clear the quest to earn costumes with bonus stats.",
    "期間限定開催！限定コスをゲットしよう": "Play this limited-time event to earn exclusive costumes.",
    "バニー": "Bunny Costumes",
    "水着": "Swimwear",
    "バレンタイン": "Valentine's Day",
    "ラストグラビアチャンス": "Last Gravure Chance",
    "初心者エリア": "Beginner Area",
    "小悪魔ガーリーとガチショット素材が入手できます": "Earn the Little Devil Girly outfit and Pro Shot materials.",
    "らぶらぶエリア": "Affinity Quest",
    "親密度が大量に入手できるクエストです": "Earn a large amount of affinity.",
    "高難易度エリア": "High Difficulty",
    "アクセサリエリア（ほうき）": "Broom Accessory Quest",
    "アクセサリ「ほうき」がゲットできます": "Earn the Broom accessory.",
    "アクセサリエリア（たい焼き）": "Taiyaki Accessory Quest",
    "アクセサリ「たい焼き」がゲットできます": "Earn the Taiyaki accessory.",
    "アクセサリエリア（デダイヤル）": "Dial Accessory Quest",
    "アクセサリ「デダイヤル」がゲットできます": "Earn the Dial accessory.",
    "アクセサリエリア（キャンディ）": "Candy Accessory Quest",
    "アクセサリ「キャンディ」がゲットできます": "Earn the Candy accessory.",
    "アクセサリエリア（花束）": "Bouquet Accessory Quest",
    "アクセサリ「花束」がゲットできます": "Earn the Bouquet accessory.",
    "アクセサリエリア（マイク）": "Microphone Accessory Quest",
    "アクセサリ「マイク」がゲットできます": "Earn the Microphone accessory.",
    "お正月限定クエスト。毎日報酬が変わります": "New Year quest with different rewards each day.",
}

NATIVE_OVERRIDES = {
    "msg_Status.bin": {
        "親密度": "Affinity",
        "現在ＥＸＰ": "Total EXP",
        "獲得ＥＸＰ": "EXP +",
        "属性": "Color",
    },
    "msg_APIError.bin": {
        "通信エラー": "Connection Error",
        (
            "通信エラーが発生しました。\n"
            "時間を置いてから\n"
            "通信環境の良い所で再度お試しください。\n"
            "[%u] [%u]"
        ): (
            "A connection error occurred.\n"
            "Wait a moment, then try again\n"
            "with a stable connection.\n"
            "[%u] [%u]"
        ),
        (
            "サーバーエラーが発生しました。\n"
            "しばらく時間を置いてから\n"
            "再度お試しください。\n"
            "[%u]"
        ): (
            "A server error occurred.\n"
            "Please wait a moment,\n"
            "then try again.\n"
            "[%u]"
        ),
        "データ保存失敗": "Could Not Save Data",
        (
            "通信環境の良い所で再度お試しください。\n"
            "何度も失敗する場合は、端末の空き容量が\n"
            "不足している可能性がありますので、\n"
            "空き容量を確保して再度お試しください。\n"
            "※大事なアプリを\n"
            "間違えて削除しないようご注意ください。"
        ): (
            "Try again with a stable connection.\n"
            "If the issue persists, your device\n"
            "may be out of storage.\n"
            "Free up some space and try again.\n"
            "Take care when removing apps."
        ),
        (
            "ただいまサーバーメンテナンス中です。\n"
            "しばらく時間を置いてから\n"
            "再度お試しください。"
        ): (
            "The server is undergoing maintenance.\n"
            "Please wait a moment,\n"
            "then try again."
        ),
        "機種変更完了済み": "Transfer Complete",
        (
            "この端末のユーザー情報は、\n"
            "既に引継が完了しています。\n"
            "新たなデータでゲームを開始する場合は、\n"
            "アプリを再インストールしてください。"
        ): (
            "The save on this device has already\n"
            "been transferred. To start a new game,\n"
            "reinstall the app."
        ),
        "ユーザー登録エラー": "Registration Error",
        "このユーザー名は、\nご使用いただけません。": "That username is unavailable.",
        "ユーザーコメント変更エラー": "Profile Comment Error",
        "このユーザーコメントは、\nご使用いただけません。": "That profile comment is unavailable.",
        "エネルギー不足": "Not Enough Energy",
        "エネルギーが不足している為、\nクエストを開始できませんでした。": "You need more energy to start this quest.",
        "ＭＡＸ強化済み": "Max Upgrade Level",
        "このカードは最大まで強化済みの為、\nこれ以上強化できません。": "This card has already reached its maximum upgrade level.",
        "ＭＡＸガチショット済": "Max Pro Shot Level",
        "このカードは最大までガチショット済みの為、\nこれ以上ガチショットできません。": "This card has already reached its maximum Pro Shot level.",
        "ガチショット用素材不足": "Not Enough Pro Shot Materials",
        "ガチショット用の素材が不足している為、\nガチショットできませんでした。": "You need more materials to use Pro Shot.",
        "カードＬＶ不足": "Card Level Too Low",
        "カードのＬＶがＭＡＸではない為、\nガチショットできませんでした。": "Raise this card to its maximum level to use Pro Shot.",
        "このフレンドＩＤは、\n検索できません。": "That friend ID could not be found.",
        "フレンド申請済み": "Request Already Sent",
        "このユーザーには、\n既にフレンド申請が済んでいます。": "You already sent this player a friend request.",
        "フレンド枠オーバー": "Friends List Full",
        "フレンド枠がいっぱいの為、\nフレンド申請できません。": "Your friends list is full.",
        "相手のフレンド枠がいっぱいの為、\nフレンド申請できません。": "This player's friends list is full.",
        "フレンド承諾待ち": "Friend Request Pending",
        "このユーザーから、\nフレンド申請が来ています。": "This player has already sent you a friend request.",
        "フレンド申請限界": "Friend Request Limit",
        "フレンド申請限界数に達している為、\nフレンド申請できません。": "You've reached the limit for friend requests.",
        "相手がフレンド申請限界数に達している為、\nフレンド申請できません。": "This player has reached the limit for friend requests.",
        "フレンド解消済み": "Friend Already Removed",
        "このユーザーとのフレンド関係は、\n既に解消されています。": "This player has already been removed from your friends list.",
        "ジェムが不足している為、\nコンティニューできません。": "You need more gems to continue.",
        "ジェムが不足している為、\n回復できません。": "You need more gems to restore energy.",
        "ジェムが不足している為、\n拡張できません。": "You need more gems to expand capacity.",
        "ポイント不足": "Not Enough Points",
        "ポイントが不足している為、\nガチャすることができません": "You need more points to draw from this gacha.",
        "ジェムが不足している為、\nガチャすることができません": "You need more gems to draw from this gacha.",
        "ガチャチケット不足": "Not Enough Gacha Tickets",
        "ガチャチケットが不足している為、\nガチャすることができません": "You need more gacha tickets to draw.",
        "コンティニュー失敗": "Could Not Continue",
        "クエストの有効期限が切れている為、\nコンティニューする事ができません。": "You can't continue because this quest has expired.",
        "エネルギーＭＡＸ": "Energy Full",
        "エネルギーが満タンの為、\n回復する事ができません。": "Your energy is already full.",
        "ＭＡＸ拡張済み": "Capacity Limit Reached",
        "BOXは最大まで拡張済みの為、\nこれ以上拡張できません。": "Your card storage is already at maximum capacity.",
        "フレンド枠は最大まで拡張済みの為、\nこれ以上拡張できません。": "Your friends list is already at maximum capacity.",
        "カードボックスＭＡＸ": "Card Storage Full",
        "カードボックスに空きがない為、\nガチャすることができません": "Free up card storage to draw from this gacha.",
        "期間終了": "Event Ended",
        "このガチャは、\n既に終了しています": "This gacha has ended.",
        "月額限度額オーバー": "Monthly Purchase Limit",
        "月額限度額を超えるため、\n今月はこれ以上購入できません": "This purchase would exceed your monthly limit.",
        "贈り物受取済み": "Gift Already Claimed",
        "このギフトは、\n既に受け取っています": "You already claimed this gift.",
        "ギフト未受取": "Gift Unclaimed",
        "ギフトを受け取っていない為、\n削除する事ができません。": "Claim the gift before deleting it.",
        "所持限界数オーバー": "Inventory Full",
        "シリアル使用済み": "Code Already Used",
        "入力されたシリアルコードは、\n既に使用されています。": "This serial code has already been used.",
        "入力されたシリアルコードは、\n使用できません。": "This serial code is invalid.",
        "シリアル入力制限": "Too Many Attempts",
        (
            "一定回数以上、連続で間違った為、\n"
            "入力が制限されています。\n"
            "しばらく時間を置いてから\n"
            "再度お試しください。"
        ): (
            "You entered an invalid code too many times.\n"
            "Please wait a moment, then try again."
        ),
        "シリアル使用上限": "Serial Code Limit",
        "同じシリアルの贈り物は、\nこれ以上受け取る事ができません。": "You've claimed the maximum number of gifts for this serial code.",
        "所持ポイントＭＡＸ": "Point Limit Reached",
        "所持ジェムＭＡＸ": "Gem Limit Reached",
        "カードボックスに空きがない為、\nカードを受け取る事ができません。": "Free up card storage to claim this card.",
        "入力された引き継ぎコードは、\n使用できません。": "This transfer code is invalid.",
        "入力されたプレイヤーIDは、\n使用できません。": "This player ID is invalid.",
    },
    "msg_System.bin": {
        (
            "スロット変化を行いますか？\n　\n"
            "※変化に使用した素材はなくなります\n"
            "※古い拡張スキルは上書きされてなくなります"
        ): "Change this skill slot?\n\nMaterials will be consumed.\nThis replaces the current expanded skill.",
        (
            "コスチューム・カードの上限が\n拡張上限に達しているため\n"
            "これ以上拡張できません"
        ): "Card and costume storage is at its limit.",
        (
            "ガチショットさせますか？\n\n"
            "※素材に使用したカードはなくなります。\n"
            "※ガチショット後、「レベル」「＋ボーナス」は\nリセットされます。"
        ): "Use Pro Shot?\n\nMaterial cards will be consumed.\nThe new card's level and + bonus reset.",
        (
            "強化しますか？\n\n※素材に使用したカードはなくなります。\n"
            "※強化による「＋ボーナス」は\nガチショットした場合、リセットされます。"
        ): "Upgrade this card?\n\nMaterial cards will be consumed.\nPro Shot resets the upgrade bonus.",
        "消費エネルギーなし": "No energy cost",
        "このクエストを開始しますか？\n\nエネルギー %d ➡ $CR%d$CE": "Start this quest?\n\nEnergy: %d ➡ $CR%d$CE",
        "ジェムを１個使用して、\n投票エネルギーを回復しますか？": "Spend one gem to refill voting energy?",
        "投票エネルギーは満タンです": "Voting energy is full.",
        "投票エネルギーを回復しました": "Voting energy restored.",
        "消費エネルギー： %d": "Energy cost: %d",
        "戦闘： %d戦": "Battles: %d",
        "エネルギー不足": "Not Enough Energy",
        "エネルギー回復": "Restore Energy",
        "エネルギーＭＡＸ": "Energy Full",
        "エネルギーが満タンのため、\n回復できません。": "Your energy is already full.",
        "エネルギー回復完了": "Energy Restored",
        "エネルギーを回復しました。": "Energy restored.",
        "途中で中断された\nステージデータがあります\n\nステージを再開しますか？": "You have an unfinished stage.\n\nResume where you left off?",
        "中断していたクエストで獲得した\n経験値・コイン・コスチュームなどは失われます。\n\n本当に諦めますか？": (
            "Give up this quest?\n\nYou'll lose the EXP, coins, and costumes\nearned this run."
        ),
        "最大エネルギーが%d増えました": "Max energy increased by %d.",
        "このステージの有効期間は %d 時間です。": "You can play this stage for %d hours.",
        "投票エネルギーが残っているため\n回復することが出来ません": "You can refill voting energy when it runs out.",
        "投票エネルギーが最大のため\n回復することが出来ません": "Your voting energy is already full.",
        "あと %d 日": "%d d left",
        "あと %d 時間": "%d h left",
        "あと %d 分": "%d min left",
        "ジェム　%d個": "Gems: %d",
        (
            "ガチショットを行いますか？\n"
            "　\n"
            "※素材に使用したアイテムはなくなります\n"
            "※同じシチュエーションでより自由に撮影を行うことができ、\n"
            "カードステータスも強化されます"
        ): (
            "Use Pro Shot?\n"
            "\n"
            "The materials will be consumed.\n"
            "You can reshoot the same scene with\n"
            "more freedom and improve the card's stats."
        ),
        (
            "ジェムを$CR%d$CW個使用して、\n"
            "エネルギーを$CG最大値$CW分、回復しますか？"
        ): (
            "Gem cost: $CR%d$CW\nRestore $CGa full energy bar$CW?"
        ),
        "ジェムを $CR%d$CE 個使用して\nフレンド上限を $CG%d$CE 拡張しますか？": "Gem cost: $CR%d$CE\nAdd $CG%d$CE friend slots?",
        "フレンド上限が\n拡張上限に達しているため\nこれ以上拡張できません": "Your friends list is already at maximum capacity.",
        "フレンド上限を拡張しました": "Your friends list capacity increased.",
        (
            "ユーザーデータの引継ぎに成功しました。\n"
            "　\n"
            "プレイヤーネーム\n"
            "%s\n"
            "　\n"
            "プレイヤーID\n"
            "%09d\n"
            "　\n"
            "リーダーカード名\n"
            "%s"
        ): (
            "Save transferred successfully.\n"
            "\n"
            "Player Name\n"
            "%s\n"
            "\n"
            "Player ID\n"
            "%09d\n"
            "\n"
            "Leader Card\n"
            "%s"
        ),
        "※%d件を超えた場合、古い順に削除されます": "If you exceed %d gifts, the oldest are deleted first.",
        "%sが足りません": "Not enough %s.",
        "該当するコードは\n存在しませんでした": "That code could not be found.",
        "ログインしています": "Signing in...",
        "アイテムを所持していません": "You don't have this item.",
        "ジェムが足りません": "Not enough gems.",
        (
            "Google Playストアに接続できませんでした\n"
            "\n"
            "GooglePlayストアのバージョンが古いか、\n"
            "もしくは端末にGoogleアカウントが\n"
            "設定されていない可能性があります"
        ): (
            "Could not connect to the Google Play Store.\n"
            "\n"
            "Check that the Play Store is up to date\n"
            "and that this device has a Google account."
        ),
        (
            "ジェム購入一覧取得に失敗しました\n"
            "しばらく時間を置いてからもう一度お試しください"
        ): (
            "Could not load gem purchases.\n"
            "Please wait a moment and try again."
        ),
        "現在、ジェムを購入できません": "Gem purchases are currently unavailable.",
        "今月のご利用限度額を超えるため購入出来ません": "This purchase would exceed your monthly limit.",
        "購入をキャンセルしました": "Purchase canceled.",
        "購入できませんでした": "Purchase failed.",
        "%sを購入しました": "Purchased %s.",
        (
            "処理中です\n"
            "\n"
            "失敗する恐れがありますので\n"
            "電源を切ったり、通信を遮断したりしないで下さい"
        ): (
            "Processing...\n"
            "\n"
            "Keep your device on and connected until this finishes."
        ),
        (
            "サーバーデータが更新されました。\n"
            "\n"
            "最新のデータをダウンロードする為、\n"
            "タイトルに戻ります"
        ): (
            "Server data was updated.\n"
            "\n"
            "Returning to the title screen to download the latest data."
        ),
        (
            "現在サービス停止中です\n"
            "\n"
            "正式サービス公開まで、\n"
            "しばらくお待ちください"
        ): (
            "The service is currently unavailable.\n"
            "\n"
            "Please wait for the official launch."
        ),
        (
            "ジェムご購入の前に、\n"
            "資金決済法について\n"
            "特定商取引法について\n"
            "ご確認の上、ご購入ください。"
        ): (
            "Before purchasing gems, please review\n"
            "the notices on the Payment Services Act\n"
            "and the Specified Commercial Transactions Act."
        ),
        (
            "ガチャ内容を確定しますか？\n"
            "$CR※ 確定を行うと現在のガチャ結果の\n"
            "コスチュームを入手します$CE"
        ): (
            "Confirm these gacha results?\n"
            "$CRYou'll receive the costumes shown here.$CE"
        ),
        (
            "カードをコンテストにエントリーします\n"
            "\n"
            "コンテストにエントリーしたカードはコンテスト\n"
            "及びその他運営上のサービスにおいて、\n"
            "ユーザー名と共に公開される可能性がありますことを\n"
            "予めご了承ください。"
        ): (
            "Enter this card in the contest?\n"
            "\n"
            "Your card and username may be public\n"
            "in the contest and other game services."
        ),
        "効果のある相手がいない為、\nスキルを発動できません。": "There are no targets for this skill.",
        "ターン遅延効果は一度掛けた後に\n相手が行動するまで\n再度掛ける事はできません。": "You can only delay an enemy again after it acts.",
        "防御力が有効な相手がいない為、\nスキルを発動できません。": "No enemy has defense that this skill can affect.",
        "Ⓜジェム　%d個": "M-Gems: %d",
        (
            "エネルギーが不足している為、\n"
            "クエストを開始できませんでした。\n"
            "\n"
            "端末とサーバーの日付または時刻が\n"
            "ずれている可能性があります。\n"
            "\n"
            "端末の日付と時刻が正しいか\n"
            "ご確認頂いた上で、\n"
            "時間をおいてから再度お試して下さい。"
        ): (
            "You need more energy to start this quest.\n"
            "\n"
            "Your device clock may be out of sync.\n"
            "Check the date and time, then try again."
        ),
        (
            "エネルギーが不足している為、\n"
            "クエストを開始できませんでした。\n"
            "\n"
            "ジェムを１個使用して、\n"
            "エネルギーを最大数分、回復しますか？\n"
            "\n"
            "所持ジェム：%d個\n"
            "\n"
            "※エネルギーが残っている場合は、\n"
            "上限を超えて回復します。"
        ): (
            "You need more energy to start this quest.\n"
            "\n"
            "Spend 1 gem to restore a full energy bar?\n"
            "\n"
            "Gems owned: %d\n"
            "\n"
            "Unused energy stays, even if the total\n"
            "exceeds your usual limit."
        ),
        (
            "ジェムを1個使用して、\n"
            "エネルギーを最大数分、回復しますか？\n"
            "\n"
            "所持ジェム：%d個\n"
            "\n"
            "※エネルギーが残っている場合は、\n"
            "上限を超えて回復します。"
        ): (
            "Spend 1 gem to restore a full energy bar?\n"
            "\n"
            "Gems owned: %d\n"
            "\n"
            "Unused energy stays, even if the total\n"
            "exceeds your usual limit."
        ),
        "ジェムが足りません。\n\nジェムを購入しますか？": "Not enough gems.\n\nBuy more?",
        (
            "ジェムを1個使用して、\n"
            "カードボックスを\n"
            "%d→%dに拡張しますか？\n"
            "\n"
            "所持ジェム：%d個"
        ): (
            "Spend 1 gem to expand card storage\n"
            "from %d to %d?\n"
            "\n"
            "Gems owned: %d"
        ),
        (
            "カードボックスを\n"
            "%dに拡張しました。\n"
            "\n"
            "ジェムをもう1個使用して、\n"
            "カードボックスを\n"
            "%d→%dに拡張しますか？\n"
            "\n"
            "所持ジェム：%d個"
        ): (
            "Card storage expanded to %d.\n"
            "\n"
            "Spend another gem to expand it\n"
            "from %d to %d?\n"
            "\n"
            "Gems owned: %d"
        ),
        (
            "ジェムを1個使用して、\n"
            "フレンド最大数を\n"
            "%d→%dに拡張しますか？\n"
            "\n"
            "所持ジェム：%d個"
        ): (
            "Spend 1 gem to expand your friends list\n"
            "from %d to %d?\n"
            "\n"
            "Gems owned: %d"
        ),
        (
            "フレンド最大数を\n"
            "%dに拡張しました。\n"
            "\n"
            "ジェムをもう1個使用して、\n"
            "フレンド最大数を\n"
            "%d→%dに拡張しますか？\n"
            "\n"
            "所持ジェム：%d個"
        ): (
            "Friends list expanded to %d.\n"
            "\n"
            "Spend another gem to expand it\n"
            "from %d to %d?\n"
            "\n"
            "Gems owned: %d"
        ),
        (
            "ガチャを引くためには\n"
            "フレンドポイントが%d必要です。\n"
            "ガチャを引きますか？\n"
            "\n"
            "所持フレンドポイント：%d"
        ): (
            "Spend %d friend points to draw?\n"
            "\n"
            "Friend points owned: %d"
        ),
        "ガチャを引くためには\nジェムが%d個必要です。\nガチャしますか？\n\n所持ジェム：%d個": "Spend %d gems to draw?\n\nGems owned: %d",
        (
            "ガチャを引くためには\n"
            "ガチャチケットが%d枚必要です。\n"
            "ガチャしますか？\n"
            "\n"
            "所持ガチャチケット：%d枚"
        ): (
            "Spend %d gacha tickets to draw?\n"
            "\n"
            "Tickets owned: %d"
        ),
        (
            "もう1回ガチャを引くには\n"
            "フレンドポイントが%d必要です。\n"
            "もう1度ガチャ引きますか？\n"
            "\n"
            "所持フレンドポイント：%d"
        ): (
            "Spend %d friend points to draw again?\n"
            "\n"
            "Friend points owned: %d"
        ),
        (
            "もう1回ガチャを引くには\n"
            "ジェムが%d個必要です。\n"
            "もう1度ガチャを引きますか？\n"
            "\n"
            "所持ジェム：%d個"
        ): (
            "Spend %d gems to draw again?\n"
            "\n"
            "Gems owned: %d"
        ),
        (
            "もう1回ガチャを引くには\n"
            "ガチャチケットが%d枚必要です。\n"
            "もう1度ガチャを引きますか？\n"
            "\n"
            "所持ガチャチケット：%d枚"
        ): (
            "Spend %d gacha tickets to draw again?\n"
            "\n"
            "Tickets owned: %d"
        ),
        "ガチャチケットが足りません。": "Not enough gacha tickets.",
        (
            "処理中です。\n"
            "\n"
            "失敗する恐れがありますので\n"
            "電源を切ったり、\n"
            "通信を遮断したりしないで下さい。"
        ): (
            "Processing...\n"
            "\n"
            "Keep your device on and connected until this finishes."
        ),
        (
            "未反映のアイテムがありましたので\n"
            "反映処理中です。\n"
            "\n"
            "失敗する恐れがありますので\n"
            "電源を切ったり、\n"
            "通信を遮断したりしないで下さい。"
        ): (
            "Applying pending items...\n"
            "\n"
            "Keep your device on and connected until this finishes."
        ),
        (
            "サーバーデータが更新されました。\n"
            "\n"
            "最新のデータをダウンロードする為、\n"
            "タイトルに戻ります。"
        ): (
            "Server data was updated.\n"
            "\n"
            "Returning to the title screen to download the latest data."
        ),
        (
            "新しいバージョンのアプリが\n"
            "公開されました。\n"
            "\n"
            "アプリを最新版に更新して下さい。"
        ): (
            "A new version is available.\n"
            "\n"
            "Update the app to continue."
        ),
        (
            "現在サービス停止中です。\n"
            "\n"
            "正式サービス公開まで、\n"
            "しばらくお待ちください。"
        ): (
            "The service is currently unavailable.\n"
            "\n"
            "Please wait for the official launch."
        ),
        (
            "初回ゲーム開始時に\n"
            "引き継ぎコードとユーザーIDを入力して\n"
            "ユーザーデータの引き継ぎが行えます。\n"
            "引き継ぎコードの有効期限は一ヶ月です。\n"
            "引き継ぎ後は引き継ぎ前の端末の\n"
            "データは使用できなくなります。\n"
            "パーティー編成などの一部データは\n"
            "コード発行時のものが引き継がれます。\n"
            "\n"
            "以上に同意された上で\n"
            "引き継ぎコードを発行する場合はこちら"
        ): (
            "Enter your transfer code and player ID\n"
            "when you first start the game to move your save.\n"
            "The code is valid for one month.\n"
            "After transfer, the save can no longer be used\n"
            "on the original device. Some data, including team\n"
            "lineups, transfers as it was when the code was issued.\n"
            "\n"
            "Create a transfer code?"
        ),
        (
            "保存されたデータを一旦削除して\n"
            "再度ダウンロードします。\n"
            "プレイ中に強制終了が頻発するなど\n"
            "保存データの破損が考えられる場合に限り行ってください。"
        ): (
            "Repairing data redownloads local game files.\n"
            "Use it if the game keeps crashing and\n"
            "you suspect damaged local files."
        ),
        (
            "※プレイデータは削除されません。\n"
            "※削除したデータを再度ダウンロードするため、\n"
            "大容量の通信が発生します。\n"
            "　Wi-Fi環境での通信をお勧め致します。"
        ): (
            "Your progress is kept.\n"
            "Repair requires a large download.\n"
            "Wi-Fi is recommended."
        ),
        "フレンドポイントを使ってできるガチャ": "Draw using Friend Points",
        "現在ガチャを使用できません。\nしばらくお待ちください。": "Gacha is currently unavailable.\nPlease try again later.",
        (
            "ToLOVEるダークネス　グラビアチャンスをご利用頂くには\n"
            "「利用規約」に同意して頂く必要があります。\n"
            "\n"
            "「利用規約を読む」でご確認の上、\n"
            "「利用規約に同意する」を押してください。"
        ): (
            "To play Gravure Chance, you must accept\n"
            "the Terms of Use.\n"
            "\n"
            "Select Read Terms to review them,\n"
            "then choose Agree to Terms."
        ),
        (
            "ジェムご購入の前に、\n"
            "特定商取引法に基づく表記について\n"
            "ご確認の上、ご購入ください。"
        ): (
            "Before purchasing gems, please review the notice\n"
            "on the Specified Commercial Transactions Act."
        ),
        "購入するのに\nジェムが%d個必要です。\n購入しますか？\n\n所持ジェム：%d個": "Spend %d gems to buy this?\n\nGems owned: %d",
        (
            "購入するのに\n"
            "ガチャチケットが%d枚必要です。\n"
            "購入しますか？\n"
            "\n"
            "所持ガチャチケット：%d枚"
        ): (
            "Spend %d gacha tickets to buy this?\n"
            "\n"
            "Tickets owned: %d"
        ),
        (
            "新たに購入すると上記のクエストが\n"
            "プレイできなくなります。\n"
            "\n"
            "本当によろしいですか？"
        ): (
            "Buying a new quest will remove access\n"
            "to the quest shown above.\n"
            "\n"
            "Continue?"
        ),
        "ジェムやアイテムを使用して\n投票エネルギーを回復することが出来ます\nエネルギーを回復しますか？": "Spend gems or items to restore voting energy?",
        (
            "ワンチャンスショットが発生しました。\n"
            "限定のコスチュームとポーズで\n"
            "一度きりの撮影に望むことが出来ます。\n"
            "ワンチャンスショットを行いますか？\n"
            "※ワンチャンスショットで撮影したカードは\n"
            "再撮影をすることが出来ません"
        ): (
            "One Chance Shot is available.\n"
            "Take a one-time photo using an exclusive\n"
            "costume and pose. Start the shot?\n"
            "\n"
            "Cards from One Chance Shot can't be reshot."
        ),
        (
            "※ワンチャンスショットに使用したコスチュームは\n"
            "ギフトボックスに送られました。"
        ): (
            "The costume used for One Chance Shot\n"
            "was sent to your Gift Box."
        ),
        "Google Playストアに接続できませんでした。\n\nGooglePlayストアのバージョンが古いか、\nもしくは端末にGoogleアカウントが\n設定されていない可能性があります。": "Could not connect to the Google Play Store.\n\nCheck that the Play Store is up to date\nand that this device has a Google account.",
        "購入できませんでした。": "Purchase failed.",
        "開催まで%d日%d時間": "Starts in %d d %d h",
        "開催まで%d時間": "Starts in %d h",
        "開催まで$CR%d$CE分": "Starts in $CR%d$CE min",
        "開催まで%d秒": "Starts in %d sec",
        "エネルギー回復量が最大値を超えるため\n回復することが出来ませんでした": "Restoring energy would exceed the limit.",
    },
    "msg_Item.bin": {
        "ジェム": "Gems",
        "無償ガチャを引くポイント\\n": "Points for free gacha draws.\\n",
    },
}


def localize_gift_box(strings: list[str]) -> None:
    # The native formatters may ignore the trailing, fixed limit argument.
    strings[38] = "Gifts stay here until claimed or deleted."
    strings[80] = "Gifts %d"
