"""Translate recurring battle effects and compound skills in the pinned catalog."""

import re
import unicodedata


_COLORS = dict(zip("赤青緑黄紫桃", ("red", "blue", "green", "yellow", "purple", "pink")))
_COLOR_CODE = r"[赤青緑黄紫桃]"
_COLOR = rf"{_COLOR_CODE}色?"
_COLOR_LIST = rf"{_COLOR}(?:[,、・と]{_COLOR})*"
_NUMBER = r"[0-9]+(?:\.[0-9]+)?"
_PERCENT = rf"{_NUMBER}(?:%?~{_NUMBER})?%"
_STAT_NAMES = {"HP": "HP", "攻撃": "ATK", "防御": "DEF", "回復": "Recovery"}
_STAT = r"(?:HP|攻撃力?|防御力?|回復力?)"
_STATS = rf"{_STAT}(?:[と、]{_STAT})*"
_SUBJECT = re.compile(rf"(?:(?P<self>自分の)|(?:味方の)?(?:(?P<colors>{_COLOR_LIST})属性の(?:味方の)?)?)")
_STAT_EFFECT = re.compile(rf"(?P<stats>{_STATS})を(?P<amount>{_PERCENT})")
_BOOST_DIVIDER = re.compile(r"アップ[,、]\s*")
_CONDITIONS = (
    (re.compile(rf"(?P<colors>{_COLOR_LIST})ドロップを(?P<count>\d+)[個つ]以上消すと、?\s*"),
     "Match {count}+ {colors} orbs to {effect}"),
    (re.compile(r"(?P<count>\d+)色以上消すと、?\s*"), "Match {count}+ colors to {effect}"),
    (re.compile(r"(?P<count>\d+)コンボ(?P<above>以上)?で、?\s*"), "At {count}{above} combos, {effect}"),
)
_SELF_OR_ALL = r"自分|青属性全員"


def _color_names(colors: str) -> str:
    return "/".join(_COLORS[color[0]] for color in re.split(r"[,、・と]", colors))


def _join_names(names: list[str]) -> str:
    if len(names) < 2:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _stat_names(stats: str) -> str:
    return _join_names([_STAT_NAMES[name.removesuffix("力")] for name in re.split("[と、]", stats)])


def _translate_boost(line: str) -> str | None:
    if not line.endswith(("アップ", "アップする")):
        return None
    subject = _SUBJECT.match(line)
    first_effect = line[subject.end():].removesuffix("する").removesuffix("アップ")
    effects = [_STAT_EFFECT.fullmatch(effect) for effect in _BOOST_DIVIDER.split(first_effect)]
    if not all(effects):
        return None
    amounts = [
        f"{_stat_names(effect['stats'])} by {effect['amount'].replace('~', '-')}" for effect in effects
    ]
    owner = "this card's" if subject["self"] else "allies'"
    if subject["colors"]:
        owner = f"{_color_names(subject['colors'])} allies'"
    return f"Raise {owner} {_join_names(amounts)}"


_BATTLE_RULES = (
    (rf"(?P<colors>{_COLOR})ドロップを、?全て同色の強化ドロップに変化",
     "Enhance all {colors} orbs"),
    (rf"(?P<target>{_SELF_OR_ALL})のHPを回復の(?P<amount>{_PERCENT})回復",
     "Restore HP to {target} equal to {amount} of Recovery"),
    (rf"HPを(?P<amount>{_PERCENT})回復", "Restore {amount} HP"),
    (rf"(?P<turns>\d+)ターンの間、(?P<colors>{_COLOR_LIST})属性の攻撃を(?P<amount>{_PERCENT})カットする",
     "For {turns} turns, reduce {colors} attack damage by {amount}"),
    (rf"(?P<colors>全|{_COLOR_LIST})属性の敵の攻撃を(?P<first>{_PERCENT})ダウン,"
     rf"(?P<second_stat>回復|防御)を(?P<second>{_PERCENT})ダウン",
     "Lower {enemies}' ATK by {first} and {second_stat} by {second}"),
    (rf"(?P<colors>{_COLOR_LIST})属性の敵にスキルロックの状態異常を付与",
     "Inflict Skill Lock on {colors} enemies"),
    (rf"(?P<colors>{_COLOR})属性の敵の攻撃,(?P<second_stat>回復|防御)を"
     rf"(?P<first>{_NUMBER}),(?P<second>{_PERCENT})ダウン",
     "Lower {enemies}' ATK/{second_stat} by {first}/{second}"),
    (rf"味方の(?P<colors>{_COLOR})属性と【麗】タイプの攻撃力を(?P<amount>{_PERCENT})アップする",
     "Raise ATK of {colors} and Beauty-type allies by {amount}"),
)
_BATTLE_RULES = tuple((re.compile(pattern), template) for pattern, template in _BATTLE_RULES)


