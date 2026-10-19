"""Economy constants in one place, so balance changes do not touch game logic.

Balance target (economy v2, see docs/ECONOMY.md and scripts/economy_sim.py): a player who plays
1.5 hours a day (~33 matches) reaches a line of six 70+ cards at +2/+3 right at the end of the
14-day event. Coins are always slightly short; card XP sets the pace of upgrades.
"""

from __future__ import annotations

STARTING_COINS = 300
# The first win of a new player: a known bonus once (shown after the promo card and the match).
# Only for a match with a rating (not a friendly, not a boss fight), for players who joined after
# the bonus appeared or whose very first win this is.
FIRST_WIN_REWARD: tuple[tuple[str, object], ...] = (("coins", 500), ("pack", "pick72"))
FIRST_WIN_SINCE = "2026-10-14T17:00:00+00:00"

# Tutorial: 5 steps, each one a real action; the reward of a step is claimed once it is done.
# (code, reward kind, value). Offered to players who joined after TUTORIAL_SINCE or have played
# fewer than TUTORIAL_MAX_MATCHES matches; anyone can skip it.
TUTORIAL_STEPS: tuple[tuple[str, str, object], ...] = (
    ("match", "coins", 100),
    ("gift", "coins", 100),
    ("lineup", "coins", 150),
    ("sbc", "coins", 150),
    ("upgrade", "pack", "pick74"),
)
TUTORIAL_SINCE = "2026-10-14T17:00:00+00:00"
TUTORIAL_MAX_MATCHES = 10
STARTER_MAX_OVR = 67  # starter line: one card per position, base OVR <= this value

# Match rewards (coins)
COINS_WIN = 28
COINS_OT_LOSS = 18
COINS_LOSS = 15
COINS_PER_GOAL = 2
COINS_GOALS_CAP = 3
FRIENDLY_MULTIPLIER = 0.5

# Daily bonus: the first N rewarded matches of a day give x2 coins and x2 card XP.
# The day starts at midnight Moscow time. There is no hard daily cap on rewards.
DAILY_BONUS_MATCHES = 15
DAILY_BONUS_MULTIPLIER = 2
DAILY_RESET_UTC_OFFSET_HOURS = 3

# Card XP: every card in the line gets XP for a rewarded match.
XP_PER_MATCH = 1
XP_PER_WIN = 1

# Event "First Line: NHL vs KHL" points per match
EVENT_POINTS_WIN = 10
EVENT_POINTS_OT_LOSS = 5
EVENT_POINTS_LOSS = 3

# Rating
ELO_K = 32
START_RATING = 1000

# Matchmaking: pairs by hidden rating. Allowed gap = base + per second of waiting (the longer of
# the two waits); newcomers meet newcomers first. A bot of the player's strength comes after
# BOT_AFTER_SECONDS (20–32 s) if nobody fits.
MM_BASE_WINDOW = 100
MM_WINDOW_PER_SECOND = 15
MM_NEWBIE_MATCHES = 20
MM_TIER_RELAX_SECONDS = 45

# Cards are never random: a «pack» is a right to choose cards yourself (the payment provider
# allows no chance mechanics). type -> (title, picks, collection, max base OVR or None)
PICKS: dict[str, tuple[str, int, str, int | None]] = {
    "single": ("Карта на выбор · до 69", 1, "default", 69),
    "standard": ("3 карты на выбор · до 70", 3, "default", 70),
    "pick72": ("Карта на выбор · до 72", 1, "default", 72),
    "pick73": ("Карта на выбор · до 73", 1, "default", 73),
    "pick74": ("Карта на выбор · до 74", 1, "default", 74),
    "pick75": ("Карта на выбор · до 75", 1, "default", 75),
    "bye5": ("Bye Bye Pack · 5 карт до 74", 5, "default", 74),
    "totw2": ("Team of the Week · Week 02 на выбор", 1, "totw", None),
    "totw3": ("Team of the Week · Week 03 на выбор", 1, "totw", None),
}
# choices limited to the cards whose template id ends with this (one TOTW week of the collection)
PICK_ID_SUFFIX = {"totw2": "_W02", "totw3": "_W03"}
# Cards taken out of choices and rewards (kept in the catalog for players who already have them):
# McDavid was TOTW in Week 01, Week 03 has Reinhart instead.
RETIRED_TEMPLATES = frozenset({"totw:NHL_EDMONTON_MCDAVID_W03"})
# Coin promo in the shop: one card of a TOTW week to choose, at most `limit` per player.
TOTW_PROMO = {
    "kind": "totw3",
    "week": "03",
    "week_ru": "третьей недели",
    "price": 5_000,
    "limit": 2,
    "sale": ("2026-10-18T21:00:00+00:00", "2026-10-25T21:00:00+00:00"),  # 19.10 – 25.10 MSK
}
# coin shop: type -> price
# Prices of 12.10 (real players play ~3-10 matches a day, not 33): a choice up to 75 is ~4 days of
# 10 matches, a TOTW promo card ~5 days. See docs/ECONOMY.md «Prices of 12.10».
SHOP_PRICES = {"single": 250, "standard": 600, "pick72": 1200, "pick74": 2500, "pick75": 4000}
STANDARD_PACK_PRICE = SHOP_PRICES["standard"]
SINGLE_PACK_PRICE = SHOP_PRICES["single"]
FREE_PACK_AFTER_MATCHES = 3
# free choices of usual cards: up to the weakest card of the line + 1, but never above this
FREE_PICK_SOFT_CAP = 72

# Card upgrades: index = current level. Both coins and accumulated card XP are required.
UPGRADE_COSTS = (250, 450, 700, 1100, 1600)
UPGRADE_XP = (30, 90, 180, 320, 520)  # card XP in total for +1..+5 (about 2 weeks to +5)
MAX_LEVEL = 5


def quick_sell_price(base_ovr: int, level: int) -> int:
    return max(25, 25 + (base_ovr - 65) * 10) + level * 40


# Daily trophies: each of the first TROPHIES_PER_DAY rewarded wins of the day gives a trophy.
# No chance: the N-th win of the day always gives the same thing. (code, title, kind, value)
TROPHIES_PER_DAY = 6
TROPHY_LADDER: tuple[tuple[str, str, str, object], ...] = (
    ("rare", "Редкий", "coins", 70),
    ("rare", "Редкий", "coins", 80),
    ("super_rare", "Сверхредкий", "pack", "single"),
    ("rare", "Редкий", "coins", 90),
    ("super_rare", "Сверхредкий", "pack", "single"),
    ("epic", "Эпический", "pack", "standard"),
    ("rare", "Редкий", "coins", 100),  # 7th and 8th: FACEOFF+ only
    ("mythic", "Мифический", "card", "first_line"),
)

# Team of the Week: the top players by ranked wins of the past week (Mon 00:00 MSK) get a card.
TOTW_TOP_PLAYERS = 3
TOTW_MIN_WINS = 10

# Prediction Pass: free predictions on real NHL/KHL games (winner incl. OT/shootout).
PREDICTION_CORRECT = 2
PREDICTION_WRONG = -3
PREDICTION_WINDOW_HOURS = 36
# A Prediction Pass season lasts two FACEOFF Pass seasons (56 days). (code, start, end) in UTC.
PREDICTION_SEASONS: tuple[tuple[str, str, str], ...] = (
    ("pp1", "2026-10-03T21:00:00+00:00", "2026-11-28T21:00:00+00:00"),
)
PREDICTION_SEASON_DAYS = 56
# (points needed, reward kind, value). Reached levels are kept even if points drop later.
# ~11 real games a day: at 65 % accuracy a player who predicts most games gets ~150 points.
PASS_LEVELS: tuple[tuple[int, str, object], ...] = (  # a Prediction Pass card every 2 levels
    (20, "coins", 200),
    (40, "card", "prediction_pass"),
    (60, "pack", "single"),
    (80, "card", "prediction_pass"),
    (100, "coins", 400),
    (120, "card", "prediction_pass"),
    (140, "pack", "standard"),
    (160, "card", "prediction_pass"),
    (180, "coins", 500),
    (200, "card", "prediction_pass"),
)


