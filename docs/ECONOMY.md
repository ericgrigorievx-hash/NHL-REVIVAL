# Economy

> **Current state (08.10.2026).** The sections below describe economy v2 (06.10); the economy
> rework of 07.10 replaced random packs with choices, added the shop of the day, credits and the
> credits road. Hard rules of the payment provider: nothing random in anything a player gets or
> buys, and no predictions on real games. What changed on 08.10:
> - daily gift: a weekly calendar (`economy.DAILY_GIFT`, Monday first), not a random roll;
> - every choice shows the whole list; a free choice of usual cards goes up to the weakest card of
>   the line + 1, never above `FREE_PICK_SOFT_CAP` (72); bought choices keep their cap;
> - mega quests: «Угадай 60 исходов» → «25 побед в ОТ/буллитах» (migration 0023);
> - FACEOFF+ coins pro rata to the days granted;
> - referrals and TOTW count only games with people;
> - matchmaking by hidden rating, newcomers with newcomers (`MM_*` constants), then a bot.
>
> `python scripts/economy_sim.py` models six player profiles for 90 days with the constants of
> `economy.py`; run it after every balance change. Known open problems (owner decisions): coins pile
> up after ~30 days with nothing to buy, FACEOFF+ gives +3…+4 OVR over a free player with the same
> play time (~70 % wins), FACEOFF Pass season 2 and Prediction Pass 2 are not configured yet.

## FACEOFF Pass season 2 «Вальхалла» (01.11 10:00 MSK – 01.12)

Why a rework: in season 1 a level took a flat 800 XP. A usual player (median 1–3 matches a day)
ended the season near level 8 of 30, and FACEOFF Pass+ (500 ₽) gave him 4–5 rewards, so it did
not sell; the most active players finished by day ~19 and had nothing to play for after.
Rules live in `economy.PASS_RULES["s2"]` (season 1 kept its own until its end).

| | Season 1 | Season 2 |
|---|---|---|
| XP of a level | 800 | 400 (1–10), 800 (11–20), 1400 (21–30): 26 000 in all |
| First rewarded win of a Moscow day | — | +100 pass XP |
| Last 7 days | — | pass XP ×1.5 |
| After level 30 | nothing | a bonus level every 2000 XP, no limit |
| Runes of the Forge | — | free +10, Pass+ +20 a level, a bonus level +30 a track |

Pass XP a day (model: win rate 50 %, trophies of the first 6 wins, quests done 1 / 2.4 / 2.9 daily
and 1.5 / 4 / 5 weekly, mega quests where reachable) and the level at the end of the season:

| Player | XP a day | Season 1 | Season 2 |
|---|---|---|---|
| 3 matches a day | ~335 | level 8 | **~18** |
| 10 a day | ~860 | 28 | **30** (around day 26) |
| 25 a day | ~1340 | 30 by day 19, then nothing | 30 + ~8 bonus levels |

Rewards (all fixed, nothing random):

| Track | Rewards |
|---|---|
| Free | 300 coins at 1, 150 coins on the plain levels; 5 — 3 cards up to 70, 10 — a card up to 72, 15 and 20 — up to 74, 25 — up to 75, 30 — a Valhalla card to choose (76); bonus level 300 coins |
| Pass+ | 1 — Pettersson 77 and the interface theme «Вальхалла»; 12 — Dahlin 78; 30 — Rantanen 80; TOTW to choose at 2/8/16/22; a card up to 75 at 4/6/10/14/18/20/24/26/28; +300 XP to the line on the rest; bonus level a card up to 72 |

Value of Pass+ in coins at shop prices (a card up to 75 = 4000, TOTW = 5000, an exclusive 77–78 ≈
6000, 80 ≈ 8000): a usual player (level ~18) ~47 000, i.e. ~94 coins a ruble or ~130 days of his
coin income; a player of 10 matches a day (30) ~76 000, ~152 a ruble. For comparison «Земля
Салавата» (300 ₽) ~47 a ruble, «Набор Хэллоуина» (480 ₽) ~42. «Рывок» (799 ₽): Pass+ and the XP of
the next 10 levels at once (a usual player ends near 21 instead of 18), once a season.

«Кузня» (`game/forge.py`, `economy.FORGE_ITEMS`): runes of the season, burnt at its end.

| Good | Runes | Coins | Limit a season |
|---|---|---|---|
| Legend Barkov 82 | 900 | — | 1 |
| Valhalla card to choose (76) | 150 | 5000 | 5 |
| Card up to 74 to choose | 80 | — | 5 |
| +500 XP to the line | 40 | 800 | 10 |

