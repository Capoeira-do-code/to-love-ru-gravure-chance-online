"""Reviewed English for the stock social, transfer, and connection prompts."""

# Exact stock message strings. The archive builder validates the controls
# before applying these entries alongside the other reviewed messages.
SOCIAL_MESSAGE_OVERRIDES = {
    "msg_System.bin": {
        (
            "更新データが見つかりました\nダウンロード準備が整ったら、\n"
            "ダウンロードを開始してください\n　\n※ゲームをプレイするには\n"
            "データをダウンロードする必要があります\n※大容量の通信が発生しますので、\n"
            "3G回線では時間がかかる事があります\n　Wi-Fi環境での通信をお勧め致します"
        ): "Game data is ready to load.\nYou need these files to play.",
        (
            "更新データが見つかりました。\nダウンロード準備が整ったら、\n"
            "ダウンロードを開始してください。\n\n※ゲームをプレイするには\n"
            "データをダウンロードする必要があります。\n※大容量の通信が発生しますので、\n"
            "３Ｇ回線では時間がかかる事があります。\n　Wi-Fi環境での通信をお勧め致します。"
        ): "Game data is ready to load.\nYou need these files to play.",
        "更新データをチェックしています": "Checking for game data...",
        "更新データをダウンロードしています": "Loading game data...",
        (
            "※大容量の通信が発生しますので、\n3G回線では時間がかかる事があります\n"
            "　Wi-Fi環境での通信をお勧め致します"
        ): "Loading these files may take a moment.",
        (
            "※プレイデータは削除されません\n※削除したデータを再度ダウンロードするため、\n"
            "大容量の通信が発生します\n　Wi-Fi環境での通信をお勧め致します。"
        ): "Your save is kept.\nRepair reloads the game files.",
        (
            "※プレイデータは削除されません。\n※削除したデータを再度ダウンロードするため、\n"
            "大容量の通信が発生します。\n　Wi-Fi環境での通信をお勧め致します。"
        ): "Your save is kept.\nRepair reloads the game files.",
        "通算ログインボーナス　%d日目": "Total login bonus: day %d",
        "フレンド: %d回　ゲスト: %d回": "Friends: %d  Guests: %d",
        "フレンドポイント　%dP": "Friend Points: %d",
        (
            "サーバーデータが更新されました。\n"
            "\n"
            "最新のデータをダウンロードする為、\n"
            "タイトルに戻ります"
        ): (
            "Game data has changed.\n"
            "Returning to the title screen to load it."
        ),
        (
            "新しいバージョンのアプリが公開されました\n"
            "\n"
            "アプリを最新版に更新して下さい"
        ): (
            "A new version is available.\n"
            "Update the app to continue."
        ),
        (
            "初回ゲーム開始時に\n"
            "プレイヤーIDと引き継ぎコードを入力して\n"
            "ユーザーデータの引き継ぎが行えます。\n"
            "引き継ぎコードの有効期限は一ヶ月です。\n"
            "引き継ぎ後は引き継ぎ前の端末の\n"
            "データは使用できなくなります。\n"
            "パーティー編成などの一部データは\n"
            "コード発行時のものが引き継がれます。\n"
            "\n"
            "以上に同意された上で\n"
            "引き継ぎコードを発行しますか？"
        ): (
            "Enter your player ID and transfer code\n"
            "when you first launch the game.\n"
            "The code is valid for one month.\n"
            "After transfer, the original device can no\n"
            "longer use the save.\n"
            "Some data, such as team lineups, is copied\n"
            "as it was when the code was created.\n"
            "\n"
            "Create a transfer code?"
        ),
        (
            "あなたのプレイヤーID\n"
            "%09d\n"
            "　\n"
            "あなたの引き継ぎコード\n"
            "%s"
        ): (
            "Player ID\n"
            "%09d\n"
            "\n"
            "Transfer code\n"
            "%s"
        ),
        "ダウンロードデータを反映します": "Applying downloaded data...",
        (
            "新しい名前をいれてください\n"
            "※最大10文字まで"
        ): (
            "Enter a new name.\n"
            "Up to 10 characters."
        ),
        "タイトルへ戻りますか？": "Return to the title screen?",
        "引き継ぎコードを入力する方はこちら": "Enter a transfer code",
        "フレンド申請を行いますか？": "Send a friend request?",
        "フレンド申請を承諾しますか？": "Accept this friend request?",
        "フレンド申請を拒否しますか？": "Decline this friend request?",
        (
            "あなたのフレンドID\n"
            "「%09d」"
        ): (
            "Your friend ID\n"
            "%09d"
        ),
        "検索するフレンドIDを入力（数字10文字）": "Enter the 9-digit friend ID.",
        "%d年前": "%d yr ago",
        "%dか月前": "%d mo ago",
        "%d週間前": "%d wk ago",
        "%d日前": "%d d ago",
        "%d時間前": "%d hr ago",
        "%d分前": "%d min ago",
        "%d秒前": "%d sec ago",
        "セーブデータロード中": "Loading Save",
        "セーブデータをロードしています。": "Loading your save...",
        "データ更新チェック": "Checking for Updates",
        "更新データをチェックしています。": "Checking for updates...",
        "データ更新確認": "Update Available",
        "データ更新中": "Downloading Update",
        "フレンド最大数拡張確認": "Expand Friends List",
        "フレンド最大数ＭＡＸ": "Friends List at Maximum",
        (
            "フレンド最大数が\n"
            "拡張上限に達しているため\n"
            "これ以上、拡張できません。"
        ): (
            "Your friends list is already\n"
            "at maximum capacity."
        ),
        "フレンド最大数拡張完了": "Friends List Expanded",
        (
            "フレンド最大数を\n"
            "%dに拡張しました。"
        ): "Your friends list can now hold %d friends.",
        "サーバーデータ更新": "Server Update",
        (
            "サーバーデータが更新されました。\n"
            "\n"
            "最新のデータをダウンロードする為、\n"
            "タイトルに戻ります。"
        ): (
            "Game data has changed.\n"
            "Returning to the title screen to load it."
        ),
        "サービス停止中": "Service Unavailable",
        "手紙削除確認": "Delete Letter",
        "この手紙を削除しますか？": "Delete this letter?",
        "引き継ぎコード発行": "Create Transfer Code",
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
            "Enter your player ID and transfer code\n"
            "when you first launch the game.\n"
            "The code is valid for one month.\n"
            "After transfer, the original device can no\n"
            "longer use the save.\n"
            "Some data, such as team lineups, is copied\n"
            "as it was when the code was created.\n"
            "\n"
            "Create a transfer code?"
        ),
        "引き継ぎコード表示": "Transfer Code",
        (
            "あなたのプレイヤーID\n"
            "「%s」\n"
            "\n"
            "あなたの引き継ぎコード\n"
            "「%s」"
        ): (
            "Player ID\n"
            "%s\n"
            "\n"
            "Transfer code\n"
            "%s"
        ),
        (
            "忘れないように\n"
            "自分にメールを送る場合はこちら"
        ): "Email yourself a copy of your transfer code.",
        "データ反映": "Applying Game Data",
        "ダウンロードデータを反映します。": "Applying game data...",
        (
            "プレイヤーIDと引き継ぎコードを\n"
            "入力してください"
        ): (
            "Enter your player ID\n"
            "and transfer code."
        ),
        "引き継ぎコード（英数12文字）": "Transfer code (12 letters or digits)",
        "プレイヤーID（数字9文字）": "Player ID (9 digits)",
        "データ修復": "Repair Game Data",
        "フレンド登録限界数が%d増えました": "Friend limit increased by %d.",
        "フレンドポイント ： %dポイント": "Friend Points: %d",
        (
            "コメントをいれてください\n"
            "※最大30文字まで"
        ): (
            "Enter a comment.\n"
            "Up to 30 characters."
        ),
        "ユーザーコメント変更完了しました。": "Profile comment updated.",
        (
            "この画面情報を保存しておいて下さい\n"
            " \n"
            "あなたのプレイヤーID\n"
            "%09d\n"
            " \n"
            "あなたの引き継ぎコード\n"
            "%s\n"
            " "
        ): (
            "Save these details.\n"
            "\n"
            "Player ID\n"
            "%09d\n"
            "\n"
            "Transfer code\n"
            "%s"
        ),
        (
            "端末にアカウントデータが存在しないため、\n"
            "フレンドコードと引き継ぎコードを発行できませんでした"
        ): (
            "No account data on this device.\n"
            "Friend and transfer codes are unavailable."
        ),
    },
    "msg_APIError.bin": {
        (
            "通信エラーが発生しました。\n"
            "時間を置いてから\n"
            "通信環境の良い所で再度お試しください。\n"
            "[%u] [%u]"
        ): (
            "Connection error.\n"
            "Wait a moment, then try again\n"
            "on a stable connection.\n"
            "[%u] [%u]"
        ),
        (
            "サーバーエラーが発生しました。\n"
            "しばらく時間を置いてから\n"
            "再度お試しください。\n"
            "[%u]"
        ): (
            "Server error. Please try again shortly.\n"
            "[%u]"
        ),
        (
            "ただいまサーバーメンテナンス中です。\n"
            "しばらく時間を置いてから\n"
            "再度お試しください。"
        ): (
            "The server is down for maintenance.\n"
            "Please try again later."
        ),
        "フレンド承諾待ち": "Incoming Friend Request",
        (
            "フレンド申請限界数に達している為、\n"
            "フレンド申請できません。"
        ): "You've reached your friend request limit.",
        (
            "相手がフレンド申請限界数に達している為、\n"
            "フレンド申請できません。"
        ): (
            "This player has reached the limit\n"
            "for incoming friend requests."
        ),
    },
    "msg_Tutorial.bin": {
        (
            "ようこそ、『ToLOVEるダークネスGC』の世界へ！\n"
            "早速ですがモモのグラビアを撮ってみましょう！"
        ): (
            "Welcome to Gravure Chance!\n"
            "Let's take a photo of Momo."
        ),
    },
}