# --- FACEOFF Pass (free track) and FACEOFF Pass+ (track of FACEOFF+ members) ---
# (code, title, start, end) in UTC. Season 1 «Первый лёд»: 05.10 00:00 MSK - 02.11 00:00 MSK.
NHL_PASS_SEASONS: tuple[tuple[str, str, str, str], ...] = (
    ("s1", "Первый лёд", "2026-10-04T21:00:00+00:00", "2026-11-01T21:00:00+00:00"),
)
SEASON_COLLECTION = {"s1": "first_ice"}
# 800 since 12.10 (was 1400): at 10 matches a day FACEOFF Pass+ reaches level 30 in the season,
# the free track ~21; quests give most pass XP, matches the rest
PASS_LEVEL_XP = 800
PASS_MAX_LEVEL = 30
PASS_XP_MATCH = 10
PASS_XP_WIN = 10
PASS_XP_TROPHY = 15
PASS_XP_PREDICTION = 5  # per correct prediction


# FACEOFF Pass+ (comes with FACEOFF+): exclusive cards of the season, only on this track
PASS_PLUS_CARDS = {
    10: "pass_plus:NHL_VANCOUVER_6_BOESER",  # 77
    20: "pass_plus:NHL_DALLAS_24_HINTZ",  # 78
    30: "pass_plus:NHL_TORONTO_91_TAVARES",  # 80, the card of the season
}


PASS_PLUS_PICK_LEVELS = (3, 6, 8, 12, 14, 17, 19, 22, 24, 28)  # a card up to 75, 10 a season
PASS_PLUS_TOTW_LEVELS = (1, 5, 15, 25)  # level 1: a TOTW card right after buying FACEOFF+


def pass_reward(track: str, level: int) -> tuple[str, object]:
    """Reward of a pass level. Pass+ (paid) gives 17 cards a season: 10 cards up to 75,
    TOTW at 1/5/15/25, exclusives 77/78/80 at 10/20/30."""
    if track == "free":
        if level == PASS_MAX_LEVEL:
            return "card", "season"
        if level % 5 == 0:
            return "pack", "standard"
        return "coins", 120
    if level in PASS_PLUS_CARDS:
        return "template", (PASS_PLUS_CARDS[level], 0)
    if level in PASS_PLUS_TOTW_LEVELS:
        return "card", "totw"
    if level in PASS_PLUS_PICK_LEVELS:
        return "pack", "pick75"
    if level % 2 == 0:
        return "lineup_xp", 300
    return "coins", 500


# --- FACEOFF+ subscription (like GTA+): every part of the game a little better -----------------
PLUS_PRICE_RUB = 1000

# Public launch: before it everyone except admins sees a countdown (5 October 00:00 MSK).
LAUNCH_AT = "2026-10-04T21:00:00+00:00"

# --- Trophies (like Brawl Stars): earned by every card of the line separately -----------------
# Only rewarded ranked matches change trophies. The higher a card is, the less a win gives and
# the more a loss takes. (from trophies, win, loss); an OT/shootout loss takes half.
TROPHY_MAX = 1000
TROPHY_BANDS: tuple[tuple[int, int, int], ...] = (
    (0, 10, 0),
    (50, 10, 1),
    (100, 9, 2),
    (200, 9, 3),
    (300, 8, 4),
    (400, 8, 5),
    (500, 7, 6),
    (600, 6, 7),
    (700, 5, 8),
    (800, 4, 9),
    (900, 3, 10),
)
# After every FACEOFF Pass season each card loses 20 % of its trophies, paid out as coins.
TROPHY_RESET_SHARE = 0.2
TROPHY_RESET_COINS_PER_TROPHY = 1


def trophy_band(trophies: int) -> tuple[int, int]:
    """(win gain, loss) for a card with this many trophies."""
    win, loss = TROPHY_BANDS[0][1:]
    for start, band_win, band_loss in TROPHY_BANDS:
        if trophies >= start:
            win, loss = band_win, band_loss
    return win, loss


def trophy_delta(trophies: int, won: bool, overtime: bool = False) -> int:
    win, loss = trophy_band(trophies)
    if won:
        return min(win, TROPHY_MAX - trophies)
    lost = loss // 2 if overtime else loss
    return -min(lost, trophies)


# --- Card trades (several for several, to a Telegram ID) ------------------------------------
# A card can be traded after its owner has played TRADE_MIN_MATCHES matches since getting it;
# the new owner waits again. Card points reset to 0 on a trade, level and XP stay.
TRADE_MIN_MATCHES = 30
TRADE_MAX_CARDS = 5  # per side: e.g. five mid cards for one top card
TRADE_OFFER_HOURS = 24
TRADE_LOCKED_COLLECTIONS = (
    "nhl_make",
    "steampunk_craft",
    "pass_plus",
    "tots",
    "haunted_ice_exclusive",
    "steampunk_exclusive",
    "bashkortostan_exclusive",
    "bashkortostan",
    "promo",
    "creator",
    "newsmaker",
    "career",
    "achievements",
    "allstar",
)  # personal rewards: referral pass, contributors
# Event collections that cannot be traded while their event runs (UTC end; tradable after it).
HALLOWEEN_EVENT_END = "2026-11-01T21:00:00+00:00"  # 02.11 00:00 MSK
TRADE_LOCKED_UNTIL: dict[str, str] = {
    "haunted_ice": HALLOWEEN_EVENT_END,
    "haunted_ice_legend": HALLOWEEN_EVENT_END,
}
# Card rewards from these collections never repeat a card the player already has.
NO_DUPLICATE_COLLECTIONS = ("haunted_ice",)