_COMPOUND_RULES = (
    (rf"(?P<colors>{_COLOR})属性のHPを(?P<first>{_PERCENT})アップし、\n"
     rf"(?P<count>\d+)色以上消すと、味方の(?P=colors)属性の攻撃を(?P<second>{_PERCENT})アップ",
     "Raise {colors} allies' HP by {first}.\nMatch {count}+ colors to raise their ATK by {second}."),
    (rf"(?:味方の)?(?P<colors>{_COLOR_CODE})色?属性の(?P<stats>{_STATS})を(?P<first>{_PERCENT})アップし、"
     rf"(?P=colors)ドロップを\s*(?P<count>\d+)個以上消すと、\s*"
     rf"(?P=colors)属性の味方の攻撃を(?P<second>{_PERCENT})アップ",
     "Raise {colors} allies' {stats} by {first}.\nMatch {count}+ {colors} orbs to raise their ATK by {second}."),
    (rf"味方の(?P<colors>{_COLOR})属性の攻撃力を(?P<first>{_PERCENT})アップし、\n"
     rf"(?P<count>\d+)コンボ以上でさらに(?P=colors)属性の攻撃力を(?P<second>{_PERCENT})アップする",
     "Raise {colors} allies' ATK by {first}.\nAt {count}+ combos, raise it by a further {second}."),
    (rf"(?P<first_color>{_COLOR})ドロップを(?P<first_count>\d+)つ消すと(?P=first_color)属性の攻撃力(?P<first>{_PERCENT})、\n"
     rf"(?P<second_color>{_COLOR})ドロップを(?P<second_count>\d+)つ消すと(?P=second_color)属性の攻撃力(?P<second>{_PERCENT})アップする",
     "Match {first_count} {first_color} orbs to raise {first_color} ATK by {first}.\n"
     "Match {second_count} {second_color} orbs to raise {second_color} ATK by {second}."),
    (rf"桃ドロップを(?P<first_count>\d+)個以上消すと、味方の(?P<colors>{_COLOR})属性の攻撃を(?P<first>{_PERCENT})、\n"
     rf"(?P<second_count>\d+)個以上消すと、(?P<second>{_PERCENT})アップする",
     "Raise {colors} allies' ATK by {first} at {first_count}+ pink orbs,\n"
     "or by {second} at {second_count}+ pink orbs."),
    (rf"(?P<colors>{_COLOR})属性の攻撃力を(?P<first>{_PERCENT})アップ、回復力を(?P<second>{_PERCENT})アップ\n"
     rf"回復ドロップを(?P<count>\d+)個以上消すと攻撃力(?P<third>{_PERCENT})アップ",
     "Raise {colors} allies' ATK by {first} and Recovery by {second}.\n"
     "Match {count}+ healing orbs to raise ATK by {third}."),
    (rf"紫属性の攻撃力を(?P<first>{_PERCENT})アップ、(?P<colors>{_COLOR})属性のHPを(?P<second>{_PERCENT})アップ\n"
     rf"(?P=colors)ドロップを(?P<count>\d+)個以上消すと、味方の紫属性の攻撃を(?P<third>{_PERCENT})アップ",
     "Raise purple allies' ATK by {first} and {colors} allies' HP by {second}.\n"
     "Match {count}+ {colors} orbs to raise purple allies' ATK by {third}."),
    (rf"味方の(?P<colors>{_COLOR})属性のHPを(?P<amount>{_PERCENT})アップ。さらに、ダメージを食らって\n"
     r"HPが0になっても、HP1で耐えることがある。",
     "Raise {colors} allies' HP by {amount}.\nDamage that would reduce HP to 0 may leave 1 HP."),
    (rf"味方の(?P<colors>{_COLOR})属性のHPを(?P<first>{_PERCENT})、攻撃、回復を(?P<second>{_PERCENT})アップする",
     "Raise {colors} allies' HP by {first}, and ATK and Recovery by {second}."),
    (rf"(?P<colors>{_COLOR_LIST})の(?P<count>\d+)色の攻撃が成立すると攻撃力が(?P<amount>{_PERCENT})アップ",
     "Attack with all {count} colors ({colors}) to raise ATK by {amount}."),
    (rf"(?P<colors>{_COLOR_LIST})ドロップを消すと攻撃力が(?P<first>{_PERCENT})アップ\n"
     rf"クエスト終了後にバトル参戦キャラが得られる\n親密度が(?P<second>{_PERCENT})アップする",
     "Match {colors} orbs to raise ATK by {first}.\n"
     "Obtain the participating character after the quest.\nIncrease affinity by {second}."),
    (rf"味方の(?P<colors>{_COLOR})属性のHPを(?P<first>{_PERCENT})アップ,(?P<second_stat>攻撃|回復)を"
     rf"(?P<second>{_PERCENT})アップ,\n(?P<orb>全|{_COLOR})ドロップに桃ドロップの(?P<third>{_PERCENT})の回復能力付与",
     "Raise {colors} allies' HP by {first} and {second_stat} by {second}.\n"
     "Give {orb} orbs {third} of a pink orb's healing effect."),
    (rf"味方の攻撃力を(?P<first_count>\d+)コンボで(?P<first>{_PERCENT}),"
     rf"(?P<second_count>\d+)コンボで(?P<second>{_PERCENT}),\n(?P<third_count>\d+)コンボ以上で(?P<third>{_PERCENT})アップする",
     "Raise allies' ATK by {first} at {first_count} combos, {second} at {second_count},\n"
     "or {third} at {third_count}+ combos."),
)
_COMPOUND_RULES = tuple((re.compile(pattern), template) for pattern, template in _COMPOUND_RULES)


