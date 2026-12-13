"""Read-only gem purchase notices served to managed game clients."""

from html import escape


COMMERCIAL_TRANSACTIONS_PATH = "/legal"
PAYMENT_SERVICES_PATH = "/settlement"

_NOTICES = {
    COMMERCIAL_TRANSACTIONS_PATH: {
        "en": ("Commercial Transactions",
               "Buying items in this edition\n"
               "The shop uses in-game balances. It does not sell gems for real money or collect payment details. "
               "Before confirming, check the item, quantity, currency and total cost. Some offers depend on "
               "your server's settings.\n\n"
               "If an item is missing\n"
               "Check your inventory and Gift Box. If you spent currency and still cannot find the item, "
               "tell your server operator the item name, quantity and time of the transaction. "
               "Keep passwords and transfer codes private.\n\n"
               "Original mobile service · Historical summary\n"
               "FuRyu Corporation sold digital items in Japan for supported devices. The app displayed the "
               "price before confirmation. Players paid through Google Wallet on Android or their chosen "
               "iTunes payment method on iOS. Data charges and consumption tax applied.\n\n"
               "The seller delivered items over the internet immediately after confirmation. There was no "
               "shipping fee. The original notice excluded returns because of the nature of digital goods. "
               "That service closed on May 31, 2018."),
        "ja": ("特定商取引に関する表示", "この To Love Ru サーバーでは、現金でのジェム販売や支払い情報の収集を行いません。ジェムの入手についてはサーバー管理者にお問い合わせください。"),
    },
    PAYMENT_SERVICES_PATH: {
        "en": ("Payment Services",
               "Using gems in this edition\n"
               "Gems are an in-game balance. You can spend them on eligible offers, but you cannot exchange "
               "them for cash. Offline saves and online accounts have separate balances. When playing online, "
               "check that you joined the same server with the same account.\n\n"
               "Checking your balance\n"
               "Compare your gem total with the cost shown in the shop. If a server offers free gems, "
               "the operator sets the allowance and when it resets. Report unexpected changes to that "
               "operator with the time and the amount involved.\n\n"
               "Original mobile service · Historical summary\n"
               "FuRyu issued paid gems for use only in Gravure Chance. Android and iOS balances were "
               "separate. The payment notice listed no spending ceiling or expiry date, although an account "
               "termination forfeited unused gems. Players could check their balance in the shop.\n\n"
               "Maintenance could interrupt access. Purchases generally could not be refunded. After the "
               "service closed, FuRyu accepted claims for unused paid gems until August 31, 2018. "
               "That claim period has ended."),
        "ja": ("資金決済に関する表示", "ジェムはこの To Love Ru サーバー内で使用するゲーム内残高です。換金はできません。残高が正しくない場合はサーバー管理者にお問い合わせください。"),
    },
}
PURCHASE_NOTICE_PATHS = frozenset(_NOTICES)


def purchase_notice_text(path: str, locale: str) -> tuple[str, str]:
    return _NOTICES[path][locale]


def get_purchase_notice(path: str, locale: str, *, portal: bool = False) -> bytes:
    title, description = purchase_notice_text(path, locale)
    style = ('<link rel="stylesheet" href="/portal.css">' if portal else
             '<style>body{margin:2rem auto;padding:0 1.25rem;max-width:36rem;'
             'font:1rem/1.6 system-ui,sans-serif;color:#292439;background:#faf8ff}'
             'header{color:#655980}h1{font-size:1.55rem;line-height:1.2}'
             'h2{font-size:1.1rem;margin:1.5em 0 .4em}p{margin:.4em 0 1em}</style>')
    brand = '<a href="/">To Love Ru</a>' if portal else 'To Love Ru'
    blocks = []
    for paragraph in description.split("\n\n"):
        heading, separator, body = paragraph.partition("\n")
        if separator:
            blocks.append(f"<h2>{escape(heading)}</h2>")
        blocks.append(f"<p>{escape(body if separator else paragraph)}</p>")
    return (
        f'<!doctype html><html lang="{locale}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(title)}</title>{style}</head>'
        f'<body><main><header>{brand}</header>'
        f'<h1>{escape(title)}</h1>{"".join(blocks)}</main></body></html>'
    ).encode("utf-8")