# --- Referral pass: rewards for friends who joined by your link and played ------------------
# A friend counts after REFERRAL_QUALIFY_MATCHES rewarded ranked matches (friendlies do not
# count, so alt accounts playing each other are not enough); the friend then gets a pack too.
REFERRAL_QUALIFY_MATCHES = 5
REFERRAL_FRIEND_REWARD: tuple[str, object] = ("pack", "standard")
REFERRAL_JOIN_WINDOW_HOURS = 24  # only a fresh account can be attached to an inviter
MCKENNA = "nhl_make:NHL_TORONTO_92_MCKENNA"
MAGGIO = "nhl_make:NHL_NY_ISLANDERS_71_MAGGIO"
AHO = "nhl_make:NHL_CAROLINA_20_AHO"
# Cards for helping develop the bot: Telegram id of the giver -> the card he hands out
# (level 0, once per recipient). Nobody else can obtain these cards.
CONTRIBUTOR_CARD_GIVERS: dict[int, str] = {8621326081: AHO}
# FACEOFF Make cards by EPSTEIN for joining our Telegram channel / chat (once per player).
GEEKIE = "nhl_make:NHL_BOSTON_39_GEEKIE"
MOROZOV = "nhl_make:KHL_SPARTAK_0_MOROZOV"
# kind -> (title, @username or -100id, card). Empty chat = this reward is hidden.
# The bot must be an admin of the channel and a member of the chat to check membership.
SOCIAL_CARDS: dict[str, tuple[str, str, str]] = {
    "channel": ("Канал FACEOFF", "@nexcoreteam", GEEKIE),
    "chat": ("Чат FACEOFF", "@nhl_card", MOROZOV),
}
SOCIAL_PING_DAYS = 5
# --- Community events: the whole chat collects messages, every player of the bot gets each
# reached step (also players who join later, during the grace days). One event at a time.
# `key` prefixes every grant and setting of an event, so steps of two events never collide.
COMMUNITY_GAP_SECONDS = 0  # no cooldown: every message counts, only exact repeats do not
COMMUNITY_EVENTS: tuple[dict, ...] = (
    {
        # Bye Bye Packs: the last packs of the old kind, 07.10 00:00 - 08.10 00:00 MSK
        "key": "community:bye",
        "title": "Bye Bye Packs",
        "start": "2026-10-06T21:00:00+00:00",
        "end": "2026-10-07T21:00:00+00:00",
        "grace": 3,
        "card": None,
        "steps": (
            (2_000, (("coins", 500),)),
            (4_000, (("pack", "pick72"),)),
            (6_000, (("pack", "standard"),)),
            (8_000, (("card", "first_line"), ("coins", 1000))),
            (10_000, (("pack", "bye5"),)),
        ),
    },
    {
        # 100 000 messages in 14 days, 02.11 00:00 - 16.11 00:00 MSK
        "key": "community",
        "title": "Ивент чата",
        "start": "2026-11-01T21:00:00+00:00",
        "end": "2026-11-15T21:00:00+00:00",
        "grace": 7,
        "card": None,  # exclusive card of the last step (set once designed)
        "steps": (
            (10_000, (("coins", 1000),)),
            (25_000, (("pack", "standard"),)),
            (50_000, (("card", "first_line"), ("coins", 1000))),
            (75_000, (("card", "totw"), ("pack", "standard"))),
            (100_000, (("community_card", None), ("coins", 2000), ("plus", 7))),
        ),
    },
)
# «Топ дня»: counted matches per Moscow day (game/dayrace.py). A match counts when the bot pays
# its match reward (rewards.finalize_match `granted`), it is not a friendly one and it lasted at
# least RACE_MIN_MATCH_SECONDS. Ties: the one who reached the number first is higher.
# The top-3 get CHAT_TOP_REWARDS at 00:00 MSK (from RACE_MIN_MATCHES matches). Delivery of the
# leader notices (chat id, cooldowns, quiet hours, on/off) is in config.Settings (RACE_* env).
RACE_TOP_SIZE = 20
RACE_MIN_MATCHES = 3
RACE_MIN_MATCH_SECONDS = 20
RACE_TITLES = {1: "Железный человек", 2: "Марафонец", 3: "Без выходных"}
# The old message-based mechanics stay in the code behind these flags: the daily top by chat
# messages and the community events (Bye Bye Packs style) are off.
CHAT_MESSAGE_TOP = False
CHAT_MESSAGE_EVENTS = False
# Daily top-3 of our chat by messages (Moscow day, only with CHAT_MESSAGE_TOP). A message counts
# if it has 3+ characters (or media) and comes CHAT_TOP_GAP_SECONDS after the previous one.
CHAT_TOP_MIN_MESSAGES = 10
CHAT_TOP_GAP_SECONDS = 15
# place -> rewards (loot kinds)
CHAT_TOP_REWARDS: dict[int, tuple[tuple[str, object], ...]] = {
    1: (("pack", "standard"), ("coins", 300)),
    2: (("pack", "single"), ("coins", 200)),
    3: (("pack", "single"), ("coins", 100)),
}  # reminder to players without both cards: first one to everyone
# (friends, rewards). kinds: coins, pack, card (collection), template ((id, level)), plus (days)
REFERRAL_LEVELS: tuple[tuple[int, tuple[tuple[str, object], ...]], ...] = (
    (1, (("coins", 500),)),
    (2, (("pack", "standard"),)),
    (3, (("card", "first_line"),)),
    (5, (("card", "totw"), ("coins", 1000))),
    (7, (("plus", 7),)),
    (10, (("template", (MCKENNA, 2)),)),
    (13, (("card", "cap_hit"),)),
    (15, (("plus", 30),)),
    (18, (("pack", "cap_hit"),)),
    (21, (("card", "totw"), ("coins", 3000))),
    (25, (("pack", "cap_hit"), ("card", "cap_hit"))),
    (30, (("template", (MAGGIO, 5)), ("plus", 30), ("coins", 5000))),
)

# Paid Cap Hit card: the player chooses one Cap Hit card before paying (no chance involved).
# Payments are not connected yet («Доступно позже»).
CAP_HIT_PACK_PRICE_RUB = 250
CAP_HIT_PACK_SALE = ("2026-10-18T21:00:00+00:00", "2026-11-01T21:00:00+00:00")  # 19.10–02.11 MSK
PLUS_DAYS = 30
PLUS_MONTHLY_COINS = 5000
PLUS_COINS_MULTIPLIER = 1.5  # match coins
PLUS_CARD_XP_MULTIPLIER = 1.5
PLUS_PASS_XP_MULTIPLIER = 1.3
PLUS_DAILY_BONUS_MATCHES = 20  # instead of DAILY_BONUS_MATCHES
PLUS_TROPHIES_PER_DAY = 8  # instead of TROPHIES_PER_DAY
PLUS_SHOP_DISCOUNT = 0.2
PLUS_PREDICTION_SHIELDS_PER_DAY = 1  # first wrong pick of a day costs 0 points
PLUS_DAILY_COINS = 200  # FACEOFF+ bonus in the shop, every day
PLUS_WEEKLY_PICK = "pick74"  # FACEOFF+: every week a card of your choice up to 74


# --- Event «NHL vs KHL»: personal milestones and the side result ---------------------------
# (personal event points, reward kind, value). ~220 points a day at 1.5 hours of play.
EVENT_MILESTONES: tuple[tuple[int, str, object], ...] = (
    (200, "coins", 150),
    (600, "pack", "single"),
    (1200, "coins", 300),
    (2000, "pack", "standard"),
    (3000, "card", "first_line"),
)
EVENT_MIN_POINTS_FOR_SIDE_REWARD = 100
# Cards come one by one: each is its own «Одна карточка» pack (counts toward the 70+ guarantee).
EVENT_WIN_SIDE_CARDS = 10
EVENT_LOSE_SIDE_CARDS = 5
EVENT_WIN_SIDE_REWARD = (("pack", "single"),) * EVENT_WIN_SIDE_CARDS + (("coins", 1000),)
EVENT_LOSE_SIDE_REWARD = (("pack", "single"),) * EVENT_LOSE_SIDE_CARDS + (("coins", 500),)
# Active players (EVENT_ACTIVE_POINTS+ personal points) get a bonus on top of the side reward.
EVENT_ACTIVE_POINTS = 1000
EVENT_WIN_ACTIVE_BONUS = (("card", "first_line"), ("coins", 1000))
EVENT_LOSE_ACTIVE_BONUS = (("pack", "single"), ("coins", 500))
EVENT_TOP_PER_SIDE = 3  # best contributors of each side also get a TOTW card and coins
EVENT_TOP_REWARD = (("card", "totw"), ("coins", 1000))

