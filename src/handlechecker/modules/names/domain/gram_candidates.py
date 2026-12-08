"""GRAM (Toncoin rebrand) uchun tanlangan Telegram username nomzodlari."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import cast

from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

GRAM_CANDIDATES_PATH = DEFAULT_DATA_DIR / "processed" / "gram_username_candidates.jsonl"
GRAM_PRIORITY_PATH = DEFAULT_DATA_DIR / "processed" / "gram_username_candidates_priority.jsonl"
GRAM_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "gram_candidates.stats.json"
GRAM_FREE_TOP_PATH = DEFAULT_DATA_DIR / "processed" / "gram_mtproto_free_top50.txt"

_PRIORITY_SUFFIXES = (
    "uz",
    "uzbek",
    "2026",
    "june",
    "news",
    "hub",
    "chat",
    "channel",
    "community",
    "daily",
    "alerts",
    "trade",
    "club",
    "defi",
    "stake",
    "wallet",
    "pay",
    "airdrop",
    "holders",
    "traders",
    "whales",
    "builders",
    "creators",
    "official",
    "update",
    "signals",
    "alpha",
    "global",
    "local",
    "cis",
    "asia",
)
_UNDERSCORE_BASES = (
    "gramrebrand",
    "ton2gram",
    "prevtoncoin",
    "mtonga",
    "gramcoin",
    "gramtransition",
    "welcometogram",
)

_USERNAME_RE = re.compile(r"^[a-z][a-z0-9_]{3,30}[a-z0-9]$")

# Qisqa ommaboplar ko'pincha USERNAME_INVALID — uzunroq kombinatsiyalar ko'proq bo'sh
_EXPAND_SUFFIXES = (
    "uz",
    "uzbek",
    "2026",
    "june",
    "june15",
    "1506",
    "channel",
    "news",
    "hub",
    "chat",
    "trade",
    "swap",
    "market",
    "price",
    "chart",
    "daily",
    "live",
    "alert",
    "alerts",
    "signals",
    "alpha",
    "update",
    "today",
    "now",
    "community",
    "holders",
    "traders",
    "whales",
    "stakers",
    "builders",
    "creators",
    "devs",
    "degens",
    "farmers",
    "club",
    "army",
    "crew",
    "world",
    "verse",
    "pad",
    "dao",
    "defi",
    "stake",
    "staking",
    "earn",
    "yield",
    "drop",
    "airdrop",
    "wallet",
    "pay",
    "cash",
    "gift",
    "stars",
    "mini",
    "game",
    "shop",
    "store",
    "fund",
    "labs",
    "capital",
    "finance",
    "invest",
    "ventures",
    "global",
    "central",
    "local",
    "asia",
    "cis",
    "mena",
    "europe",
    "official",
    "pro",
    "plus",
    "vip",
)
_EXPAND_STEMS = (
    "gramrebrand",
    "tonrebrand",
    "ton2gram",
    "tongram",
    "tonasgram",
    "prevton",
    "prevtoncoin",
    "fromtoncoin",
    "gramprevton",
    "mtonga",
    "gramtonga",
    "maketongreat",
    "gramtransition",
    "switchtogram",
    "welcometogram",
    "gramwhitepaper",
    "gramopennetwork",
    "telegramgram",
    "durovgram",
    "gram2018",
    "nativegramcoin",
    "gramnativecoin",
    "thegramtoken",
    "getgramcoin",
    "buygramcoin",
    "usegramcoin",
    "joingramcoin",
    "mygramwallet",
    "ourgramcoin",
    "realgramcoin",
    "truegramcoin",
    "newgramcoin",
    "oldgramcoin",
    "hotgramcoin",
    "topgramcoin",
    "bestgramcoin",
    "gramcoinnews",
    "gramcoinhub",
    "gramcoinchat",
    "gramcointrade",
    "gramcoinprice",
    "gramcoinchart",
    "gramcoinswap",
    "gramcoinmarket",
    "gramcoinwallet",
    "gramcoinpay",
    "gramcoindefi",
    "gramcoinstake",
    "gramcoindao",
    "gramcoinpad",
    "gramcoinverse",
    "gramcoinworld",
    "gramcoinclub",
    "gramcoinarmy",
    "gramcoincrew",
    "gramcoinfund",
    "gramcoinlabs",
    "gramcoincapital",
    "gramcoinfinance",
    "gramcoininvest",
    "gramcoinventures",
    "gramcoinholders",
    "gramcointraders",
    "gramcoinwhales",
    "gramcoindegens",
    "gramcoinbuilders",
    "gramcoincreators",
    "gramcoindevs",
    "gramcoincommunity",
    "gramcoinofficial",
    "gramcoinupdate",
    "gramcoinalerts",
    "gramcoinsignals",
    "gramcoinalpha",
    "gramcoindaily",
    "gramcoinlive",
    "gramcoinuz",
    "gramcoinuzbek",
    "gramcoin2026",
    "gramcoinjune",
    "gramcoinchannel",
    "toncoinasgram",
    "toncoinisgram",
    "tonbecomesgram",
    "tonturnsgram",
    "gramnotton",
    "blockchainton",
    "blockchaingram",
    "opennetworkgram",
    "gramopennet",
    "gramlayer",
    "grambridge",
    "gramscaling",
    "gramfees",
    "gramzerofee",
    "gramfast",
    "gramspeed",
    "gramcatchain",
    "gramvalidator",
    "gramvalidators",
    "gramstakingpool",
    "gramliquiditypool",
    "gramyieldfarm",
    "gramairdropnews",
    "gramairdropalert",
    "gramlistingnews",
    "gramlistingalert",
    "gramexchangelist",
    "grambinance",
    "grambybit",
    "gramokx",
    "gramgate",
    "gramkucoin",
    "grammexc",
    "grambitget",
    "gramhuobi",
    "gramcoinbase",
    "gramkraken",
    "gramcex",
    "gramdexswap",
)
_UZ_CITIES = (
    "tashkent",
    "samarkand",
    "bukhara",
    "andijan",
    "namangan",
    "fergana",
    "nukus",
    "qarshi",
    "termez",
    "urgench",
    "jizzakh",
    "navoi",
    "gulistan",
    "kokand",
    "margilan",
    "fergana",
    "nukus",
    "xorazm",
    "qashqadaryo",
    "surxondaryo",
    "sirdaryo",
    "karakalpak",
)
_GRAM_CITY_SUFFIX = (
    "news",
    "hub",
    "chat",
    "trade",
    "club",
    "community",
    "channel",
    "daily",
    "alerts",
)
_LONG_MANUAL: tuple[tuple[str, str, str], ...] = (
    ("gramprevtoncoin", "rebrand", "prev. Toncoin uzun"),
    ("toncoinprevgram", "rebrand", ""),
    ("gramfromtoncoin", "rebrand", ""),
    ("fromtoncointogram", "rebrand", ""),
    ("toncointogramcoin", "rebrand", ""),
    ("gramrebrand2026", "launch", ""),
    ("gramrebrandjune", "launch", ""),
    ("gramrebrandnews", "rebrand", ""),
    ("gramrebrandhub", "rebrand", ""),
    ("gramrebrandchat", "rebrand", ""),
    ("gramrebranddaily", "rebrand", ""),
    ("mtonganews", "rebrand", "MTONGA"),
    ("mtongahub", "rebrand", ""),
    ("mtongachat", "rebrand", ""),
    ("mtongacommunity", "rebrand", ""),
    ("mtongachannel", "rebrand", ""),
    ("mtongadaily", "rebrand", ""),
    ("mtongaalerts", "rebrand", ""),
    ("maketongreatagain", "rebrand", "to'liq MTONGA"),
    ("maketongreatnews", "rebrand", ""),
    ("maketongreatdaily", "rebrand", ""),
    ("step4of7gram", "launch", "Durov 7 qadam"),
    ("gramstep4of7", "launch", ""),
    ("durovgramrebrand", "rebrand", ""),
    ("telegramgramcoin", "rebrand", ""),
    ("gramtelegramcoin", "rebrand", ""),
    ("gramtelegramnews", "telegram", ""),
    ("gramtelegramhub", "telegram", ""),
    ("gramtelegramchat", "telegram", ""),
    ("gramminapps", "telegram", "Mini Apps"),
    ("gramminiapps", "telegram", ""),
    ("gramstarsnews", "telegram", ""),
    ("gramstarsdrop", "telegram", ""),
    ("gramgiftsnews", "telegram", ""),
    ("grampremiumnews", "telegram", ""),
    ("gramcreatorshub", "telegram", ""),
    ("gramcreatorsclub", "telegram", ""),
    ("gramchannelnews", "community", ""),
    ("gramchannelhub", "community", ""),
    ("gramchannelchat", "community", ""),
    ("gramholdersclub", "ecosystem", ""),
    ("gramholderschat", "ecosystem", ""),
    ("graminvestorsclub", "ecosystem", ""),
    ("gramtradersclub", "ecosystem", ""),
    ("gramwhalesclub", "ecosystem", ""),
    ("gramdegensclub", "ecosystem", ""),
    ("grambuildershub", "ecosystem", ""),
    ("gramdevelopershub", "ecosystem", ""),
    ("gramdevcommunity", "ecosystem", ""),
    ("gramuznews", "local", ""),
    ("gramuzhub", "local", ""),
    ("gramuzchat", "local", ""),
    ("gramuzdaily", "local", ""),
    ("gramuzchannel", "local", ""),
    ("gramuzcommunity", "local", ""),
    ("gramuzbeknews", "local", ""),
    ("gramuzbekhub", "local", ""),
    ("gramtashkentnews", "local", ""),
    ("gramtashkenthub", "local", ""),
    ("gramsamarkandnews", "local", ""),
    ("grambukharianews", "local", ""),
    ("gramfergananews", "local", ""),
    ("gramandijannews", "local", ""),
    ("gramnamangannews", "local", ""),
    ("gramnukusnews", "local", ""),
    ("gramcentralasianews", "local", ""),
    ("gramcentralasiahub", "local", ""),
    ("gramcentralasiachat", "local", ""),
    ("gramcisnews", "local", ""),
    ("gramciscommunity", "local", ""),
    ("gramasianews", "local", ""),
    ("gramglobalnews", "community", ""),
    ("gramglobalhub", "community", ""),
    ("gramglobalchat", "community", ""),
    ("gramworldnews", "community", ""),
    ("gramworldhub", "community", ""),
    ("gramdailynews", "community", ""),
    ("gramdailyhub", "community", ""),
    ("gramliveprice", "market", ""),
    ("gramlivechart", "market", ""),
    ("gramlivealerts", "market", ""),
    ("grampricetoday", "market", ""),
    ("grampricealert", "market", ""),
    ("grampricealerts", "market", ""),
    ("gramchartdaily", "market", ""),
    ("grammarketnews", "market", ""),
    ("grammarketwatch", "market", ""),
    ("gramtradenews", "market", ""),
    ("gramtradehub", "market", ""),
    ("gramtradechat", "market", ""),
    ("gramtradealerts", "market", ""),
    ("gramswapnews", "market", ""),
    ("gramswaphub", "market", ""),
    ("gramdefinews", "defi", ""),
    ("gramdefihub", "defi", ""),
    ("gramdefichat", "defi", ""),
    ("gramstakenews", "defi", ""),
    ("gramstakehub", "defi", ""),
    ("gramyieldnews", "defi", ""),
    ("gramairdropnews", "defi", ""),
    ("gramairdroplist", "defi", ""),
    ("gramairdropalert", "defi", ""),
    ("gramwalletnews", "wallet", ""),
    ("gramwallethub", "wallet", ""),
    ("gramwalletguide", "wallet", ""),
    ("grampaynews", "wallet", ""),
    ("gramcashnews", "wallet", ""),
    ("gramkeepernews", "wallet", ""),
    ("gramkeeperguide", "wallet", ""),
    ("gramcoinkeeper", "wallet", ""),
    ("gramcoinwalletnews", "wallet", ""),
    ("gramcoinpaynews", "wallet", ""),
    ("gramcoinstakenews", "defi", ""),
    ("gramcoindefinews", "defi", ""),
    ("gramcoinairdrop", "defi", ""),
    ("gramcoinairdrops", "defi", ""),
    ("gramcoinlisting", "market", ""),
    ("gramcoinlistings", "market", ""),
    ("gramcoinexchanges", "market", ""),
    ("gramcoinbinance", "market", ""),
    ("gramcoinbybit", "market", ""),
    ("gramcoinokx", "market", ""),
    ("gramcoinmexc", "market", ""),
    ("gramcoinhuobi", "market", ""),
    ("gramcoingate", "market", ""),
    ("gramcoinbitget", "market", ""),
    ("gramcoincoinbase", "market", ""),
    ("gramcoinkraken", "market", ""),
    ("gramcoincex", "market", ""),
    ("gramcoindex", "market", ""),
    ("gramcoindextoken", "market", ""),
    ("gramcoinlayer", "ecosystem", ""),
    ("gramcoinbridge", "ecosystem", ""),
    ("gramcoinscaling", "ecosystem", ""),
    ("gramcoincatchain", "ecosystem", ""),
    ("gramcoinzerofee", "ecosystem", ""),
    ("gramcoinfast", "ecosystem", ""),
    ("gramcoinspeed", "ecosystem", ""),
    ("gramcoinvalidator", "defi", ""),
    ("gramcoinvalidators", "defi", ""),
    ("gramcoinstakingpool", "defi", ""),
    ("gramcoinliquidity", "defi", ""),
    ("gramcoinyieldfarm", "defi", ""),
    ("gramcoinfarmers", "defi", ""),
    ("gramcoindegens", "social", ""),
    ("gramcoinmoon", "social", ""),
    ("gramcoinrocket", "social", ""),
    ("gramcoinbull", "social", ""),
    ("gramcoinbear", "social", ""),
    ("gramcoinpump", "social", ""),
    ("gramcoinhodl", "social", ""),
    ("gramcoinape", "social", ""),
    ("gramcoinfomo", "social", ""),
    ("gramcoinrekt", "social", ""),
    ("gramcoinwagmi", "social", ""),
    ("gramcoinlfg", "social", ""),
    ("gramcoingm", "social", ""),
    ("gramcoinalpha", "social", ""),
    ("gramcoinbeta", "social", ""),
    ("gramcoinsignals", "social", ""),
    ("gramcoincalls", "social", ""),
    ("gramcoincall", "social", ""),
    ("gramcoinpicks", "social", ""),
    ("gramcoinpick", "social", ""),
    ("gramcoingems", "social", ""),
    ("gramcoingem", "social", ""),
    ("gramcoinshill", "social", ""),
    ("gramcoinshills", "social", ""),
    ("gramcoinmeme", "social", ""),
    ("gramcoinmemes", "social", ""),
    ("gramcoinfun", "social", ""),
    ("gramcoinjokes", "social", ""),
    ("gramcoinhumor", "social", ""),
    ("gramcoinfacts", "social", ""),
    ("gramcoinlearn", "social", ""),
    ("gramcoinedu", "social", ""),
    ("gramcoineducation", "social", ""),
    ("gramcoinacademy", "social", ""),
    ("gramcoincourse", "social", ""),
    ("gramcoincourses", "social", ""),
    ("gramcoinguide", "social", ""),
    ("gramcoinhowto", "social", ""),
    ("gramcoinfaq", "social", ""),
    ("gramcoinwiki", "social", ""),
    ("gramcoinblog", "social", ""),
    ("gramcoinblogs", "social", ""),
    ("gramcoinpodcast", "social", ""),
    ("gramcoinradio", "social", ""),
    ("gramcoinshow", "social", ""),
    ("gramcointv", "social", ""),
    ("gramcoinvideo", "social", ""),
    ("gramcoinvideos", "social", ""),
    ("gramcoinclips", "social", ""),
    ("gramcoinshorts", "social", ""),
    ("gramcoinreels", "social", ""),
    ("gramcoinstories", "social", ""),
    ("gramcoinstatus", "social", ""),
    ("gramcoinquote", "social", ""),
    ("gramcoinquotes", "social", ""),
    ("gramcoinwisdom", "social", ""),
    ("gramcointhoughts", "social", ""),
    ("gramcoinideas", "social", ""),
    ("gramcointips", "social", ""),
    ("gramcointricks", "social", ""),
    ("gramcoinhacks", "social", ""),
    ("gramcoinsecrets", "social", ""),
    ("gramcoininsider", "social", ""),
    ("gramcoininsiders", "social", ""),
    ("gramcoinleaks", "social", ""),
    ("gramcoinrumors", "social", ""),
    ("gramcoinrumours", "social", ""),
    ("gramcoingossip", "social", ""),
    ("gramcoinscandal", "social", ""),
    ("gramcoinscandals", "social", ""),
    ("gramcoindrama", "social", ""),
    ("gramcoincontroversy", "social", ""),
)


@dataclass(frozen=True, slots=True)
class GramEntry:
    username: str
    category: str
    priority: int  # 1 = eng qimmatli
    note: str = ""


# Toncoin → GRAM (15 iyun 2026). TON = blockchain, GRAM = native token.
GRAM_ENTRIES: tuple[GramEntry, ...] = (
    # —— Asosiy brend ——
    GramEntry("grams", "core", 1, "qisqa, esda qoladigan"),
    GramEntry("gramcoin", "core", 1),
    GramEntry("gramtoken", "core", 1),
    GramEntry("gramcrypto", "core", 1),
    GramEntry("gramchain", "core", 1),
    GramEntry("gramwallet", "core", 1),
    GramEntry("gramnetwork", "core", 1),
    GramEntry("gramnative", "core", 1),
    GramEntry("gramcurrency", "core", 2),
    GramEntry("gramonchain", "core", 2),
    GramEntry("gramprotocol", "core", 2),
    GramEntry("gramclassic", "core", 2, "2018 whitepaper nomi"),
    GramEntry("gramoriginal", "core", 2),
    GramEntry("nativegram", "core", 1),
    GramEntry("thegramcoin", "core", 2),
    # —— TON → GRAM o'tish ——
    GramEntry("tongram", "rebrand", 1, "TON + GRAM"),
    GramEntry("ton2gram", "rebrand", 1),
    GramEntry("tonisgram", "rebrand", 1),
    GramEntry("fromtoncoin", "rebrand", 2),
    GramEntry("prevtoncoin", "rebrand", 2, "Gram (prev. Toncoin)"),
    GramEntry("gramrebrand", "rebrand", 2),
    GramEntry("tonrebrand", "rebrand", 2),
    GramEntry("tonasgram", "rebrand", 2),
    GramEntry("gramprevton", "rebrand", 3),
    GramEntry("mtonga", "rebrand", 1, "Make TON Great Again"),
    GramEntry("gramtonga", "rebrand", 2),
    GramEntry("gramroadmap", "rebrand", 2),
    # —— Savdo / bozor ——
    GramEntry("gramswap", "market", 1),
    GramEntry("gramtrade", "market", 1),
    GramEntry("grammarket", "market", 1),
    GramEntry("gramprice", "market", 1),
    GramEntry("gramchart", "market", 1),
    GramEntry("gramcharts", "market", 2),
    GramEntry("gramstats", "market", 2),
    GramEntry("gramindex", "market", 2),
    GramEntry("grambuy", "market", 2),
    GramEntry("gramsell", "market", 2),
    GramEntry("gramhodl", "market", 2),
    GramEntry("gramdex", "market", 1),
    GramEntry("gramexchange", "market", 2),
    GramEntry("gramlisting", "market", 2, "birjaga chiqish"),
    GramEntry("gramcap", "market", 2, "market cap"),
    # —— Yangiliklar / hamjamiyat ——
    GramEntry("gramnews", "community", 1),
    GramEntry("gramhub", "community", 1),
    GramEntry("gramchat", "community", 1),
    GramEntry("grampost", "community", 2),
    GramEntry("gramfeed", "community", 2),
    GramEntry("gramdaily", "community", 2),
    GramEntry("grampulse", "community", 2),
    GramEntry("gramalert", "community", 2),
    GramEntry("gramwatch", "community", 2),
    GramEntry("grambuzz", "community", 3),
    GramEntry("grammedia", "community", 2),
    GramEntry("grampress", "community", 2),
    GramEntry("gramtimes", "community", 2),
    GramEntry("gramcentral", "community", 2),
    GramEntry("gramcommunity", "community", 2),
    GramEntry("gramchannel", "community", 2),
    GramEntry("gramchannels", "community", 3),
    # —— Hamyon / to'lov / ilovalar ——
    GramEntry("gramapp", "wallet", 1),
    GramEntry("grambot", "wallet", 1),
    GramEntry("gramapi", "wallet", 2),
    GramEntry("grampay", "wallet", 1),
    GramEntry("gramcash", "wallet", 2),
    GramEntry("gramsend", "wallet", 2),
    GramEntry("gramstore", "wallet", 2),
    GramEntry("gramshop", "wallet", 2),
    GramEntry("grammini", "wallet", 2, "Mini Apps"),
    GramEntry("gramlive", "wallet", 2),
    GramEntry("gramkeeper", "wallet", 2, "tonkeeper uslubi"),
    GramEntry("gramplus", "wallet", 2),
    GramEntry("grampro", "wallet", 2),
    # —— DeFi / staking ——
    GramEntry("gramdao", "defi", 1),
    GramEntry("gramdefi", "defi", 1),
    GramEntry("gramstake", "defi", 1),
    GramEntry("gramstaking", "defi", 2),
    GramEntry("gramearn", "defi", 2),
    GramEntry("gramyield", "defi", 2),
    GramEntry("gramvalidator", "defi", 2),
    GramEntry("gramnodes", "defi", 2),
    GramEntry("gramliquidity", "defi", 3),
    GramEntry("gramairdrop", "defi", 2),
    GramEntry("gramdrop", "defi", 2),
    # —— Launch / 2026 ——
    GramEntry("gram2026", "launch", 1, "rebrand sanasi"),
    GramEntry("gramjune", "launch", 2),
    GramEntry("gramlaunch", "launch", 2),
    GramEntry("gramupdate", "launch", 2),
    GramEntry("gramstep4", "launch", 2, "MTONGA 4-qadam"),
    # —— O'zbekiston / mahalliy ——
    GramEntry("gramuz", "local", 1),
    GramEntry("gramuzbek", "local", 2),
    GramEntry("gramnewsuz", "local", 2),
    GramEntry("gramtashkent", "local", 2),
    GramEntry("gramcentralasia", "local", 3),
    # —— Invest / ekotizim ——
    GramEntry("gramfund", "ecosystem", 2),
    GramEntry("gramlabs", "ecosystem", 2),
    GramEntry("gramcapital", "ecosystem", 2),
    GramEntry("gramfinance", "ecosystem", 2),
    GramEntry("gramventures", "ecosystem", 2),
    GramEntry("graminvest", "ecosystem", 2),
    GramEntry("gramholders", "ecosystem", 2),
    GramEntry("gramecosystem", "ecosystem", 2),
    GramEntry("gramverse", "ecosystem", 2),
    GramEntry("grampad", "ecosystem", 2, "launchpad"),
    # —— Ijtimoiy / brend ——
    GramEntry("gramarmy", "social", 2),
    GramEntry("gramcrew", "social", 3),
    GramEntry("gramfam", "social", 3),
    GramEntry("joingram", "social", 2),
    GramEntry("usegram", "social", 2),
    GramEntry("gramworld", "social", 2),
    GramEntry("gramclub", "social", 2),
    GramEntry("gramvip", "social", 3),
    # —— Telegram integratsiya ——
    GramEntry("gramstars", "telegram", 2, "Stars / Gifts"),
    GramEntry("gramgift", "telegram", 2),
    GramEntry("grampremium", "telegram", 3),
    GramEntry("gramcreator", "telegram", 2),
    GramEntry("gramgame", "telegram", 2),
    GramEntry("grammoon", "telegram", 3),
    GramEntry("gramrocket", "telegram", 3),
)


def _generate_expanded_entries() -> list[GramEntry]:
    out: list[GramEntry] = []
    seen: set[str] = set()

    def add(username: str, category: str, priority: int = 3, note: str = "") -> None:
        if username in seen or not validate_username(username):
            return
        seen.add(username)
        out.append(GramEntry(username, category, priority, note))

    for stem, suffix in product(_EXPAND_STEMS, _EXPAND_SUFFIXES):
        add(f"{stem}{suffix}", "generated", 3)

    for stem in _EXPAND_STEMS:
        add(stem, "generated", 2)

    for city in _UZ_CITIES:
        add(f"gram{city}", "local", 3)
        add(f"gram{city}news", "local", 3)
        for suf in _GRAM_CITY_SUFFIX:
            add(f"gram{city}{suf}", "local", 4)

    for username, category, note in _LONG_MANUAL:
        add(username, category, 2, note)

    # underscore variantlar (ba'zi bo'sh bo'lishi mumkin)
    for base in ("gramcoin", "gramrebrand", "ton2gram", "mtonga", "prevtoncoin"):
        add(f"{base}_uz", "generated", 4)
        add(f"{base}_2026", "generated", 4)
        add(f"{base}_news", "generated", 4)
        add(f"{base}_hub", "generated", 4)
        add(f"{base}_chat", "generated", 4)

    return out


def all_gram_entries() -> list[GramEntry]:
    merged: dict[str, GramEntry] = {}
    for entry in (*GRAM_ENTRIES, *_generate_expanded_entries()):
        if entry.username not in merged or entry.priority < merged[entry.username].priority:
            merged[entry.username] = entry
    return list(merged.values())


def build_gram_priority_candidates(
    *,
    dest: Path | None = None,
    stats_path: Path | None = None,
) -> dict[str, object]:
    """~4k ustuvor nomzod — to'liq 9k o'rniga tezroq tekshirish."""
    dest = dest or GRAM_PRIORITY_PATH
    stats_path = stats_path or DEFAULT_DATA_DIR / "processed" / "gram_priority.stats.json"
    dest.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    rows: list[dict[str, object]] = []

    def add(username: str, category: str, priority: int = 2, note: str = "") -> None:
        if username in seen or not validate_username(username):
            return
        seen.add(username)
        rows.append(
            {
                "username": username,
                "category": category,
                "priority": priority,
                "note": note,
                "source": "gram-rebrand",
            }
        )

    for username, category, note in _LONG_MANUAL:
        add(username, category, 1, note)
    for entry in GRAM_ENTRIES:
        add(entry.username, entry.category, entry.priority, entry.note)
    for city in _UZ_CITIES:
        for suf in (
            "",
            "news",
            "hub",
            "chat",
            "channel",
            "community",
            "daily",
            "alerts",
            "trade",
            "club",
        ):
            add(f"gram{city}{suf}", "local", 2)
    for stem in _EXPAND_STEMS:
        add(stem, "generated", 2)
        for suf in _PRIORITY_SUFFIXES:
            add(f"{stem}{suf}", "generated", 3)
    for base in _UNDERSCORE_BASES:
        for suf in ("uz", "2026", "news", "hub", "chat", "channel", "daily", "community"):
            add(f"{base}_{suf}", "generated", 3)

    rows.sort(
        key=lambda r: (
            int(cast(int, r["priority"])),
            len(str(r["username"])),
            str(r["username"]),
        )
    )
    with dest.open("w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    stats: dict[str, object] = {
        "username_candidates": len(rows),
        "dest": str(dest),
        "source": "gram-rebrand-priority",
    }
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats


def export_free_top50(
    *,
    free_path: Path | None = None,
    dest: Path | None = None,
) -> list[str]:
    """MTProto free ro'yxatidan eng sifatli 50 tasini tanlaydi."""
    free_path = free_path or DEFAULT_DATA_DIR / "processed" / "gram_mtproto_free.jsonl"
    dest = dest or GRAM_FREE_TOP_PATH
    if not free_path.exists():
        return []

    rows = [
        json.loads(line)
        for line in free_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    # Qisqa ommaboplar va meme-klonlardan qochish
    skip_sub = (
        "shill",
        "rekt",
        "wagmi",
        "fomo",
        "jokes",
        "humor",
        "drama",
        "gossip",
        "scandal",
        "leaks",
    )
    scored: list[tuple[float, str]] = []
    for r in rows:
        u = r["username"]
        if any(s in u for s in skip_sub):
            continue
        pri = int(r.get("priority") or 5)
        cat = str(r.get("category") or "")
        cat_bonus = {
            "rebrand": 0,
            "local": 1,
            "launch": 1,
            "telegram": 2,
            "market": 2,
            "defi": 3,
            "community": 3,
            "wallet": 3,
            "ecosystem": 4,
        }.get(cat, 5)
        length_penalty = max(0, len(u) - 18) * 0.3
        score = pri * 10 + cat_bonus + length_penalty
        scored.append((score, u))

    scored.sort(key=lambda x: (x[0], len(x[1]), x[1]))
    top = [u for _, u in scored[:50]]
    dest.write_text("\n".join(top) + "\n", encoding="utf-8")
    return top


def validate_username(username: str) -> bool:
    return bool(_USERNAME_RE.match(username))


def build_gram_candidates(
    *,
    dest: Path | None = None,
    stats_path: Path | None = None,
) -> dict[str, object]:
    dest = dest or GRAM_CANDIDATES_PATH
    stats_path = stats_path or GRAM_STATS_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    rows: list[dict[str, object]] = []
    invalid: list[str] = []
    by_category: dict[str, int] = {}

    for entry in sorted(all_gram_entries(), key=lambda e: (e.priority, e.username)):
        if not validate_username(entry.username):
            invalid.append(entry.username)
            continue
        if entry.username in seen:
            continue
        seen.add(entry.username)
        by_category[entry.category] = by_category.get(entry.category, 0) + 1
        rows.append(
            {
                "username": entry.username,
                "category": entry.category,
                "priority": entry.priority,
                "note": entry.note,
                "source": "gram-rebrand",
            }
        )

    with dest.open("w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    stats: dict[str, object] = {
        "username_candidates": len(rows),
        "categories": by_category,
        "priority_1_count": sum(1 for r in rows if r["priority"] == 1),
        "invalid_skipped": invalid,
        "dest": str(dest),
        "source": "gram-rebrand",
    }
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
