"""English text for the game's two embedded Android WebViews and Windows reader.

The Japanese source pages and exact Wayback captures are listed in Game-Document-Sources.md.
An English menu overlay never rewrites the Japanese files or the shared English v80 pack.
"""

from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import re


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("head", "style", "script"):
            self.skip += 1
        if not self.skip and tag in ("p", "div", "br", "li", "h1", "h2", "h3", "dt", "dd", "tr", "address"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("head", "style", "script"):
            self.skip = max(0, self.skip - 1)
        if not self.skip and tag in ("p", "div", "h1", "h2", "li", "dd", "tr"):
            self.parts.append("\n\n" if tag in ("p", "h1", "h2") else "\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(re.sub(r"\s+", " ", data))

    def text(self):
        return re.sub(r"\n{3,}", "\n\n", re.sub(r" *\n *", "\n", "".join(self.parts))).strip()


def plain_text(raw: bytes) -> str:
    parser = PlainText()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    return parser.text()


APP_PRIVACY = (
    ("This edition",
     "Offline play keeps your save on this computer. When you play online, the server you join "
     "stores your profile and progress. Ask its operator about access to your data or how to remove it. "
     "Keep your sign-in details and transfer codes private."),
    ("Original Android app · February 1, 2017",
     "This is an unofficial English rendering of FuRyu's original app privacy policy. "
     "It describes the mobile service that closed on May 31, 2018. The website had a separate privacy policy."),
    ("What the app collected",
     "The app collected your player name, activity history, advertising ID, other identifiers and cookies. "
     "It collected your email address if you contacted support. Some information came from registration "
     "at first launch and the app collected the rest automatically. Support could ask for additional details."),
    ("How FuRyu used the information",
     "The app sent these details to FuRyu's servers to run the game, improve its performance and answer "
     "inquiries. FuRyu could use statistics internally or share them with others after removing identifying "
     "information. The policy ruled out using those statistics to identify individuals."),
    ("Consent and control",
     "FuRyu displayed the policy when the app started after installation. Players had to review it before "
     "playing. Starting the service counted as consent. Players could act directly or submit a request to "
     "stop some or all collection, correct or delete information, or stop using the app and service."),
    ("Analytics and advertising",
     "FuRyu named Adjust and ART DMP as providers of tools that used cookies to collect anonymous activity "
     "history automatically. The policy referred players to each provider for details about its data use "
     "and sharing. Both used the Google Advertising ID. Players could limit advertising through Google's settings.",
     "Provider references in the original notice\nhttps://www.adjust.com/privacy_policy/\n"
     "http://www.d2cr.co.jp/about/privacy.php\nhttps://support.google.com/ads/answer/2662922"),
    ("Sharing with third parties",
     "FuRyu limited use to the purposes above. It generally required consent before disclosing stored "
     "information. Exceptions covered disclosures required by law, the named providers, and cooperation "
     "with public authorities or their contractors when seeking consent could hinder their legal duties.",
     "If consent was difficult to obtain, exceptions also covered protecting life, health or property and "
     "other situations FuRyu judged necessary under generally accepted social standards."),
    ("Questions and policy changes",
     "The game's support team handled privacy inquiries. Updates could change the data collected, its use "
     "or its recipients. For major changes, FuRyu said it would notify players before download, use in-game "
     "messages and registered email, and ask for consent again."),
)


def copyright_sections(source: str) -> tuple:
    # Preserve the actual license from the verified Android page, including its attribution.
    _, marker, notice = source.partition("MessagePack")
    if not marker or "FURUHASHI Sadayuki" not in notice or "Apache License, Version 2.0" not in notice:
        raise ValueError("Missing Android MessagePack license.")
    return (
        ("Original game credits · 2017",
         "© Kentaro Yabuki and Saki Hasemi / Shueisha and the To Love Ru Darkness Production Committee\n"
         "© FURYU Corporation."),
        ("Sound effects",
         "Sound Effect Lab\nhttp://soundeffect-lab.info/",
         "Free Sound Effects by Taira Komori\nhttp://taira-komori.jpn.org/freesound.html",
         "Kurage Kosho\nhttp://www.kurage-kosho.info/guide.html",
         "MaouDamashii\nhttp://maoudamashii.jokersounds.com/music_se.html"),
        ("MessagePack", notice.strip()),
    )


def section_text(sections: tuple) -> str:
    return "\n\n".join(heading + "\n" + "\n\n".join(paragraphs) for heading, *paragraphs in sections)


def _webview(title: str, sections: tuple) -> bytes:
    # Android inserts the HTML directly. Keep references as text, with no network resources or scripts.
    body = []
    for heading, *paragraphs in sections:
        body.append(f"<h2>{escape(heading)}</h2>")
        for paragraph in paragraphs:
            text = escape(paragraph, quote=False).replace("\n", "<br>")
            body.append(f"<p>{text}</p>")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{escape(title)}</title>'
        '<style>body{margin:0 auto;padding:12px 16px 24px;max-width:38em;background:#211d2b;'
        'color:#f7f3fa;font:15px/1.5 sans-serif;word-wrap:break-word}'
        'h2{font-size:1.12em;color:#e5c4ff;margin:1.2em 0 .4em;padding-top:.85em;border-top:1px solid #554963}'
        'h2:first-child{margin-top:0;border:0;padding:0}p{margin:.4em 0 .8em}</style>'
        '</head><body>' + "".join(body) + '</body></html>\n'
    ).encode("utf-8")


def localize_menu_pages(data: bytes) -> bytes:
    """Replace only the pages that the Android client opens from its local archive."""
    from prepare_local_data import raw_archive
    from revival_connected_gacha_banner import RATE_SHA256, RATE_SOURCE_SHA256
    from revival_english import _message_members

    if sha256(data).hexdigest() not in (RATE_SOURCE_SHA256, RATE_SHA256):
        raise ValueError("Expected the English v80 or connected drop-rate message archive.")
    records = []
    for name, kind, payload in _message_members(data):
        if name == "copyright_android.html":
            payload = _webview("Copyright", copyright_sections(plain_text(payload)))
        elif name == "privacy_policy_android.html":
            payload = _webview("App Privacy Policy", APP_PRIVACY)
        records.append((name, kind, payload))
    return raw_archive(records)


# These are explanations of the historical documents, not current contractual terms.
# Preserve the original article numbers so players can compare the Japanese text.
TERMS = (
    ("This edition",
     "This unofficial Windows version keeps offline saves on your PC. Online progress belongs to your "
     "account on the server you choose. Ask its operator about account rules and support. "
     "The original mobile service closed on May 31, 2018."),
    ("Original Terms of Use · February 1, 2017",
     "This unofficial English guide follows all 22 articles of FuRyu Corporation's Japanese terms. "
     "The rules below described the original app, its network service and related features.",
     "Playing required acceptance of the terms. A breach could end access without warning or a refund. "
     "Players under 20 and others who needed legal consent had to obtain a guardian's approval first. "
     "FuRyu treated acceptance as confirmation that they had it."),
    ("1. Rules and changes",
     "Related rules on the game's websites formed part of the agreement and took priority if they differed. "
     "Changes took effect 24 hours after posting. Players had to check regularly. Continuing to play meant "
     "acceptance. Players who declined had to stop and could not recover previous expenses."),
    ("2. Connecting to the game",
     "Players supplied their own devices, connections and service plans, paid all related costs and followed "
     "the registration and authentication instructions. Updates could be mandatory. Being unable to connect "
     "usually did not entitle a player to reimbursement."),
    ("3. Registration and personal information",
     "Players had to give accurate information when requested and promptly report changes. FuRyu could use "
     "that information to provide the service, send announcements and advertising, deliver gifts, handle "
     "problems and surveys, protect its rights and carry out purposes disclosed at registration.",
     "Contractors had to safeguard entrusted information. The terms allowed disclosure without prior consent "
     "where required by law or authorized requests, to protect rights in an emergency, to necessary "
     "contractors or to a successor taking over the service. FuRyu's privacy policy also applied."),
    ("4. IDs and passwords",
     "Players were responsible for safeguarding credentials, keeping them private and managing account "
     "activity. FuRyu disclaimed liability for misuse by others except in cases of intent or gross negligence."),
    ("5. Basic charges",
     "The app and ordinary play were generally free. Any displayed download charge, connectivity costs "
     "and separately priced features were the player's responsibility. Players had to resolve billing "
     "disputes with their carrier or payment provider. Download fees were refundable only as required by law."),
    ("6. Paid services",
     "Players could buy gems through approved payment methods and spend them on paid features. Purchase "
     "limits could apply. Players handled disputes with payment providers. The terms excluded cash conversion, "
     "returns and refunds except where required by law. Separate sales and payment notices gave details."),
    ("7. Using gems",
     "FuRyu could cap balances. Confirming a paid feature spent the stated number of gems. Without specific "
     "permission, gems were usable only in this game. Players could not transfer, lend or pledge them, "
     "offer to do so or encourage such deals. A permanent suspension cancelled the balance."),
    ("8. Saved data",
     "FuRyu could delete saves after 60 consecutive days without a connection, or earlier on suspension or "
     "termination under Article 17. It did not guarantee storage or recovery and could adjust saves without "
     "consent for operational reasons, the benefit of players or other needs it identified."),
    ("9. Ending paid features",
     "FuRyu could suspend or end paid services and the corresponding use of gems with 60 days' notice. "
     "Paid features also ended when the game service ended."),
    ("10. Changes to the game",
     "Ordinary changes could take place without warning. Changes with a serious adverse effect on players "
     "required a website announcement at least 60 days in advance."),
    ("11. Interruptions",
     "Failures, maintenance or technical and operational needs could interrupt service without advance "
     "notice. FuRyu disclaimed liability for resulting delays, interruptions and losses."),
    ("12. Cheating and unauthorized access",
     "The rules prohibited falsifying game data, unintended uses, automation, unauthorized tools, reverse "
     "engineering and deliberate changes to gameplay, content or story. Sharing or promoting cheats, "
     "interfering with systems and exploiting bugs for an advantage were also prohibited.",
     "Players could not modify, decode, translate or repurpose server communications. They had to report "
     "bugs privately through the designated support channel."),
    ("13. Other prohibited conduct",
     "The terms covered illegal activity, infringement of rights, harassment, disruption of other players, "
     "obscene or discriminatory content, threats, sexual solicitation, chain messages, pyramid schemes, "
     "commercial solicitation, fundraising and political or religious campaigning.",
     "They also prohibited impersonation, malicious traffic, false reports, defamation, unauthorized sales "
     "of game data, real-money trading, unauthorized use of the software, promoting cheats, repeated unwanted "
     "messages and playing on modified devices.",
     "The restrictions extended to interference with operation, other breaches, directing people to such "
     "material, preparing or encouraging violations and other conduct FuRyu considered inappropriate."),
    ("14. Intellectual property",
     "FuRyu and the relevant rights holders retained rights to software, names, trademarks and technology. "
     "Use of game information beyond private use, including publication and broadcasting, required "
     "express permission in advance."),
    ("15. Limits on guarantees",
     "FuRyu supplied the service as available. It did not guarantee accuracy, reliability, uninterrupted "
     "connections, continued display of posts or compatibility with every device and network.",
     "Players had to avoid excessive use. FuRyu disclaimed responsibility for resulting harm, installation "
     "problems and other issues, and for restoring device data that was lost, deleted or altered."),
    ("16. Player responsibility",
     "Information shared with other players could reach a wider audience. Players bore responsibility for "
     "what they shared and had to resolve disputes with others at their own expense. FuRyu could offer help."),
    ("17. Refusal, suspension and termination",
     "FuRyu could refuse access for inaccurate registration, past or current breaches of its agreements or "
     "other serious grounds. It could also restrict, suspend or end access without warning or reimbursement.",
     "Grounds included actual or likely breaches, bankruptcy or civil rehabilitation petitions, reversed "
     "payments, credential misuse related to a player's actions or negligence, multiple IDs, 60 days of "
     "inactivity and interference with operations. Enforcement could extend to all of a player's IDs."),
    ("18. Damages",
     "Except in cases of intent or gross negligence, FuRyu limited liability to actual, direct losses and "
     "excluded lost profits, special and indirect damages. It could seek compensation from players who "
     "infringed its rights or interests."),
    ("19. Transfers",
     "Players could not assign, pass on or pledge rights, status or benefits related to the service."),
    ("20. Support",
     "FuRyu offered notices and assistance in Japanese through specified channels. Individual replies "
     "were not guaranteed."),
    ("21. Closing the service",
     "FuRyu could close the service with 60 days' notice. A website announcement took effect after 24 hours. "
     "If circumstances beyond its control made operation difficult, it could close first and promptly explain "
     "why. Following these procedures limited claims except where the law provided otherwise."),
    ("22. Language, law and courts",
     "The Japanese text and Japanese law governed the agreement. Mandatory rules prevailed over conflicting "
     "clauses, leaving other clauses in effect where possible. The Tokyo District Court or Tokyo Summary "
     "Court had exclusive first-instance jurisdiction."),
)

WEBSITE_PRIVACY = (
    ("This edition",
     "This window displays a local English guide. Opening it does not submit a form or load the old "
     "website's advertising code. For details about the game's own data collection, open Menu > App "
     "Privacy Policy. Ask your current server operator about your online account."),
    ("FuRyu website · Historical summary",
     "The policy dated April 1, 2007 covered information that could identify a person, alone or with "
     "other records. Examples included contact details, purchases and inquiries. FuRyu described measures "
     "to prevent unauthorized access, loss and disclosure."),
    ("Use and disclosure",
     "FuRyu used information for products, services, events, samples, surveys and support. It could work "
     "with partners and contractors. Other disclosures generally required consent, with exceptions for "
     "legal duties, protection of people or property, public interests and anonymous statistics."),
    ("Cookies and advertising",
     "The site used Google Analytics and advertising cookies to measure visits and show ads based on "
     "previous visits. It described browser cookie controls and ways to opt out of personalized ads. "
     "Blocking all cookies could affect sign-in."),
    ("Privacy requests",
     "The policy described postal requests for access, corrections, suspension of use or erasure. It "
     "required identification, additional proof for representatives and return postage for certain "
     "requests. FuRyu's privacy office handled questions and complaints."),
)

CONTACT = (
    ("Get help with this edition",
     "For an online account, contact the operator of the server you joined. If your progress looks "
     "different, first check the server and account. Offline saves stay on this PC and are separate "
     "from online accounts."),
    ("What to include",
     "Give the game version, whether you chose online or offline play, the screen you were on and what "
     "you did just before the problem. Include the exact error message and approximate time. For a "
     "missing item, include its name and quantity.",
     "Hide private details in screenshots. Never send passwords, transfer codes or payment information. "
     "This window only displays instructions. It cannot send a support request."),
    ("FuRyu support · Historical summary",
     "The original support page asked players to complete all required fields and accept its privacy "
     "notice. FuRyu could reply by phone. Replies could take several business days or be declined. "
     "The page also covered cancellations, unsolicited proposals and limits on reuse of replies.",
     "FuRyu said it used submitted details to answer questions and improve services, protected the "
     "information and discarded it when no longer needed. Players under 16 needed a guardian's consent. "
     "That contact page belonged to the former mobile service."),
)

SAVE_DETAILS = (
    ("No email was sent",
     "This window cannot open a mail app. If you came from Transfer Data, return to that screen and "
     "save your player ID and transfer code together in a secure place. You will need both to transfer "
     "your account."),
    ("Keep the code private",
     "Anyone with these details may be able to take over your account. Do not send them to other "
     "players or include them in a support request."),
)

REFUNDS = (
    ("The claims period has ended",
     "This edition uses in-game balances. It cannot submit a claim for a purchase made in the original "
     "app. For a problem with your current online balance, contact your server operator. Do not send "
     "bank details or transfer codes."),
    ("FuRyu's closing notice · May 31, 2018",
     "The original Japanese service ended on May 31, 2018. FuRyu accepted refund requests for unused "
     "paid gems from June 1 at 4 pm through August 31 at 4 pm, 2018, Japan time. Free gems were excluded.",
     "Players applied through a form in the original app and kept a reference number. FuRyu checked the "
     "player's identity and remaining paid balance, then paid by bank transfer and covered the fees."),
)

STORE = (
    ("Getting items",
     "Open the in-game shop to see offers and their cost. Check the currency and quantity before "
     "confirming. This edition does not use Google Play billing."),
    ("Original store link",
     "This button used to open the Android store. The original service closed on May 31, 2018. "
     "Use the Windows launcher for this edition."),
)

WEBSITE = (
    ("Gravure Chance",
     "Make photo cards, build a team and match tiles in timed battles. Open Menu > Help for instructions "
     "or Menu > Contact for help with this edition."),
    ("Original website · May 2018",
     "FuRyu's Japanese site introduced the characters and gameplay and listed the mobile game for Android "
     "and iOS. It was free to play with optional item purchases. The original service ended on May 31, 2018. "
     "This window preserves information from the site without opening an external browser."),
)