Runes of a season: usual player ~180 free / ~540 Pass+, 10 a day ~330 / ~1000, the most active
~600 / ~1500. So the legend is a goal for Pass+ owners who play daily (or the most active free
players), while every player can afford one or two Valhalla cards; the coin prices give saved coins
a use (the open problem of coins piling up). Note: the legend raised the top OVR of the game to
82, so the FACEOFF team cards follow it (Owner 82, `scripts/build_staff_cards.py`).
`scripts/economy_sim.py` still models season 1 rules only.

## «Альбом»

A full club page (6 usual cards) gives 300 coins; every club of a league gives a «Карта на выбор ·
до 74» more. A full collection page gives 150 coins per card, at least 500 and at most 3000. Each
reward once per player. Constants: `ALBUM_*` in `game/economy.py`.

Exclusive cards of the album (collection «album», untradable, template «Album · Leather Book» with
the fire of the exclusives; `scripts/build_album_cards.py`): 10 pages — Nečas 77, 25 pages —
Bedard 79, every KHL club — Barabanov 80, every NHL club — MacKinnon 81, the whole album —
Ovechkin 82 — below Team of the Month (83), which stays the strongest card of the game
(tests/test_totm.py).

## Prices of 12.10

Production logs of 09–12.10: 20–35 players a day, ~100–130 matches a day in total; the median
player plays 1–3 matches, the most active 20–40. Matches are twice as fast since 12.10 (~1 min).
Economy v2 priced everything for 33 matches a day, so a usual player saved for weeks. Coin prices
went down by 35–55 %; income did not change.

Coins a day (match coins with the x2 bonus, trophies, quests at 75 %, daily gift, free pass):

| Matches a day | 3 | 5 | 10 | 20 | 33 |
|---|---|---|---|---|---|
| Coins | ~360 | ~600 | ~1050 | ~1480 | ~1830 |

| Item | Old | New | Days at 10 matches |
|---|---|---|---|
| Choice up to 69 / 3 cards up to 70 | 380 / 1000 | 250 / 600 | 0.2 / 0.6 |
| Choice up to 72 / 74 / 75 | 2500 / 5000 / 9000 | 1200 / 2500 / 4000 | 1.1 / 2.4 / 3.8 |
| Card of the day 70 / 72 / 74 / 75 | 600 / 1400 / 3300 / 4800 | 350 / 750 / 1700 / 2500 | 0.3 – 2.4 |
| Upgrade +1…+5 (one card, total) | 6400 | 4100 (250/450/700/1100/1600) | 3.9 |
| TOTW Week 02 promo card | 12 000 | 5000 | 4.8 |

FACEOFF Pass made stronger the same day: a level needs 800 pass XP instead of 1400 (XP already
earned counts at once), so at 10 matches a day FACEOFF Pass+ reaches level 30 within the season
and the free track ~21 (was ~18 and ~12). Free track: 120 coins a level (was 80), a 3-card pack
every 5 levels (was one card). Pass+: 10 choices up to 75 (was 74), TOTW at levels 1/5/15/25
(level 1 is new), 500 coins and +300 XP to the line on the other levels (was 300 / +150).

Card XP still gates upgrades, so the pace of +levels stays tied to matches. Risk: players with
30+ matches a day run out of things to buy sooner (already an open problem, see above).

# Economy v2

Goal set by the owner: coins are always slightly short, and a player who plays 1–2 hours a day
reaches a strong line (six cards with base OVR 70+, each at +2 or +3) right at the end of the
14-day event. There is no hard daily cap; a daily bonus narrows the gap between short and long
sessions instead.

All numbers live in `src/hockey_bot/game/economy.py`. Check any change with
`PYTHONPATH=src python scripts/economy_sim.py` before deploying.

## Income

| Source | Coins |
|---|---|
| Win / OT or shootout loss / loss | 28 / 18 / 15 |
| Goal | +2, up to 3 goals |
| Friendly match | x0.5 |
| First 15 rewarded matches of the day (reset 00:00 Moscow) | x2 coins and x2 card XP |
| Event tasks (4 tasks, once) | 500 in total + a First Line card (OVR 72) |
| Quick sell | 25–125 + 40 per level |

About 1,340 coins a day at ~33 matches (1.5 hours).

## Spending

| Item | Price |
|---|---|
| One card | 380 (250 since 12.10) |
| Pack of 3 cards | 1000 (600 since 12.10) |
| Upgrade +1 / +2 / +3 / +4 / +5 | 400 / 700 / 1100 / 1700 / 2500 coins (250 / 450 / 700 / 1100 / 1600 since 12.10) |
| Card XP needed (cumulative) | 130 / 380 / 860 / 1500 / 2600 |

