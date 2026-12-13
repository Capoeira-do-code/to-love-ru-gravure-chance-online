# English in-game documents

The Windows reader gives current instructions first and identifies historical material in each document. English text is an unofficial explanation. FuRyu's terms, privacy notices and payment rules described its original Japanese mobile service. The new text makes no claim to be FuRyu's official translation or the policy of a community server.

## Historical sources

The Internet Archive returned these six HTML pages with HTTP 200. The dates below identify the snapshots, which can differ from dates printed on the pages.

| Page | Wayback capture | What it establishes |
| --- | --- | --- |
| [Game website](https://www.cs.furyu.jp/toloveru-app/) | [May 7, 2018](https://web.archive.org/web/20180507085132/http://www.cs.furyu.jp:80/toloveru-app/) | The site introduced the game and characters and linked the original policies. |
| [Terms of Use](https://www.cs.furyu.jp/toloveru-app/terms/index.html) | [September 1, 2018](https://web.archive.org/web/20180901234602/http://www.cs.furyu.jp:80/toloveru-app/terms/index.html) | The terms date from February 1, 2017. The English guide follows all 22 articles of the bundled Japanese text. |
| [Privacy Policy](https://www.cs.furyu.jp/toloveru-app/privacypolicy/index.html) | [January 14, 2018](https://web.archive.org/web/20180114223748/http://www.cs.furyu.jp:80/toloveru-app/privacypolicy/index.html) | The website policy covers advertising cookies, Google Analytics and personal data requests. The Android app has its own policy. |
| [Contact](https://www.cs.furyu.jp/toloveru-app/contact/index.html) | [September 3, 2018](https://web.archive.org/web/20180903042930/http://www.cs.furyu.jp:80/toloveru-app/contact/index.html) | Support conditions and consent to use inquiry details. The current reader does not send mail. |
| [Commercial Transactions](https://www.cs.furyu.jp/toloveru-app/legal/index.html) | [September 3, 2018](https://web.archive.org/web/20180903042935/http://www.cs.furyu.jp:80/toloveru-app/legal/) | Japan-only sales, payment channels, delivery and returns. The named representative differs between the Android file and this snapshot. Both identify FuRyu as the seller. |
| [Payment Services](https://www.cs.furyu.jp/toloveru-app/settlement/index.html) | [September 3, 2018](https://web.archive.org/web/20180903042945/http://www.cs.furyu.jp:80/toloveru-app/settlement/) | Paid gem limits, expiry, separate platform balances and the balance check. |

The [publisher's closing notice](https://www.furyu.jp/wp-content/uploads/pdf/180531koukoku.pdf) and the [copy held by Japan's Financial Services Agency](https://www.fsa.go.jp/policy/prepaid/shohinken/20180601furyu.pdf) confirm the shutdown on May 31, 2018. Claims for unused paid gems ran from June 1 to August 31, 2018. The reader explains this closed process. It does not recreate a refund form. The store link gives local guidance because no original store listing was used.

## Implementation and checks

- The supplied v014 APK contains `assets/message/msg_System.lzs`. The English guide uses `content.html`, `specific_trade_android.html` and `fund_settlement_android.html` alongside the web sources. The app reads `privacy_policy_android.html` and `copyright_android.html` directly. Only these last two entries change in the English menu overlay. It retains the MessagePack license from the verified Android file.
- `tools/game_links.py` and `tools/english_menu_pages.py` render the Windows reader locally. `tools/local_purchase_notices.py` supplies the same sales and payment text for the HTML routes. No live archive, remote image or query string is needed during play.
- Current instructions follow the launcher, account storage, shop and free gem settings in this project. The connected Help articles in `tools/local_help.py` explain saves, cards and quests. News comes from server authors, whose messages are preserved as written.
- Run `python -B -m unittest discover -s tests -p test_game_documents.py` with the supplied APK and desktop dependencies. The checks cover English routes, Japanese fallback, both Android pages, license preservation, purchase HTML, Help revisions and the unchanged offline guide binary.