# --- Quests (like Brawl Stars): random daily and weekly, fixed mega quests per season --------
# (code, title, metric, target, pass XP, coins)
DAILY_QUESTS: tuple[tuple[str, str, str, int, int, int], ...] = (
    ("d_play", "Сыграй {n} матчей", "matches", 5, 120, 40),
    ("d_win", "Одержи {n} победы", "wins", 3, 150, 50),
    ("d_goals", "Забей {n} голов", "goals", 8, 120, 40),
    ("d_shutout", "Выиграй всухую", "shutouts", 1, 200, 60),
    ("d_big", "Выиграй с разницей 3+", "big_wins", 1, 150, 50),
    ("d_ot", "Выиграй в ОТ или по буллитам", "ot_wins", 1, 180, 60),
    ("d_rival", "Победи {n} соперников из другой лиги", "rival_wins", 2, 150, 50),
    ("d_pick", "Сделай {n} прогноза на реальные матчи", "predictions", 3, 100, 30),
    ("d_correct", "Угадай {n} исхода реальных матчей", "correct_predictions", 2, 150, 50),
    ("d_trophy", "Получи {n} трофея дня", "trophies", 3, 120, 40),
    ("d_friendly", "Сыграй товарищеский матч с другом", "friendly_matches", 1, 150, 50),
    ("d_with", "Сыграй {n} матча с {player} в звене", "play_with", 3, 150, 50),
    ("d_scorer", "Забей {n} гола игроком {player}", "goals_by", 2, 180, 60),
)
WEEKLY_QUESTS: tuple[tuple[str, str, str, int, int, int], ...] = (
    ("w_play", "Сыграй {n} матчей", "matches", 40, 500, 150),
    ("w_win", "Одержи {n} побед", "wins", 20, 600, 200),
    ("w_goals", "Забей {n} голов", "goals", 60, 500, 150),
    ("w_shutout", "Выиграй {n} матча всухую", "shutouts", 3, 600, 200),
    ("w_rival", "Победи {n} соперников из другой лиги", "rival_wins", 10, 500, 150),
    ("w_correct", "Угадай {n} исходов реальных матчей", "correct_predictions", 10, 500, 150),
    ("w_upgrade", "Улучши карточки {n} раза", "upgrades", 3, 400, 100),
    ("w_packs", "Возьми {n} карты в магазине", "packs", 3, 400, 100),
    ("w_trophy", "Получи {n} трофеев дня", "trophies", 20, 500, 150),
    ("w_ot", "Выиграй {n} матча в ОТ или по буллитам", "ot_wins", 3, 500, 150),
    ("w_friendly", "Выиграй {n} товарищеских матча", "friendly_wins", 3, 500, 150),
    ("w_with", "Одержи {n} побед с {player} в звене", "wins_with", 10, 600, 200),
    ("w_scorer", "Забей {n} голов игроком {player}", "goals_by", 8, 600, 200),
)
# Metrics bound to one player (a card template the user owns).
PLAYER_QUEST_METRICS = ("play_with", "wins_with", "goals_by")
# Mega quests: the whole FACEOFF Pass season.
# (code, title, metric, target, pass XP, reward kind, value)
MEGA_QUESTS: tuple[tuple[str, str, str, int, int, str, object], ...] = (
    ("m_wins", "Одержи {n} побед за сезон", "wins", 150, 2000, "card", "totw"),
    # predictions are closed: the second mega quest is about overtime and shootout wins
    (
        "m_ot",
        "Выиграй {n} матчей в ОТ или по буллитам за сезон",
        "ot_wins",
        25,
        1500,
        "pack",
        "standard",
    ),
    ("m_goals", "Забей {n} голов за сезон", "goals", 400, 1500, "card", "first_line"),
)
DAILY_QUEST_COUNT = 3
WEEKLY_QUEST_COUNT = 5
PLUS_DAILY_QUEST_COUNT = 4  # FACEOFF+: one more daily quest


# --- Halloween event «Haunted Ice: Туман над ареной» (18.10–02.11) --------------------------------
# The whole server fights one boss per act: every goal deals 1 damage, a win over the boss team 5.
HW_CODE = "haunted_ice_2026"
HW_TITLE = "Haunted Ice: Туман над ареной"
HW_START = "2026-10-18T00:00:00+00:00"  # 18.10 03:00 MSK, right after NHL vs KHL
# (act, name, boss, ends at UTC, boss team OVR)
HW_ACTS: tuple[tuple[int, str, str, str, int], ...] = (
    (1, "Туман", "Призрачный вратарь", "2026-10-23T00:00:00+00:00", 72),
    (2, "Ведьмин лёд", "Ведьмина тройка", "2026-10-28T00:00:00+00:00", 75),
    (3, "Всадник", "Всадник без шлема", HALLOWEEN_EVENT_END, 78),
)
# Final night 31.10 (MSK): the Fog King, double candles, damage leaderboard.
HW_FINAL = ("2026-10-30T21:00:00+00:00", "2026-10-31T21:00:00+00:00")
HW_FINAL_BOSS, HW_FINAL_OVR = "Король Тумана", 80
HW_BOSS_ART = {1: "ghost", 2: "witches", 3: "horseman", 4: "king"}
HW_BOSS_FIGHTS_PER_DAY = 10
HW_HP_PER_PLAYER = 350  # boss HP = this × players active in the 3 days before the act
HW_HP_MIN = 3000
HW_DAMAGE_WIN = 5  # extra damage for beating the boss team
HW_MIN_DAMAGE = 30  # to share the act reward
HW_BOSS_MULT = 2  # candles in boss fights
HW_FINAL_MULT = 2  # candles on the final night
HW_RAGE_MULT = 1.5  # candles after the act boss is down, until the act ends
# single cards for the act: (boss killed, boss escaped); cards come one by one
HW_ACT_CARDS = {1: (3, 1), 2: (5, 2), 3: (8, 4)}
# personal track by candles earned (not spent)
HW_TRACK: tuple[tuple[int, str, object], ...] = (
    (150, "coins", 150),
    (400, "pack", "single"),
    (700, "coins", 300),
    (1000, "card", "haunted_ice"),
    (1400, "coins", 400),
    (1800, "pack", "standard"),
    (2300, "coins", 500),
    (2800, "card", "haunted_ice"),
    (3400, "pack", "standard"),
    (4200, "card", "haunted_ice"),
)
# daily free chest «Кошелёк или жизнь»: a calendar, day N of the event always gives the same
HW_CHEST: tuple[tuple[str, object], ...] = (
    ("coins", 100),
    ("candles", 30),
    ("coins", 120),
    ("pack", "single"),
    ("coins", 150),
    ("candles", 40),
    ("card", "haunted_ice"),  # day 7
    ("coins", 120),
    ("candles", 40),
    ("pack", "single"),
    ("coins", 150),
    ("candles", 50),
    ("coins", 200),
    ("card", "haunted_ice"),  # day 14
    ("pack", "standard"),
)
HW_FINAL_TOP_LEGEND = 10  # Hellebuyck 79
HW_FINAL_TOP_CARD = 100  # places 11–100: a Haunted Ice card
HW_FINAL_WIN_COINS = 300  # everyone who beat the Fog King at least once
HW_LEGEND_TEMPLATE = "haunted_ice_legend:NHL_WINNIPEG_37_HELLEBUYCK"
# Halloween early access, on sale a week before the start: 2 Haunted Ice cards the player chooses,
# an exclusive card (only in this bundle), the Halloween theme and candles. Nothing random.
HW_BUNDLE_PRICE_RUB = 800
HW_BUNDLE_SALE = ("2026-10-10T21:00:00+00:00", HALLOWEEN_EVENT_END)  # 11.10 00:00 MSK – 02.11
HW_BUNDLE_PICKS = 2
HW_BUNDLE_EXCLUSIVE: str | None = (
    "haunted_ice_exclusive:NHL_FLORIDA_63_MARCHAND"  # only in this bundle
)
HW_BUNDLE_CANDLES = 500