Card XP: every card in the line gets 1 XP per rewarded match, +1 for a win, x2 during the daily
bonus. XP is not spent; it stays with the card. A new card starts at 0 XP, so changing the line
late has a cost.

Guarantee: every 9th card from packs (single cards count too, free packs as well) is a 70+ card
for the weakest or empty slot of the line. This removes most of the luck from the timeline.

Team of the Week in packs: every non-guaranteed card of a coin pack (single, 3-card, free) has a
1 % chance (`TOTW_PACK_CHANCE`) to be a TOTW card (OVR 75–77) instead: ~3 % per 3-card pack.

## Daily trophies (like Starr Drops)

Each of the first 6 rewarded wins of the day (reset 00:00 Moscow) opens a trophy:

| Rarity | Chance | Reward |
|---|---|---|
| Редкий | 60 % | 60–100 coins |
| Сверхредкий | 28 % | one card (pack) |
| Эпический | 9 % | 3-card pack |
| Мифический | 2.5 % | First Line card of the player's league |
| Легендарный | 0.5 % | Team of the Week card |
| Золотой контракт | 0.3 % | Cap Hit card |

## How every collection is obtained

| Collection | Ways |
|---|---|
| Default (324) | starter line, packs, single cards, trophies, Prediction Pass levels |
| First Line (12, OVR 72) | all 4 tasks of the launch event; mythic trophy |
| Team of the Week (12, OVR 75–77) | top 3 players by ranked wins of the week (min 10 wins), awarded on Monday 00:00 MSK; legendary trophy; 3 % per card in coin packs; top 3 of each league in the NHL vs KHL event |
| NHL Make (3) | referral pass: McKenna (OVR 78, +2) for 10 friends, Maggio (OVR 78, +5) for 30; Sebastian Aho (OVR 75, «MADE BY TOLCHI37») only from Telegram user 8621326081 via /give_aho <tg id>, level 0, once per player, «за участие в развитии бота» |
| Cap Hit (14, OVR 74–79) | «Золотой контракт» trophy (0.3 %, ×NHL+ boost); paid Cap Hit pack 250 ₽ (19.10–02.11 MSK): 5 cards, the first is always Cap Hit, each other card 10 % Cap Hit / 25 % TOTW / 65 % default; payments not connected yet («Доступно позже»), admin /give_pack for tests |
| Prediction Pass (6, OVR 76–79) | level 5 (50 points) of the Prediction Pass season |

## Prediction Pass

Free. Real NHL games (official schedule API) and KHL games (Flashscore league page) starting in
the next 36 hours; pick the winner including overtime and shootout; picks close at puck drop.
A correct pick gives +2 points, a wrong one -3, so the pass only moves forward for players who
are right noticeably more often than 60 % of the time (the rule is not stated in the UI).

| Level | Points | Reward |
|---|---|---|
| 1 | 20 | 200 coins |
| 2 | 40 | Prediction Pass card |
| 3 | 60 | one card |
| 4 | 80 | Prediction Pass card |
| 5 | 100 | 400 coins |
| 6 | 120 | Prediction Pass card |
| 7 | 140 | 3-card pack |
| 8 | 160 | Prediction Pass card |
| 9 | 180 | 500 coins |
| 10 | 200 | Prediction Pass card |

A Prediction Pass season lasts two NHL Pass seasons (56 days: 04.10–29.11 for season pp1, then automatic 56-day seasons); reached levels are kept even if points drop.
Results arrive every 10 minutes; an admin can fix a result with /real_open and /real_result.

## How a season goes (simulation, 1.5 hours a day)

| Day | What happens | Avg line OVR | Avg level | Coins on hand |
|---|---|---|---|---|
| 1 | Starter line, free pack, First Line card, first single cards | 69.5 | 0 | ~240 |
| 3–5 | Buying cards; every slot reaches 70+ around day 5 | 70–71 | 0–0.2 | ~200–260 |
| 7 | First upgrades (+1) as XP arrives | 72 | 0.6 | ~240 |
| 10 | +1/+2 on most cards | 73 | 1.5 | ~430 |
| 12–14 | +2/+3, target reached around day 13 | 74 | 2.4 | ~600–850 |

| Play time | Matches a day | Target reached (median, 25–75 %) |
|---|---|---|
| 1 hour | 22 | day 18 (16–21): does not quite make it |
| 1.5 hours | 33 | day 13.3 (12.3–15) |
| 2 hours | 44 | day 10.8 (10–12) |