# Reviewed orb descriptions for the recovered outfits that show these skills.
REVIEWED_ORB_DESCRIPTIONS = {
    "緑色ドロップを、いくつか桃色ドロップに変化": "Turn some green orbs into pink orbs.",
    "赤色ドロップを、いくつか桃色ドロップに変化": "Turn some red orbs into pink orbs.",
    "青色ドロップを緑色ドロップに、\n黄色ドロップを桃色ドロップに変化する":
        "Turn blue orbs green\nand yellow orbs pink.",
    "黄色ドロップを紫色ドロップに、\n青色ドロップを桃色ドロップに変化する":
        "Turn yellow orbs purple\nand blue orbs pink.",
}


_INDIVIDUAL = {
    "必殺攻撃(クリスマスEVのボス用)": "Finishing attack (Christmas event boss)",
    "必殺攻撃(RPGEVのボス用)": "Finishing attack (RPG event boss)",
    "敵1体の攻撃,防御を50,50%ダウン": "Lower one enemy's ATK/DEF by 50/50%",
    "ランダムドロップモグモグのスキル名違い": "Alternate skill name for Random Orb Munch",
    "ダメージを与えつつ青ドロップをお邪魔ドロップに変換":
        "Deal damage and convert blue orbs into jammer orbs",
    "敵全体に紫属性の攻撃の500~1000%ダメージを与え、\n2ターンの間、敵の攻撃力を半減する。":
        "Deal 500-1000% of ATK as purple damage to all enemies,\nthen halve enemy ATK for 2 turns.",
    "3色以上の攻撃が成立すると攻撃力が200%アップ、\n4色以上の攻撃が成立すると攻撃力が300%アップする":
        "Raise ATK by 200% when attacking with 3+ colors,\nor 300% when attacking with 4+ colors.",
    "ドロップを3色以上消すと味方の攻撃力が150%、\n4色以上消すと250%、5色以上消すと400%アップする":
        "Raise allies' ATK by 150% when matching 3+ colors,\n250% at 4+ colors, or 400% at 5+ colors.",
    "4色以上消すと、味方の攻撃を300%アップ。\nさらにクエスト終了後にバトル参戦キャラが得られる\n親密度が5%アップする":
        "Match 4+ colors to raise allies' ATK by 300%.\n"
        "Obtain the participating character after the quest.\nIncrease affinity by 5%.",
    "味方の青属性の攻撃力を300%アップ。\nさらに紫ドロップを10つ以上消すと\n味方の紫属性の攻撃力を500%アップする":
        "Raise blue allies' ATK by 300%.\nMatch 10+ purple orbs to raise\npurple allies' ATK by 500%.",
    "5コンボ以上で、味方の黄属性の攻撃を400%アップ,\n回復を50%アップ":
        "Yellow ATK +400%, REC +50% at 5+ combos.",
    "黄と紫属性の攻撃力を50%アップ。\nさらに黄ドロップを10つ以上消すと黄属性の攻撃力を300%、\n紫ドロップ9個以上消すと200%アップする":
        "Raise yellow and purple ATK by 50%.\nMatch 10+ yellow orbs to raise yellow ATK by 300%,\n"
        "or 9+ purple orbs to raise purple ATK by 200%.",
    "自分の攻撃力を50%アップ。\nさらに紫ドロップを10つ以上消すと自分の攻撃力を300%、\n15つ以上消すと自分の攻撃力を700%アップする":
        "Raise this card's ATK by 50%.\nMatch 10+ purple orbs for a 300% ATK boost,\n"
        "or 15+ for a 700% ATK boost.",
}