# --- «Путь в Зал славы»: career points = every card point ever won (never lost) --------------
# Hidden until the release (06.10 14:30 МСК); points keep counting before it, rewards wait.
CAREER_START = "2026-10-06T11:30:00+00:00"
CAREER_RANKS: tuple[tuple[int, str], ...] = (
    (0, "Дворовый лёд"),
    (2_000, "Юниор"),
    (5_000, "Фарм-клуб"),
    (15_000, "Основа"),
    (30_000, "Капитан"),
    (50_000, "Звезда"),
    (80_000, "Легенда"),
    (100_000, "Зал славы"),
)
# (career points, kind, value): coins | singles (cards one by one) | pack (3-card packs) |
# totw | exclusive (career card template id, untradable)
CAREER_STEPS: tuple[tuple[int, str, object], ...] = (
    (500, "coins", 100),
    (1_000, "singles", 1),
    (1_500, "coins", 150),
    (2_000, "singles", 1),
    (3_000, "coins", 200),
    (4_000, "pack", 1),
    (5_000, "exclusive", "career:KHL_METALLURG_22_ISKHAKOV"),
    (6_000, "coins", 250),
    (7_500, "singles", 2),
    (9_000, "coins", 300),
    (10_000, "pack", 1),
    (12_500, "totw", 1),
    (15_000, "exclusive", "career:NHL_TAMPA_BAY_38_HAGEL"),
    (17_500, "coins", 400),
    (20_000, "singles", 3),
    (22_500, "coins", 500),
    (25_000, "pack", 1),
    (30_000, "exclusive", "career:KHL_CSKA_89_NESTEROV"),
    (35_000, "coins", 600),
    (40_000, "totw", 1),
    (45_000, "pack", 1),
    (50_000, "exclusive", "career:NHL_COLUMBUS_43_NICHUSHKIN"),
    (57_500, "coins", 800),
    (65_000, "singles", 5),
    (72_500, "pack", 2),
    (80_000, "exclusive", "career:KHL_SKA_1_IVANOV"),
    (87_500, "coins", 1000),
    (95_000, "totw", 1),
    (100_000, "exclusive", "career:NHL_WASHINGTON_8_OVECHKIN"),
)


# --- Event «Steampunk» 16.11–30.11: gears, blueprints, equipment, craft --------------------------
SP_START = "2026-11-15T21:00:00+00:00"  # 16.11 00:00 MSK
SP_END = "2026-11-30T21:00:00+00:00"  # 01.12 00:00 MSK: gears, blueprints and equipment burn
SP_GEARS_WIN, SP_GEARS_LOSS = 5, 2
SP_GEAR_MATCHES_PER_DAY = 25  # only the first 25 rewarded matches of a Moscow day give gears
# gear shop (fixed prices, nothing random)
SP_BLUEPRINT_PRICE = 40
SP_CARD_PRICE = 120  # a Steampunk card the player chooses
SP_GEAR_PRICE = 30  # a chosen piece of equipment, steel
SP_UPGRADE_COST = {1: 40, 2: 80}  # gears: steel → brass → gold
SP_GEAR_SLOTS = 2  # pieces worn at once, each on its own card of the line
SP_MYTHIC_BLUEPRINTS = 1  # extra blueprint with the 6th daily trophy during the event
SP_TIER_NAMES = {1: "Сталь", 2: "Латунь", 3: "Золото"}
# code: (name, effect text, values per tier)
SP_GEAR: dict[str, tuple[str, str, tuple[float, float, float]]] = {
    "steam_shot": ("Паровой бросок", "гол в большинстве +{}%", (3, 5, 7)),
    "brass_pads": ("Латунные щитки", "пропущенные в меньшинстве −{}%", (3, 5, 7)),
    "pressure_valve": ("Клапан давления", "усталость при прессинге −{}%", (15, 25, 35)),
    "clockwork": ("Часовой механизм", "катание +{} в 3 и 4 отрезке", (2, 3, 4)),
    "boiler_mask": ("Маска-котёл", "вратарь +{} в овертайме и буллитах", (2, 3, 4)),
    "lucky_gear": ("Шестерня удачи", "шестерёнки за матч +{}%", (10, 15, 25)),
}
SP_CRAFT: tuple[tuple[str, int, int, str], ...] = (  # template, blueprints, gears, name
    ("steampunk_craft:NHL_BOSTON_73_MCAVOY", 5, 100, "Чарли Макэвой · 77"),
    ("steampunk_craft:KHL_CSKA_34_GURYANOV", 7, 160, "Денис Гурьянов · 78"),
    ("steampunk_craft:NHL_FLORIDA_19_TKACHUK", 10, 250, "Мэттью Ткачук · 80"),
)
# «Ранний доступ»: 2 Steampunk cards the player chooses, an exclusive card (only in this bundle),
# the Steampunk theme, gears and blueprints. Nothing random.
SP_BUNDLE_PRICE_RUB = 800
SP_BUNDLE_SALE = ("2026-11-08T21:00:00+00:00", SP_END)  # 09.11 00:00 MSK (a week early) – end
SP_BUNDLE_PICKS = 2
SP_BUNDLE_EXCLUSIVE: str | None = "steampunk_exclusive:KHL_CSKA_98_MAMIN"  # only in this bundle
SP_BUNDLE_GEARS = 100
SP_BUNDLE_BLUEPRINTS = 3

# «Земля Салавата»: two exclusive fire cards (only in this bundle), the Bashkortostan theme and
# coins. Not tied to an event. Nothing random.
BS_BUNDLE_TITLE = "Земля Салавата"
BS_BUNDLE_PRICE_RUB = 500
BS_BUNDLE_SALE = ("2026-10-11T21:00:00+00:00", "2026-11-30T21:00:00+00:00")  # 12.10 – 30.11 MSK
BS_BUNDLE_EXCLUSIVES: tuple[str, ...] = (
    "bashkortostan_exclusive:NHL_TAMPA_BAY_88_VASILEVSKIY",
    "bashkortostan_exclusive:KHL_SALAVAT_YULAEV_97_ZHAROVSKY",
)
BS_BUNDLE_COINS = 5000
# Event «Земля Салавата»: Marat Khusnutdinov 77 for 25 rewarded wins (any mode that pays a match
# reward) between the dates; claimed once on the event screen.
BS_EVENT_TITLE = "Земля Салавата"
BS_EVENT_START = "2026-10-10T21:00:00+00:00"  # 11.10 00:00 MSK
BS_EVENT_END = BS_BUNDLE_SALE[1]  # 01.12 00:00 MSK
BS_EVENT_WINS = 25
BS_EVENT_CARD = "bashkortostan:NHL_BOSTON_92_KHUSNUTDINOV"
# the only Telegram account that may give the bundle by hand (/bs_bundle), admin or not
BS_BUNDLE_GIVER_TG_ID = 719227130

# --- Transfers (collection «transfers»): a card for every real transfer of the 26/27 window -----
# «Трансферная сборка»: hand in TRANSFER_SBC_COUNT usual cards of the player's old club and get
# his Transfers card, once. (template id, name in Russian, old club as in the default cards,
# old club in Russian)
TRANSFER_SBC_COUNT = 3
TRANSFER_SBC: tuple[tuple[str, str, str, str], ...] = (
    ("transfers:NHL_TORONTO_MARCHENKO", "Кирилл Марченко", "COLUMBUS", "Коламбус"),
    ("transfers:NHL_TORONTO_MERZLIKINS", "Элвис Мерзликинс", "COLUMBUS", "Коламбус"),
    ("transfers:NHL_TORONTO_WOOD", "Майлс Вуд", "COLUMBUS", "Коламбус"),
    ("transfers:NHL_PHILADELPHIA_GOYETTE", "Дэвид Гойетт", "SEATTLE", "Сиэтл"),
    ("transfers:NHL_PITTSBURGH_STASTNEY", "Спенсер Стастни", "EDMONTON", "Эдмонтон"),
    ("transfers:NHL_NASHVILLE_STRUBLE", "Джейден Страбл", "MONTREAL", "Монреаль"),
    ("transfers:KHL_AK_BARS_SOKOLOV", "Егор Соколов", "TORPEDO", "Торпедо"),
    ("transfers:KHL_AK_BARS_ZERNOV", "Денис Зернов", "CSKA", "ЦСКА"),
    ("transfers:KHL_TORPEDO_DYBLENKO", "Ярослав Дыбленко", "SEVERSTAL", "Северсталь"),
    ("transfers:KHL_SEVERSTAL_POPUGAEV", "Никита Попугаев", "SHANGHAI", "Шанхайские Драконы"),
    ("transfers:KHL_CSKA_SAWCHUK", "Райли Савчук", "LADA", "Лада"),
    ("transfers:KHL_SIBIR_YAREMCHUK", "Александр Яремчук", "TORPEDO", "Торпедо"),
    ("transfers:KHL_TORPEDO_YUSUPOV", "Владислав Юсупов", "TRAKTOR", "Трактор"),
)
# One Transfers card in the shop for every player, once. The card is fixed for each player and
# shown before taking it (nothing is drawn at the moment of taking). 12.10 18:00 – 26.10 MSK.
TRANSFER_GIFT = ("2026-10-12T15:00:00+00:00", "2026-10-26T21:00:00+00:00")

