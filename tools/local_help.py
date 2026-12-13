"""Provide original local guide articles to the native Help menu."""

from dataclasses import replace
from types import MappingProxyType

import msgpack

from revival_catalog import MasterTable, RevivalCatalog


HELP_MASTER_ID = 23
# The discovery request must advertise the new table to clients with a cached catalog.
_REVISION_OFFSET = 5000

_ARTICLES = (
    (
        300,
        "Starting a quest",
        "<p>Open Quests, choose an area, and select a stage. For a battle, choose a helper and "
        "your team, then confirm the energy cost.</p>"
        "<p>Move an orb to line up three or more of the same color in a row or column.</p>",
        "クエストを始める",
        "<p>「クエスト」からエリアとステージを選びます。バトルでは助っ人とチームを選び、"
        "消費するスタミナを確認して出発します。</p>"
        "<p>オーブを動かし、同じ色を縦か横に3個以上そろえます。</p>",
    ),
    (
        200,
        "Making a photo card",
        "<p>Open Gravure and choose a character. Select a costume, pose, and background, "
        "then use the shutter to take a photo.</p>"
        "<p>Confirm the photo to save the card and use the chosen costume.</p>",
        "フォトカードを作る",
        "<p>「グラビア」でキャラクターを選び、コスチューム、ポーズ、背景を設定します。"
        "撮影画面でシャッターを押して写真を撮ります。</p>"
        "<p>写真を確定するとカードが保存され、選んだコスチュームは消費されます。</p>",
    ),
    (
        100,
        "Your save and items",
        "<p>Offline progress stays on this PC. Online progress belongs to your account on the server "
        "you joined. If your cards or items seem to be missing, check your play mode, server and account.</p>"
        "<p>Open <strong>Menu &gt; Items</strong> to check your inventory. Look in the Gift Box for "
        "unclaimed rewards. For help, open <strong>Menu &gt; Contact</strong>. Keep your password and "
        "transfer codes private.</p>",
        "ローカルのアカウントとアイテム",
        "<p>ローカルサーバーのアカウントは Gravure ランチャーの "
        "<strong>Usuarios e inventario</strong> で管理できます。"
        "アカウントを選び、ジェムやアイテムの数量を編集して保存します。</p>",
    ),
)


def local_help_rows(*, english: bool) -> list[dict[str, int | str]]:
    """Build root-level articles that the native Help menu can display."""
    return [
        {
            "help_id": help_id,
            "parent_id": 0,
            "subject": title_en if english else title_ja,
            "description": body_en if english else body_ja,
        }
        for help_id, title_en, body_en, title_ja, body_ja in _ARTICLES
    ]


def with_local_help(catalog: RevivalCatalog, *, english: bool, quest_reward_note: bool = False) -> RevivalCatalog:
    """Add local articles when the recovered catalog has no Help table."""
    if HELP_MASTER_ID in catalog.tables:
        return catalog

    count = msgpack.unpackb(catalog.master_count_payload, raw=False, strict_map_key=False)
    table_ids = count["data"]["id"]
    if (
        not isinstance(table_ids, list) or any(type(value) is not int for value in table_ids)
        or len(table_ids) != len(catalog.tables) or set(table_ids) != catalog.tables.keys()
    ):
        raise ValueError("Unexpected master table index for local Help.")

    tables = {}
    for table_id in table_ids:
        table = catalog.tables[table_id]
        revision = str(int(table.revision) + _REVISION_OFFSET)
        data = msgpack.unpackb(table.payload, raw=False, strict_map_key=False)
        data["data"]["last_date"] = revision
        tables[table_id] = replace(table, revision=revision, payload=msgpack.packb(data, use_bin_type=False))

    rows = local_help_rows(english=english)
    if english:
        # These details describe connected play. The offline binary uses the two base articles above.
        tips = {
            300: "<p>If you have no cards yet, take your first photo and set the new card as your leader. "
                 "A helper joins your team for the battle. You can start with one card of your own.</p>",
            200: "<p>Check your framing before confirming. The costume goes into the card, so you need "
                 "another copy to make a second card with the same outfit. You can use the card on your "
                 "team or improve it with eggs and coins.</p>",
        }
        for row in rows:
            row["description"] += tips.get(row["help_id"], "")
    if quest_reward_note:
        note = (
            "<p>First Rewards shows what you can earn on your first clear. "
            "A Red Egg is the local reward when the original costume is unavailable.</p>" if english else
            "<p>「初回報酬」で初クリア時にもらえる報酬を確認できます。"
            "元の衣装が利用できない場合は、ローカル報酬としてレッドエッグがもらえます。</p>"
        )
        next(row for row in rows if row["help_id"] == 300)["description"] += note
    revision = tables[table_ids[0]].revision
    if quest_reward_note or english:
        # Keep the existing Japanese revisions and refresh only the English help table.
        revision = str(max(int(table.revision) for table in tables.values()) + int(quest_reward_note)
                       + (2 if english else 0))
    payload = msgpack.packb({"data": {"data": rows, "last_date": revision}}, use_bin_type=False)
    tables[HELP_MASTER_ID] = MasterTable(HELP_MASTER_ID, revision, len(rows), payload)
    extended_count = msgpack.packb({"data": {"id": [*table_ids, HELP_MASTER_ID]}}, use_bin_type=False)
    return RevivalCatalog(extended_count, MappingProxyType(tables))