def _from_template(match: re.Match[str], template: str) -> str:
    fields = {key: value.replace("~", "-") for key, value in match.groupdict().items()}
    if colors := fields.get("colors"):
        fields["colors"] = "all" if colors == "全" else _color_names(colors)
        fields["enemies"] = f"{fields['colors']} enemies"
    for field in ("first_color", "second_color"):
        if color := fields.get(field):
            fields[field] = _color_names(color)
    if target := fields.get("target"):
        fields["target"] = "this card" if target == "自分" else "all blue cards"
    if stats := fields.get("stats"):
        fields["stats"] = _stat_names(stats)
    if stat := fields.get("second_stat"):
        fields["second_stat"] = _stat_names(stat)
    if orb := fields.get("orb"):
        fields["orb"] = "all" if orb == "全" else _color_names(orb)
    return template.format_map(fields)


def translate_skill_description(source: str) -> str | None:
    """Return a checked English battle description when its exact structure is known."""
    line = unicodedata.normalize("NFKC", source)
    if line in _INDIVIDUAL:
        return _INDIVIDUAL[line]
    for rule, template in (*_COMPOUND_RULES, *_BATTLE_RULES):
        if match := rule.fullmatch(line):
            return _from_template(match, template)
    for rule, template in _CONDITIONS:
        if condition := rule.match(line):
            effect = _translate_boost(line[condition.end():])
            if effect:
                fields = condition.groupdict()
                fields["effect"] = effect[0].lower() + effect[1:]
                if "colors" in fields:
                    fields["colors"] = _color_names(fields["colors"])
                if "above" in fields:
                    fields["above"] = "+" if fields["above"] else ""
                return template.format_map(fields)
    return _translate_boost(line)