# --- «Неделя подарков»: a gift in the shop every Moscow day of the week, the same for everyone and
# known in advance. A day's gift can be taken only on its day. Starts 13.10 12:00 MSK (the post to
# every player goes out at the same moment), ends 20.10 00:00 MSK.
# --- Promo (collection «promo»): a card per blogger, given by his promo code -----------------
# Link t.me/<bot>?start=p_<CODE> or /promo <CODE>. Every code: one blogger card (level 0), once
# per account, at most `limit` activations in total, optional end (UTC ISO). Codes are upper case
# latin letters and digits. code -> {"card": template id, "blogger": "@handle", "limit": n, "until"}
PROMO_CODES: dict[str, dict] = {
    "ZHARRIKK": {
        "card": "promo:KHL_SALAVAT_YULAEV_ZHAROVSKY",
        "blogger": "@zharrikk",
        "limit": 100,
        "until": None,
    },
    # the post in @zharrikk's channel (own counter, to see what the post brought)
    "ZHAR97": {
        "card": "promo:KHL_SALAVAT_YULAEV_ZHAROVSKY",
        "blogger": "@zharrikk · пост",
        "limit": 100,
        "until": None,
    },
}

GIFT_WEEK_START = "2026-10-13T09:00:00+00:00"
GIFT_WEEK_FIRST_DAY = "2026-10-13"  # Moscow date of day 1
GIFT_WEEK: tuple[tuple[str, object], ...] = (
    ("coins", 1000),
    ("pack", "standard"),
    ("pack", "pick74"),
    ("pass_xp", 300),
    ("coins", 1500),
    ("pack", "pick75"),
    ("card", "totw"),
)
# until payments are on, «Купить» opens a chat with the seller with this text typed in
BS_BUNDLE_SELLER = "IMAGOD3"
BS_BUNDLE_SELLER_TEXT = "Привет. Хочу купить башкирский бандл!"


# --- Shop (like Brawl Stars): daily cards, a free daily gift, paid offers -----------------------
# Daily cards: the same 3 cards for everyone, shown before buying, new at 00:00 MSK; FACEOFF+
# adds a 4th. (min base OVR, max base OVR) per slot.
SHOP_DAILY_SLOTS: tuple[tuple[int, int], ...] = ((68, 70), (71, 72), (73, 75))
SHOP_PLUS_SLOT = (72, 75)
# a daily card is cheaper than a choice of any card of the same OVR
SHOP_CARD_PRICE = {
    66: 150,
    67: 170,
    68: 200,
    69: 240,
    70: 350,
    71: 500,
    72: 750,
    73: 1200,
    74: 1700,
    75: 2500,
}
# free daily gift: a calendar, nothing random. The same gift for everyone on a Moscow day,
# shown before taking it; the week repeats. (kind, value) by weekday, Monday first.
DAILY_GIFT: tuple[tuple[str, object], ...] = (
    ("coins", 100),
    ("coins", 150),
    ("pass_xp", 150),
    ("pack", "single"),
    ("coins", 200),
    ("pass_xp", 200),
    ("pack", "standard"),
)


# Paid offers (early access, Cap Hit, FACEOFF+ banner) stay hidden until the payment provider
# is connected; the bundles can still be given by admins (/hw_bundle, /sp_bundle, /bs_bundle).
PAYMENTS_ON = False


# --- Credits (like Brawl Stars): earned by playing, spent on a card the player picks himself ------
# Never sold for money and nothing random: a fixed price for a card the player sees in advance.
# credits come only from the road to the Hall of Fame and from card upgrades
CREDITS_UPGRADE = (20, 40, 60, 90, 140)  # for reaching +1 .. +5


def career_credits(need: int) -> int:
    """Credits for a step of the road to the Hall of Fame (more for the far steps)."""
    return 100 if need <= 10_000 else (150 if need <= 50_000 else 250)


CREDIT_PRICES = {72: 500, 73: 600, 74: 750, 75: 900, 76: 1200, 77: 1600, 78: 2000}
# the road: 30 cards from cheap to dear (each card once). TOTS Rebirth is only here: the
# 24 others are a taste of the collection, not a way to collect all of it
CREDIT_ROAD = (
    "default:NHL_MONTREAL_13_CAUFIELD",
    "default:NHL_LOS_ANGELES_10_PANARIN",
    "default:NHL_DETROIT_53_SEIDER",
    "default:NHL_MONTREAL_14_SUZUKI",
    "default:NHL_PITTSBURGH_87_CROSBY",
    "default:NHL_NY_RANGERS_23_FOX",
    "default:NHL_TAMPA_BAY_21_POINT",
    "default:NHL_OTTAWA_18_STUTZLE",
    "default:NHL_FLORIDA_8_TKACHUK",
    "default:NHL_FLORIDA_16_BARKOV",
    "default:NHL_SAN_JOSE_71_CELEBRINI",
    "default:NHL_TORONTO_34_MATTHEWS",
    "default:NHL_BOSTON_88_PASTRNAK",
    "default:NHL_DALLAS_96_RANTANEN",
    "totw:NHL_VANCOUVER_HRONEK",
    "totw:KHL_CSKA_KHAIRULLIN",
    "totw:NHL_COLUMBUS_KNIES",
    "default:NHL_COLORADO_29_MACKINNON",
    "totw:NHL_EDMONTON_PODKOLZIN",
    "prediction_pass:NHL_NY_RANGERS_SHESTERKIN",
    "totw:KHL_METALLURG_MAGNITOGORSK_SMOLIN",
    "tots:NHL_VEGAS_93_MARNER",
    "totw:NHL_EDMONTON_BOUCHARD",
    "tots:NHL_MINNESOTA_43_HUGHES",
    "tots:NHL_TAMPA_BAY_88_VASILEVSKIY",
    "prediction_pass:KHL_NEFTEKHIMIK_BELOZEROV",
    "prediction_pass:NHL_EDMONTON_DRAISAITL",
    "tots:NHL_TAMPA_BAY_86_KUCHEROV",
    "tots:NHL_COLORADO_8_MAKAR",
    "tots:NHL_EDMONTON_97_MCDAVID",
)


