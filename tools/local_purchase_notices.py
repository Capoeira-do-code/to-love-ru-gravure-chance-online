"""Read-only gem purchase notices served to managed game clients."""

from html import escape


COMMERCIAL_TRANSACTIONS_PATH = "/legal"
PAYMENT_SERVICES_PATH = "/settlement"

_NOTICES = {
    COMMERCIAL_TRANSACTIONS_PATH: {
        "en": ("Commercial Transactions", "This To Love Ru server does not sell gems for real money or collect payment details. Contact your server operator if you have a question about receiving gems."),
        "ja": ("特定商取引に関する表示", "この To Love Ru サーバーでは、現金でのジェム販売や支払い情報の収集を行いません。ジェムの入手についてはサーバー管理者にお問い合わせください。"),
    },
    PAYMENT_SERVICES_PATH: {
        "en": ("Payment Services", "Gems are an in-game balance for use on this To Love Ru server. They cannot be exchanged for cash. Contact your server operator if your balance is incorrect."),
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
             'header{color:#655980}h1{font-size:1.55rem;line-height:1.2}</style>')
    brand = '<a href="/">To Love Ru</a>' if portal else 'To Love Ru'
    return (
        f'<!doctype html><html lang="{locale}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(title)}</title>{style}</head>'
        f'<body><main><header>{brand}</header>'
        f'<h1>{escape(title)}</h1><p>{escape(description)}</p></main></body></html>'
    ).encode("utf-8")
