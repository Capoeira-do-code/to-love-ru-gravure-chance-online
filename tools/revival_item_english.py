"""English names and descriptions for the recovered common-item catalog."""

from __future__ import annotations


_COLORS = (
    ("レッド", "赤", "Red"),
    ("ブルー", "青", "Blue"),
    ("グリーン", "緑", "Green"),
    ("イエロー", "黄", "Yellow"),
    ("パープル", "紫", "Purple"),
)
_EGG_GRADES = (
    ("", "少し", "", 100),
    ("Ｓ", "", "S ", 1_000),
    ("Ｈ", "かなり", "H ", 10_000),
    ("Ｕ", "大量", "U ", 100_000),
)
_MATERIALS = (
    ("フラッシュ", "フラッシュ", "Flash"),
    ("レンズ", "レンズ", "Lens"),
    ("クリーナー", "メンテ道具", "Cleaner"),
    ("レフ板", "レフ板", "Reflector"),
    ("リキッド", "現像液", "Developer"),
)
_MATERIAL_SIZES = (
    ("小", "小さな", "Small "),
    ("中", "普通の", ""),
    ("大", "大きな", "Large "),
)
_AFFINITY_GIFT_RECIPIENTS = (
    ("メア", "Mea"), ("唯", "Yui"), ("モモ", "Momo"), ("ララ", "Lala"),
    ("ナナ", "Nana"), ("春菜", "Haruna"), ("ネメシス", "Nemesis"), ("美柑", "Mikan"),
    ("ヤミ", "Golden Darkness"),
)

ITEM_TEXT_OVERRIDES = {
    "コイン": "Coins",
    "ゲーム内通貨\n": "In-game currency.\n",
    "フレンドポイント": "Friend Points",
    "フレポ": "Friend Points",
    "フレンドガチャを引くポイント\n": "Points for Friend Gacha.",
    "有償ジェム": "Paid Gems",
    "無償ジェム": "Free Gem",
    "ジェム": "Gems",
    "所有している有償ジェム\n": "Paid gems in your balance.\n",
    "所有している無償ジェム\n": "Free gems in your balance.\n",
    "所有しているジェム\n": "Total gems in your balance.\n",
    "コンテストポイント": "Contest Points",
    "コンテストポイントガチャで\nガチャを引けるポイント": "Points for Contest Gacha.",
    "イベントポイント": "Event Points",
    "イベントポイントガチャを\n引けるポイント": "Points for Event Gacha.",
    "未使用": "Unused",
    "ミラクル玉": "Miracle Ball",
    "Ｓミラクル玉": "S Miracle Ball",
    "Ｈミラクル玉": "H Miracle Ball",
    "拡張スキル変化に使用する\n": "Rerolls an extra skill.",
    "拡張スキル変化に使用する\n良いスキルが付きやすい": "Rerolls an extra skill.\nBetter odds for good skills.",
    "拡張スキル変化に使用する\n強力なスキルが付きやすい": "Rerolls an extra skill.\nBetter odds for strong skills.",
    "Ｅチャージ10": "Energy Charge 10",
    "Ｅチャージ20": "Energy Charge 20",
    "Ｅチャージ30": "Energy Charge 30",
    "ＥチャージＭＡＸ": "Energy Charge Max",
    "エネルギーを１０回復する\n": "Restores 10 energy.\n",
    "エネルギーを２０回復する\n": "Restores 20 energy.\n",
    "エネルギーを３０回復する\n": "Restores 30 energy.\n",
    "エネルギーを最大エネルギー分\n回復する": "Fully restores energy.",
    "投票券MAX": "Voting Ticket Max",
    "たい焼き": "Taiyaki",
    "たい焼きシルバー": "Silver Taiyaki",
    "たい焼きゴールド": "Gold Taiyaki",
    "売却するとコインを入手する\n": "Sells for 10,000 coins.",
    "売却するとコインを\nたくさん入手する": "Sells for 100,000 coins.",
    "売却するとコインを\nすごくたくさん入手する": "Sells for 1,000,000 coins.",
    "単発ガチャ券": "Single Draw Ticket",
    "SSR確定ガチャチケット": "Guaranteed SSR Ticket",
    "SR以上確定ガチャチケット": "Guaranteed SR+ Ticket",
    "ガチャを１回引くチケット\n": "One Gacha draw.",
    "イベント用のガチャを\n１回引くチケット": "One Event Gacha draw.",
    "ガチャを１回引くチケット\nＳＲ以上が確定している": "One Gacha draw.\nGuaranteed SR or higher.",
    "ポーズポイント": "Pose Points",
    "ポーズのレベルがＭＡＸ時に\n入手するポイント": "Earn from max-level poses.",
    "メモリーフィルム": "Memory Film",
    "プレミアムフィルム": "Premium Film",
    "指定カードと同じ\nシチュエーションで再撮影する": "Retake a card's photo.\nKeep its setup.",
    "指定カードのコスチューム以外の\nシチュエーションを変更出来る": "Retake with a new setup.\nKeep the costume.",
    "甘々クッキー": "Sweet Cookies",
    "猫のぬいぐるみ": "Plush Cat",
    "花束": "Bouquet",
    "スパナ": "Wrench",
    "動物DVD": "Animal DVD",
    "犬のぬいぐるみ": "Plush Dog",
    "首輪": "Collar",
    "棒アイス": "Ice Pop",
    "本": "Book",
    "ラヴMAXドリンク": "Love Max Drink",
    "ゲーム機": "Game Console",
    "とろける極甘クッキー": "Extra-Sweet Cookies",
    "もこもこ猫のぬいぐるみ": "Fluffy Plush Cat",
    "華やかなブーケ": "Fancy Bouquet",
    "こだわりの万能レンチ": "Premium Wrench",
    "プレミア動物DVD": "Premium Animal DVD",
    "ふかふか犬のぬいぐるみ": "Soft Plush Dog",
    "リッチなトロピカルアイス": "Tropical Ice Cream",
    "キュンキュン恋愛小説": "Sweet Romance Novel",
    "ラヴ∞ドリンク": "Love Infinity Drink",
    "親密度上昇アイテム\n": "Raises affinity.\n",
    "親密度上昇アイテム\n全員の親密度が大きく上昇": "Greatly raises affinity\nfor all characters.",
}