A purchase happens about every 10–12 matches (~30 minutes of play).

## Assumptions and limits

- Outcome odds from `python -m hockey_bot.sim stats`: 50 % wins, 18 % of games go to OT/SO,
  2.75 goals per team. Real win rates depend on matchmaking and line strength.
- About 2.7 minutes per match including the queue.
- Existing players keep their coins and cards; card XP starts at 0 for everyone. A full reset of
  the closed test is a separate decision of the owner.
- Anti-abuse remains: rewards against the same opponent are limited to 3 matches a day.

## NHL Pass and NHL Pass+

Season 1 «Первый лёд»: 05.10–01.11 10:00 MSK (27.5 days), 30 levels of 1400 pass XP (most XP comes from quests). Pass XP: match +10,
win +10, daily trophy +15, correct prediction +5 (NHL+ x1.2). A player at 1.5 hours a day earns
~580 pass XP a day, so the free track ends close to the end of the season.

| Track | Rewards |
|---|---|
| NHL Pass (free) | 120 coins per level, a 3-card pack every 5 levels, «Первый лёд» card at level 30 (since 12.10) |
| NHL Pass+ (NHL+) | 250 coins / +100 XP to the line, a 3-card pack every 5 levels, «Первый лёд» cards at levels 10, 20, 30 |

«Первый лёд» (collection `first_ice`): 12 players, the best default card per slot in each league,
all at OVR 76; black-and-white photo on frosted ice. Tracks differ in the number of season cards,
not in their power. Built by `scripts/build_season_cards.py` (images in data/season_cards).

## NHL+ subscription (1000 ₽ a month, payments not connected: «Доступно позже»)

2500 coins a month, +25 % match coins, +25 % card XP, x2 bonus for 20 matches instead of 15,
8 trophies a day instead of 6 with rare ones 1.5x more often, -15 % in the shop, NHL Pass+,
+20 % pass XP, one free wrong prediction a day, NHL+ badge in the profile.
Admins grant it for tests with /give_plus.

Simulation: with NHL+ the line target arrives about 4 days earlier (1.5 h a day: day ~9 instead
of ~13; 1 h a day: day ~11.6). This is a strong time saver; soften the multipliers if PvP balance
suffers.

## Quests (like Brawl Stars)

Daily: 3 random quests (4 with NHL+), reset 00:00 MSK. Weekly: 5 random quests, reset Monday
00:00 MSK. Mega quests: 3 per NHL Pass season (150 wins → TOTW card, 60 correct predictions →
pack, 400 goals → First Line card). Quests pay NHL Pass XP and a few coins; the pass level now
needs 1400 XP so the 30 levels still take the whole season at 1.5 hours a day. The line target
stays at ~day 13–14 (quest coins ≈ +240 a day).

## Event «NHL vs KHL» motivation

Personal milestones by event points: 200 → 150 coins, 600 → card, 1200 → 300 coins,
2000 → 3-card pack, 3000 → First Line card. The league result is points per active player
(≥ 100 points), so a smaller league can win. At the end (≥ 100 points): winners get 10 single
cards (separate «Одна карточка» packs) + 1000 coins, the other league 5 single cards + 500 coins. Players with 1000+ points also get
a First Line card + 1000 coins (winners) or a card + 500 coins (other league). The top 3 of each
league also get a Team of the Week card + 1000 coins.

## Referral pass («Позови друзей»)

Link `t.me/<bot>?start=r_<user id>`; a friend is attached only to a fresh account (no side yet,
created within 24 h). The friend counts after 5 rewarded ranked matches (friendlies do not
count) and gets a standard pack. Rewards by counted friends, paid once under the inviter's row
lock, notified by the real-sync loop:

| Friends | Reward |
|---|---|
| 1 | 500 coins |
| 2 | standard pack |
| 3 | First Line card |
| 5 | TOTW card + 1000 coins |
| 7 | NHL+ 7 days |
| 10 | Gavin McKenna · NHL Make · +2 (OVR 80) |
| 13 | Cap Hit card |
| 15 | NHL+ 30 days |
| 18 | Cap Hit pack |
| 21 | TOTW card + 3000 coins |
| 25 | Cap Hit pack + Cap Hit card |
| 30 | Matthew Maggio · NHL Make · +5 (OVR 83) + NHL+ 30 days + 5000 coins |

## Card points «очки карт» (Brawl Stars trophies; code name `trophies`)