# --- Squad building challenges «Сборки» (game/sbc.py): hand in usual cards, get a known reward ---
# Nothing random: conditions, reward and the exact cards are shown before confirming.
# repeat: once | daily | weekly (Moscow time; a week starts on Monday).
SBC: tuple[dict, ...] = (
    {
        "code": "first",
        "title": "Первая сборка",
        "repeat": "once",
        "count": 3,
        "rewards": (("pack", "pick75"), ("coins", 200)),
    },
    {
        "code": "daily",
        "title": "Сборка дня",
        "repeat": "daily",
        "count": 5,
        "rewards": (("pack", "pick75"),),
    },
    {
        "code": "club",
        "title": "Клубная тройка",
        "repeat": "daily",
        "count": 3,
        "same_club": True,
        "min_each": 70,
        "rewards": (("pack", "pick75"), ("coins", 300)),
    },
    {
        "code": "nhl",
        "title": "Звено НХЛ",
        "repeat": "weekly",
        "count": 6,
        "league": "NHL",
        "min_avg": 72,
        "rewards": (("card", "totw"),),
    },
    {
        "code": "khl",
        "title": "Звено КХЛ",
        "repeat": "weekly",
        "count": 6,
        "league": "KHL",
        "min_avg": 72,
        "rewards": (("card", "totw"),),
    },
    {
        "code": "line",
        "title": "Полное звено",
        "repeat": "weekly",
        "count": 6,
        "positions": ("LW", "C", "RW", "LD", "RD", "G"),
        "min_avg": 73,
        "rewards": (("card", "first_ice"),),
    },
    {
        "code": "vets",
        "title": "Ветераны",
        "repeat": "weekly",
        "count": 4,
        "min_each": 74,
        "rewards": (("card", "prediction_pass"),),
    },
    {
        "code": "elite",
        "title": "Элита",
        "repeat": "once",
        "count": 8,
        "min_avg": 74,
        "rewards": (("card", "prediction_pass"), ("coins", 1000)),
    },
    {
        "code": "legend",
        "title": "Легенда",
        "repeat": "once",
        "count": 10,
        "min_each": 75,
        "rewards": (("card", "prediction_pass"), ("card", "prediction_pass"), ("coins", 2000)),
    },
)

# --- Sales: coin prices (cards of the day, choices for coins, upgrades) for a fixed period ------
# (start UTC, end UTC, percent off, title, scope). Scopes: shop (cards of the day and choices for
# coins) and upgrade. Nothing is sold for money here; FACEOFF+ discount applies on top.
SALES: tuple[tuple[str, str, int, str, str], ...] = (
    ("2026-10-08T21:00:00+00:00", "2026-10-11T21:00:00+00:00", 30, "Скидки выходного дня", "shop"),
    (
        "2026-10-08T21:00:00+00:00",
        "2026-10-11T21:00:00+00:00",
        25,
        "Скидки выходного дня",
        "upgrade",
    ),
)

# --- Official creators (game/creators.py, tournaments.py, giveaways.py) --------------------------
# Prizes in these tables are paid by the game; a creator only picks from them. Rewards are
# (kind, value) pairs for loot.grant. The creator's exclusive card (Creators · Green) is never a
# prize: only the creator himself gets it, when an admin binds it (/creator_card). Giveaways can
# also be funded by the creator himself: his own coins or cards (GIVEAWAY_OWN_*), held by the bot
# from the creation until the draw.
CREATOR_APPLY_MIN_MATCHES = 10  # who may apply: a real player of the bot
CREATOR_APPLY_COOLDOWN_DAYS = 7  # after a declined application
CREATOR_APPLICATION_MAX_CHARS = 700

# Tournaments: single elimination, free entry, the bracket of 8, 16 or 32 players.
TOURNAMENT_SIZES = (8, 16, 32)
TOURNAMENT_MIN_PLAYERS = 4  # fewer confirmed at the start → the tournament is cancelled
TOURNAMENT_CHECKIN_MINUTES = 15  # check-in opens this long before the start
TOURNAMENT_ENTRY_MIN_MATCHES = 10  # anti multi-account: a played account
TOURNAMENT_ENTRY_MIN_AGE_DAYS = 2
TOURNAMENT_WALKOVER_MINUTES = 5  # a player busy in another match this long loses the game
TOURNAMENT_PER_WEEK = 3  # per creator, by start time within 7 days
TOURNAMENT_OPEN_AT_ONCE = 2  # per creator: not started yet or running
TOURNAMENT_START_CHOICES = (30, 60, 120, 180)  # minutes from now, plus the evening slots below
TOURNAMENT_EVENING_SLOTS_MSK = (19, 20, 21)  # today (or tomorrow if passed) at HH:00 MSK
TOURNAMENT_RULES = {
    "open": "Открытый: любое звено",
    "ovr75": "Звено до OVR 75: каждая карта не выше 75",
    "nhl": "Только НХЛ: все 6 карт из НХЛ",
    "khl": "Только КХЛ: все 6 карт из КХЛ",
}
TOURNAMENT_RULE_MAX_OVR = 75
# Prize table by the number of players who really started (not the planned size), so a small
# tournament never pays a big prize. Places: 1, 2, 3 (both semi-final losers), 5 (quarter-final
# losers), 9 (round of 16 losers). Every player who started also gets TOURNAMENT_PARTICIPATION.
TOURNAMENT_PRIZES: tuple[tuple[int, dict[int, tuple[tuple[str, object], ...]]], ...] = (
    (
        4,  # 4–7 players: a small cup
        {
            1: (("pack", "pick75"), ("coins", 1000)),
            2: (("pack", "pick74"), ("coins", 500)),
            3: (("coins", 300),),
        },
    ),
    (
        8,
        {
            1: (("card", "totw"), ("coins", 1500)),
            2: (("pack", "pick75"), ("coins", 800)),
            3: (("pack", "pick74"), ("coins", 400)),
        },
    ),
    (
        16,
        {
            1: (("card", "totw"), ("coins", 2500)),
            2: (("pack", "pick75"), ("coins", 1200)),
            3: (("pack", "pick75"), ("coins", 600)),
            5: (("pack", "pick74"), ("coins", 300)),
        },
    ),
    (
        32,
        {
            1: (("card", "totw"), ("pack", "pick75"), ("coins", 4000)),
            2: (("card", "totw"), ("coins", 2000)),
            3: (("pack", "pick75"), ("coins", 1000)),
            5: (("pack", "pick74"), ("coins", 500)),
            9: (("pack", "pick72"), ("coins", 250)),
        },
    ),
)
TOURNAMENT_PARTICIPATION = ("coins", 150)
TOURNAMENT_HOST_REWARD = ("coins", 500)  # the creator, for a tournament of 8+ that finished

# Giveaways: the creator picks a prize, the number of winners and the duration.
GIVEAWAY_PRIZES: dict[str, dict] = {
    "coins1000": {"title": "1000 монет", "reward": ("coins", 1000), "max_winners": 10},
    "pick74": {"title": "Карта на выбор до 74", "reward": ("pack", "pick74"), "max_winners": 5},
    "pick75": {"title": "Карта на выбор до 75", "reward": ("pack", "pick75"), "max_winners": 3},
    "totw": {"title": "Карта Team of the Week", "reward": ("card", "totw"), "max_winners": 1},
}
# Funded by the creator: «own_coins» (an amount per winner, taken from his balance at creation)
# and «own_cards» (1 to GIVEAWAY_OWN_CARDS_MAX of his tradable cards, one per winner). What is
# not won (fewer players than prizes, a cancel) goes back to him.
GIVEAWAY_OWN_COINS_CHOICES = (100, 300, 500, 1000, 3000)
GIVEAWAY_OWN_CARDS_MAX = 5
GIVEAWAY_OWN_TITLES = {"own_coins": "Монеты креатора", "own_cards": "Карты креатора"}
GIVEAWAY_WINNER_CHOICES = (1, 3, 5, 10)
GIVEAWAY_DURATIONS_HOURS = (1, 6, 24, 72)
GIVEAWAY_PER_WEEK = 2  # game-funded giveaways per creator, by creation time
GIVEAWAY_OPEN_AT_ONCE = 2  # open giveaways per creator, any funding
GIVEAWAY_ENTRY_MIN_MATCHES = 3  # and the account existed before the giveaway was created