for color, attribute, english_color in _COLORS:
    for grade, amount, english_grade, experience in _EGG_GRADES:
        ITEM_TEXT_OVERRIDES[f"{grade}{color}エッグ"] = f"{english_grade}{english_color} Egg"
        ITEM_TEXT_OVERRIDES[f"強化に使うと経験値を{amount}入手\n強化元が{attribute}属性だと効率ＵＰ！"] = (
            f"{experience:,} base upgrade XP.\nBonus for {english_color.lower()} cards."
        )
    ITEM_TEXT_OVERRIDES[f"{color}スキルシード"] = f"{english_color} Skill Seed"
    ITEM_TEXT_OVERRIDES[f"強化に使うと確率で{attribute}属性\nカードのスキルが上がる"] = (
        f"May raise a skill level.\nFor {english_color.lower()} card upgrades."
    )
    for material, details, english_material in _MATERIALS:
        for size, word, english_size in _MATERIAL_SIZES:
            label = f"{english_size}{english_color} {english_material}"
            ITEM_TEXT_OVERRIDES[f"{color}{material}{size}"] = label
            ITEM_TEXT_OVERRIDES[f"ガチショットの素材\n{word}{attribute}の{details}"] = f"Material for Pro Shots.\n{label}."

for count in range(1, 11):
    ITEM_TEXT_OVERRIDES[f"投票エネルギーを{count}\n回復する"] = f"Restores {count} voting energy."
    if count < 10:
        ITEM_TEXT_OVERRIDES[f"投票券{count}"] = f"Voting Ticket {count}"

for character, english in _AFFINITY_GIFT_RECIPIENTS:
    ITEM_TEXT_OVERRIDES[f"親密度上昇アイテム\n特に{character}の親密度が大きく上昇"] = (
        f"Raises affinity.\nBonus for {english}."
    )