Every card of the line earns its own trophies in rewarded ranked matches (friendlies and
limited matches do not change them). Max 1000 per card. The player's trophies are the sum over
all cards; the leaderboard, profile and menu show this sum. Elo stays hidden and is only used
for matchmaking.

| Card points | Win | Loss (OT/SO loss = half) |
|---|---|---|
| 0–49 | +10 | 0 |
| 50–99 | +10 | −1 |
| 100–199 | +9 | −2 |
| 200–299 | +9 | −3 |
| 300–399 | +8 | −4 |
| 400–499 | +8 | −5 |
| 500–599 | +7 | −6 |
| 600–699 | +6 | −7 |
| 700–799 | +5 | −8 |
| 800–899 | +4 | −9 |
| 900–1000 | +3 | −10 |

A card settles where win × winrate = loss × (1 − winrate): ~550 at 50 %, ~700 at 60 %,
~850 at 70 %; 1000 needs 77 %+. After every NHL Pass season each card loses 20 % of its
trophies, paid 1 coin per trophy (a line of six 500-trophy cards → 600 coins), once per
player and season (reward_grants `trophy_reset:<season>`).

## Card trades (trade rooms)

«Обмены» tab (/trades): «Новый обмен» → the partner's Telegram ID (shown in the profile) →
the partner accepts or declines the invitation → in the room both add or remove their cards
(up to 5 each, several mid cards for one top card is fine) and can chat («Написать в чат»: the
next text messages are relayed to the partner, last lines shown in the room) → both press
«Подтвердить обмен» and the cards change hands; any change of cards removes both
confirmations; either player can close the room. Rooms expire 24 h after the last activity.
A card is tradable once its owner has played 30 matches since getting it
(`user_cards.acquired_matches`); the new owner waits again. Not tradable: cards in the line and
NHL Make. No daily limit. Level and XP move with the card, card points reset to 0. Every rule
is checked again under row locks at the swap.

## Clans

Constants: `CLAN_*` in `game/economy.py`. Creating a clan costs 2000 coins (about a week of play for a
usual player), up to 20 members. Points of a rewarded ranked or tournament match: win vs a person 3,
loss vs a person 1, win vs a bot 1, loss vs a bot 0; nothing against a member of the same clan, so a
clan cannot farm itself. A member is paid only with at least 15 own points in the season (5 wins
against people) and only if still in the clan at the end; joining stops the last 24 hours, and a
player who left waits 24 hours, so nobody hops into the winner for the prize.

| Place | Every counted member |
|---|---|
| 1 | 5000 coins + a TOTW card to choose + FACEOFF+ 7 days + exclusive Elite Hedman (87 OVR) |
| 2–3 | 3000 coins + a card up to 75 to choose + exclusive Elite Bratt (86 OVR) |
| 4–10 | 1500 coins + a card up to 74 to choose + exclusive Elite Poturalski (85 OVR) |
| other clans with 150+ points | 500 coins |

First season «Новогодний кубок кланов»: 01.01 00:00 – 01.02 00:00 MSK, with the release of clans (`CLAN_SEASONS`); the next
seasons are added to that tuple.

## «Neon Coast: Большой куш» (07.11 16:00 – 20.11 00:00 MSK, 12 days)

Constants: `NEON_*` in `game/economy.py`. Calibrated on ~20 players a day: a usual one plays
1–3 matches, an active one 8–10, about 5 on average with 2–3 wins. With the stars and arrests a
win averages ~16 cash, contracts ~15 a day: a usual player launders ~40 a day (~480 in the event),
an active one ~100 (~1 200), the server ~1 100 a day (~13 500).

| Win with stars | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| dirty cash | 10 | 12 | 15 | 20 | 25 | 30 |

A loss with 3+ stars burns half the dirty cash. Bots lift the stars to 3 at most.

| Shared goal (server laundered) | Expected | Every participant (30+ own) |
|---|---|---|
| 1 000 | day 1 | 500 coins |
| 3 500 | day 3–4 | Rare pack |
| 6 500 | day 6 | a card up to 75 to choose |
| 9 000 | day 8 (by the end with a third fewer players too) | Sunset 81 to choose |

Shop (clean cash): Sunset 81 — 250 (a usual player, once), Night Drive 81 — 400, Loading Screen 82 —
600 (active players), 300 coins — 40, +500 line XP — 30. Mission Map (Aho 82) for 25 of ~37
contracts. Top by laundered: 1 — Eichel 82 (the one card of the server), 2–3 — a Tkachuk 82 to
choose, 4–10 — 1000 coins.