# «Поддержи креатора»: every rewarded match of a supporter gives his creator points.
SUPPORT_POINTS_MATCH = 1
SUPPORT_POINTS_WIN = 2  # instead of SUPPORT_POINTS_MATCH for a win
SUPPORT_LOCK_DAYS = 7  # the supported creator can be changed once a week
# Month results (Moscow month), paid on the 1st: the creator accounts of the top 3 and every
# supporter of the winner who brought him at least SUPPORT_FAN_MIN_POINTS that month.
SUPPORT_MONTH_TOP: tuple[tuple[tuple[str, object], ...], ...] = (
    (("coins", 5000), ("card", "totw")),
    (("coins", 3000), ("pack", "pick75")),
    (("coins", 2000), ("pack", "pick74")),
)
SUPPORT_FAN_MIN_POINTS = 20
SUPPORT_FAN_REWARD = (("pack", "pick74"),)


# --- All★Star: «Переезд из ICE Cards» -----------------------------------------------------------
# A player gives one of his ICE Cards cards to our ICE account; a moderator checks it by hand and
# accepts the claim; the player then chooses an All★Star card (only cards of the tier he does not
# own yet). The series is untradable and never appears in packs, the shop or other rewards.
ALLSTAR_START = "2026-11-02T21:00:00+00:00"  # 03.11 00:00 MSK
ALLSTAR_END = "2026-11-16T20:59:59+00:00"  # 16.11 23:59:59 MSK
ALLSTAR_ICE_ACCOUNT = "@TODO_ice_account"  # where players give their ICE cards (fill in)
ALLSTAR_CARDS_FILE = "allstar_cards.json"  # under data/
# ICE rarity -> (title for players, tiers to choose from, best first)
ALLSTAR_RATES: dict[str, tuple[str, tuple[str, ...]]] = {
    "legendary": ("Легендарная карта ICE", ("u23",)),
    "chromatic": ("Хроматическая карта ICE", ("ural",)),
    "top": ("Карта ICE 98–99", ("rus", "world")),
}
# when every card of a tier is owned: one tier lower, then coins
ALLSTAR_TIER_ORDER = (("rus", "world"), ("ural",), ("u23",))
ALLSTAR_FALLBACK_COINS = 2000
ALLSTAR_TOP_OVR = (98, 99)  # the OVR a «top» card must have in ICE
ALLSTAR_MAX_ACCEPTED = 3  # per account for the whole promotion
ALLSTAR_MAX_TOP = 1  # of them «98–99»
ALLSTAR_MAX_OPEN = 3  # claims waiting for a moderator at once
ALLSTAR_EXPIRE_HOURS = 48
ALLSTAR_MIN_MATCHES = 5  # rewarded ranked matches before the card is given
ALLSTAR_RETAINED_MATCHES = 20  # stats: matches played after the move
ALLSTAR_REJECT_REASONS: dict[str, str] = {
    "nocard": "карта не пришла",
    "rarity": "не та редкость",
    "limit": "лимит",
}
ALLSTAR_NOTIFY_MINUTES = 10  # moderators get new claims in one message at most this often
ALLSTAR_REMIND_DAYS = 2  # the second announcement, days before the end
# --- Packs for coins with chances (paid only with coins, never with rubles or Stars) -----------
# Every card of a pack is drawn by its own roll: first the tier by the pack's odds (shown to the
# player in full), then a card of that tier. Pools are the usual pack cards by base OVR (stand-ins
# until the pack series is drawn). Pity: a pack after PACK_PITY_EVERY - 1 packs in a row without
# an elite card always has one; the counter is shown in the shop.
PACK_TIERS: dict[str, tuple[str, str, int, int]] = {  # tier -> (title, collection, min, max OVR)
    "common": ("обычная", "default", 65, 69),
    "rare": ("редкая", "default", 70, 72),
    "elite": ("элитная", "default", 73, 75),
    "totw": ("Team of the Week", "totw", 0, 99),
    "tots": ("Team of the Season", "tots", 0, 99),
}
COIN_PACKS: dict[str, dict] = {  # odds per card, in percent; they add up to 100
    "common": {"title": "Обычный пак", "price": 450, "cards": 3,
               "odds": {"common": 79.5, "rare": 18, "elite": 2, "totw": 0.5}},
    "rare": {"title": "Редкий пак", "price": 1200, "cards": 3,
             "odds": {"common": 38, "rare": 50, "elite": 10, "totw": 1.8, "tots": 0.2}},
    "elite": {"title": "Элитный пак", "price": 3000, "cards": 3,
              "odds": {"common": 0, "rare": 64, "elite": 30, "totw": 5, "tots": 1}},
}  # fmt: skip
PACK_PITY_TIER = "elite"
PACK_PITY_EVERY = 10  # the 10th pack in a row without an elite (or better) card has one for sure


# --- Daily tournament of FACEOFF (no creator): every day at 21:00 MSK, free --------------------
DAILY_TOURNAMENT_HOUR_MSK = 21
DAILY_TOURNAMENT_SIZE = 16
DAILY_TOURNAMENT_RULE = "open"
DAILY_TOURNAMENT_TITLE = "Вечерний кубок FACEOFF"
DAILY_TOURNAMENT_REMIND_MINUTES = 10  # a reminder to every entrant before the start
# (min players who started, places -> rewards), like TOURNAMENT_PRIZES: a small cup pays little,
# so a few accounts cannot share the full prizes every evening
DAILY_TOURNAMENT_PRIZES: tuple[tuple[int, dict[int, tuple[tuple[str, object], ...]]], ...] = (
    (4, {1: (("coins", 600),), 2: (("coins", 300),)}),
    (8, {1: (("coins", 1000),), 2: (("coins", 600),), 3: (("coins", 300),)}),
    (
        12,
        {
            1: (("coins", 1500), ("pack", "pick74")),
            2: (("coins", 1000),),
            3: (("coins", 600),),
            5: (("coins", 300),),  # places 5–8
        },
    ),
)


# --- Event «Охота за элитой»: tokens for playing, steps with free packs, top-10 ------------------
HUNT_TITLE = "Охота за элитой"
HUNT_START = "2026-10-20T21:00:00+00:00"  # 21.10 00:00 MSK
HUNT_END = "2026-10-27T21:00:00+00:00"  # 28.10 00:00 MSK (7 days)
HUNT_POST_AT = "2026-10-21T09:00:00+00:00"  # the start post at 21.10 12:00 MSK, not at midnight
HUNT_TOKENS_WIN = 1  # a rewarded ranked win
HUNT_TOKENS_CUP = 3  # played in «Вечерний кубок FACEOFF»
HUNT_TOKENS_CUP_WIN = 10  # won it
# (tokens, reward kind, value): coins, or a free pack with chances (coin pack kind)
HUNT_STEPS: tuple[tuple[int, str, object], ...] = (
    (5, "coins", 300),
    (15, "coin_pack", "common"),
    (30, "coin_pack", "rare"),
    (50, "coin_pack", "elite"),
)
HUNT_TOP = 10
HUNT_TOP_REWARD: tuple[str, object] = ("card", "tots")  # a Team of the Season card to choose


# Trades: card ↔ card or card ↔ coins (at least one card in a deal), no commission.
TRADE_MAX_COINS = 20_000  # one side at most
TRADE_COIN_STEPS = (100, 1000, 5000)  # buttons in the trade room
# who may pay coins in a trade: no fresh accounts pouring their coins into a main one
TRADE_COINS_MIN_MATCHES = 50
TRADE_COINS_MIN_DAYS = 7