# ID-scoped corrections for the recovered outfit families and common starter cards.
REVIEWED_SKILL_FIELDS = {
    110110000: {"description": "This card gains 200-400 ATK\nand 100-200 REC for 2-4 turns."},
    122510000: {"name": "Warm Winter Breath", "description": "Recover 2000-4000 HP."},
    142980000: {"description": "Yellow allies gain 25-50% ATK and\n25-50% REC for 2-4 turns."},
    254870001: {"name": "Anniversary Trans Carnival"},
    **{
        skill_id: {"name": f"{character} Dark Sailor Heal", "description": "Recover HP each turn for 5 turns."}
        for skill_id, character in zip(
            range(113410000, 113490000, 10000),
            ("Lala's", "Momo's", "Nana's", "Golden Darkness'", "Mea's", "Haruna's", "Yui's", "Mikan's"),
            strict=True,
        )
    },
    **{
        skill_id: {"description": "Recover HP each turn for 5 turns."}
        for skill_id in range(115110000, 115190000, 10000)
    },
    **{
        skill_id: {
            "name": f"{character} Imp Dress Debuff",
            "description": "Reduce red enemy ATK by 200-400\nand DEF by 50-100 for 2-5 turns.",
        }
        for skill_id, character in zip(
            range(122410000, 122490000, 10000),
            ("Lala's", "Momo's", "Nana's", "Golden Darkness'", "Mea's", "Haruna's", "Yui's", "Mikan's"),
            strict=True,
        )
    },
    **{
        skill_id: {"description": "Set the board to this character's pattern."}
        for skill_id in range(151410000, 151490000, 10000)
    },
}


ACTIVE_SKILL_FIT_NAMES = {
    118640000: "Golden Darkness's Christmas Blessing",
    121100000: "Riko's Carefree Bounce",
    122500000: "Riko's Imp Dress Debuff",
    138360000: "Haruna's Quest Hero Guard",
    140060000: "Haruna's Gift Swap: Pink & Purple",
    153960000: "Haruna's Anniversary Dress Orb Boost",
    155760000: "Haruna's Hide & Cat Heal Orbs",
    159500000: "Riko's Hot Spring Yukata Massage",
}
ACTIVE_SKILL_FIT_NAMES.update({
    skill: "Golden Darkness " + suffix for skill, suffix in {
        112840000: "Cheerleader Boost",
        115640000: "Blood Lolita Bounce",
        123540000: "Blue Racing Swim Sway",
        124140000: "Celebration Dress Boost",
        130240000: "Summer Uniform Cleanse",
        130640000: "Bunny Poison Cleanse",
        130740000: "Bunny Poison Cleanse",
        132240000: "Cute Imp Guard",
        132640000: "Orange Racing Swim Sway",
        134040000: "Blessed Dress Boost",
        134640000: "Brown Duffle Warmth",
        134740000: "Brown Duffle Warmth",
        137140000: "Armored Bikini Flash",
        140540000: "White School Swim Charm",
        142040000: "Casualwear Cleanse",
        142940000: "Shrine Maiden Boost",
        143140000: "Little Sister Casual Bounce",
        145440000: "Girly Imp Boost",
        146840000: "Discipline Patrol Guard",
        150240000: "Summer Uniform Debuff",
        152340000: "Boyish Imp Charm",
        153740000: "Black Chinese Dress Charm",
    }.items()
})

for _first, _suffix in (
    (127810000, "Kunoichi Sure-Hit Charm"),
    (129510000, "Misty Yukata Massage"),
    (137710000, "Ninja Sure-Hit Charm"),
):
    for _i, _name in enumerate((
        "Lala", "Momo", "Nana", "Golden Darkness", "Mea",
        "Haruna", "Yui", "Mikan", "Nemesis", "Riko",
    )):
        ACTIVE_SKILL_FIT_NAMES[_first + _i * 10000] = f"{_name}'s {_suffix}"
