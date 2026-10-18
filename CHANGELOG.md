# Changelog

All notable user-visible changes are recorded here.

## Unreleased
- All★Star «Переезд из ICE Cards» (03.11–16.11 MSK, economy.ALLSTAR_*): a player gives an ICE Cards card to our ICE account and files a claim in the bot (rarity, player and OVR) — number AS-0001 and the instruction. A moderator (ADMIN_IDS + MIGRATION_MOD_IDS) accepts or rejects it in /allstar_queue; the player chooses an All★Star card among the ones of the tier he does not own yet (legendary → U23 Stars, chromatic → Ural Stars, 98–99 → RUS or World Stars; all owned → one tier lower, then 2000 coins). Limits: 3 accepted claims (one 98–99), 3 open at once, 48 h to decide; the card comes after 5 rewarded ranked matches (by itself when the 5th is played). Statuses in the profile and «Мои заявки», moderators' digest every 10 minutes, /allstar_stats, a log of every decision. 12 untradable All★Star cards (data/allstar_cards.json, imported on every start), never in packs or the shop. Announcements to players, the chat and the channel at the start and two days before the end.
- Simpler main menu: 9 buttons instead of 27 (Найти соперника, Состав, Коллекция, Задания, Магазин, one current event, Играть ещё, Рейтинги, Ещё…; «Обучение» for newcomers). Nothing is removed: «Задания» holds quests, squad building challenges and achievements; «Играть ещё» — a friendly match, the road to the Hall of Fame, creator tournaments, every running event, the match history; «Ещё…» — profile, trades, creators, friends, socials, rules, support, documents; the shop gets FACEOFF Pass, FACEOFF+, credits, themes and promo codes. The menu shows one hint «Сейчас: …» with the next step: an empty slot in the line, a card to choose, the daily gift, the daily quests left, or a match.
- Admin /stats [days]: players (total, new, came in, played), finished matches by mode, matches with bots, coins given and spent with their main sources, creators, tournaments and giveaways — a picture and the numbers.
- Launch post of the creators section (picture in the Creators green): to every player, the chat and the channel right after the release.
- Official creators (menu button «Креаторы», /creators): a hub with tournaments, giveaways and the creators of the month; creator pages with «Поддержать». A player with 10+ matches applies with his channel and its number of subscribers (12000, 12 000, 12к, 2 млн); admins approve or decline with buttons; the creator gets a panel (/creator) with his stats, a link that makes newcomers his fans, a post for his channel.
- Creator tournaments: single elimination for 8/16/32, free entry, made in three buttons (size, line rule: open / up to OVR 75 / only NHL / only KHL, start time). Check-in 15 minutes before the start, the line is frozen; matches are the same as the ladder and start by themselves; a bracket picture, walkovers after 5 minutes, posts for the channel before and after. Prizes paid by the game: 1st place of 8+ players — a Team of the Week card to choose.
- Creator giveaways: prizes from the game (coins, cards up to 74/75, a TOTW card) or the creator's own coins and cards, held by the bot until the draw (what nobody wins goes back); the creator never takes part in his own giveaway; winners are drawn at the end, get a message and the prize at once; the creator gets the result post for his channel.
- The creator's exclusive card goes only to the creator himself (never a prize); creators get the interface theme «Креатор» (green rings and the creator mark on every screen).
- «Поддержи креатора»: matches of a creator's fans bring him monthly points; the top 3 creators and the winner's most active fans are rewarded on the 1st.
- Card Studio: template «Creators · Green» (minimal green, creator mark, the creator's handle on a pill) for the exclusive creator cards; logo brand/creator_mark.svg.
- Announcements go only to accounts that existed when the post started: newcomers no longer get all old posts after every restart.
- Tutorial (game/tutorial.py, /tutorial, menu button «Обучение · шаг N из 5»): first match (100 coins), daily gift (100), a new card in the line (150), a squad building challenge (150), a card upgrade (a choice up to 74). Each step is checked against what the player really did, rewards once, steps in order; «Пропустить обучение» at every step hides it for good. Suggested on the side choice screen; offered to players who joined from 14.10 or have played fewer than 10 matches.
- After a promo code: the card goes straight into the line (its own position first) when it is stronger there, the screen shows the card and a big «Сыграть первый матч» button with the first win bonus. First win of a new player in a match with a rating (not a friendly): 500 coins and a card to choose up to 72, once (economy.FIRST_WIN_REWARD, shown in the match result).
- Menu button «Промокоды»: the next text message is taken as a code (10 minutes). Code ZHAR97 for the post in @zharrikk's channel, own counter of 100 activations, the same Zharovsky Promo card.
- Promo codes of bloggers (game/promo.py): link t.me/nhlplay_bot?start=p_<CODE> or /promo <CODE> gives the blogger's Promo card once per account, up to the code's activation limit (counter under a row lock); a new player who opens the link first gets the card right after the side choice. Admin /promo_stats shows activations and links. First code ZHARRIKK (@zharrikk): Alexander Zharovsky, Promo 74 RW, 100 activations. Collection Promo (Card Studio template «Promo · Sunset»), untradable.
- Alexander Zharovsky (exclusive of «Земля Салавата») got his photo instead of the placeholder, on all 6 levels.
- «Неделя подарков» 13.10 12:00 – 19.10 MSK: a gift in the shop every day, known in advance and taken only on its day: 1000 coins, 3 cards to choose up to 70, a card up to 74, 300 FACEOFF Pass XP, 1500 coins, a card up to 75, a TOTW card. Post to every player at 13.10 12:00 MSK (announce posts can now wait for a set time).
- FACEOFF Pass stronger: a level needs 800 XP instead of 1400 (earned XP counts, levels jump up at once). Free track: 120 coins a level instead of 80, «3 карты на выбор» every 5 levels instead of one card. Pass+: a TOTW card at level 1 (4 TOTW a season), 10 choices up to 75 instead of 74, 500 coins and +300 XP to the line instead of 300 / +150; 17 cards a season.
- Coin prices recalculated for real play (3–10 matches a day, not 33), income unchanged: choices 250 / 600 (3 cards) / 1200 (72) / 2500 (74) / 4000 (75) instead of 380 / 1000 / 2500 / 5000 / 9000; cards of the day −40…50 % (75: 2500 instead of 4800); upgrades +1…+5 250 / 450 / 700 / 1100 / 1600 instead of 400 / 700 / 1100 / 1700 / 2500.
- Shop promo 12.10–18.10: a Team of the Week · Week 02 card to choose for 5000 coins (was 12 000 at launch), at most 2 per player (button and line in the shop).
- Team of the Week · Week 02 (5–11.10): 6 NHL (Lafrenière, Matthews, Nylander, Makar, Gostisbehere, Oettinger) and 6 KHL (Nizameev, L. Johnson, Poltapov, Kaldis, Kostenko, Dorozhko) cards, OVR 75–77 like week 01, in the same TOTW collection; channel post pictures by scripts/render_totw_post.py.
- Matches twice as fast (about a minute): 8 s to choose a tactic instead of 15, live events every 0.75 s instead of 1.5; still 4 tactic choices. Anti-autoclicker limits on matches per 3 h / per day doubled to match (140 / 440).
- Anti-autoclicker: the «matches without a tactic» check needs 15 such matches in a row instead of 6 (live players who just watch were flagged too often).
- Nightly encrypted database backups (GitHub Actions, kept 30 days); setup in docs/DEPLOY_RAILWAY.md.
- «Сборки» (squad building challenges, game/sbc.py, /sbc and a menu button): hand in usual cards that meet the conditions and get a known reward; 9 challenges (once / daily / weekly): daily ones give cards up to 75, weekly ones hand those in for TOTW, Первый лёд and Prediction Pass cards (76–79); autofill takes the cheapest fitting cards (never from the line or an open trade), the player sees them and confirms; paid once per period via grant_once. Weekend sale 09.10–12.10 MSK: −30 % on cards of the day and choices for coins, −25 % on upgrades (economy.SALES, game/sales.py); new choice «до 73».
- Economy fixes 08.10 (no chance anywhere, predictions closed): the daily gift is a weekly calendar (the same gift for everyone, shown in advance); every choice shows the whole list (no more 3 random cards), a free choice of usual cards goes up to the weakest card of the line + 1 (at most FREE_PICK_SOFT_CAP 72); the mega quest «Угадай 60 исходов» became «25 побед в ОТ/буллитах» (migration 0023 switches open rows and recounts progress from the season start); FACEOFF+ coins pro rata to the days granted (7 days = 1166, not 5000); referrals and Team of the Week count only games with people, not with bots; matchmaking pairs by hidden rating (gap 100 + 15 per second of waiting) and newcomers (<20 games) with newcomers for the first 45 s, then a bot of the player's strength; scripts/economy_sim.py rewritten for the current rules.
- Added the standalone Hockey Card Studio with 11 NHL/KHL themes, player presets and local PNG/ZIP export.
- Card Studio: new collection «Bashkortostan · Salavat» — flag of Bashkortostan with the kurai flower, the Salavat Yulaev monument above the Belaya, Bashkir ornament.
- Card Studio: collection Transfers (template «Transfers · Window 26/27»): the card is cut diagonally, the old club in grey and crossed out, the new club in its colour, a lime arrow and «NEW SIGNING»; field «Прежний клуб» for the club the player left.
- Transfers can be obtained: «Трансферные сборки» (own list in «Сборки», button «Трансферы»): hand in 3 usual cards of the player's old club, get his Transfers card, once each (13 challenges). A free Transfers card in the shop for every player, once (12.10–26.10): the card is fixed per player and shown before taking it. Post to every player with the collection picture (data/announce/transfers.jpg).
- Collection Transfers (13 cards, OVR 72–76): KHL Sokolov and Zernov (Ak Bars), Popugaev (Severstal), Yaremchuk (Sibir), Sawchuk (CSKA), Dyblenko and Yusupov (Torpedo); NHL Marchenko, Wood, Merzlikins (Toronto), Goyette (Philadelphia), Stastney (Pittsburgh), Struble (Nashville). Players without a photo (Zernov, Yaremchuk, Dyblenko, Yusupov) have the placeholder.
- Card Studio: «Эксклюзив с огнём» option for any collection (flames, embers, EXCLUSIVE pill, orange frame).
- Interface theme «Башкортостан»: flag ribbon with the kurai in the corner, the Salavat Yulaev monument and Bashkir ornament below every screen (art from scripts/render_bs_theme.cjs). Paid; granted by the upcoming «Земля Салавата» bundle, not obtainable yet. Themes screen lays samples out two per row; bundle names keep their capitals.
- Bundle «Земля Салавата» (500 ₽, on sale 12.10–30.11, «Доступно позже» until payments): exclusive fire cards Andrei Vasilevskiy 78 (G) and Alexander Zharovsky 77 (untradable, collection bashkortostan_exclusive), the «Башкортостан» theme and 5000 coins; given with /bs_bundle by Telegram id 719227130 only.
- «Земля Салавата» is sold by hand before payments: shown in the shop, «Купить» opens a chat with @IMAGOD3 with «Привет. Хочу купить башкирский бандл!» typed in.
- Event «Земля Салавата» (11.10–30.11): Marat Khusnutdinov 77 (Boston, untradable) for 25 rewarded wins; menu button, own screen with progress and the card, /salavat.
- Announcements: the event post, then 5 minutes later the bundle post, to every player and once to the chat and the channel (sent on the next bot start).
- «Путь в Зал славы»: career points (every card point ever won, never lost; backfilled from match history, migration 0018), 29 steps to 100 000 with ranks Дворовый лёд → Зал славы, 6 exclusive untradable Platinum Ice cards (73–79), steps passed before the road are paid on the first claim. Leaderboards: card points / career / per card (button on the card). Haunted Ice OVR −2 (72–75, legend 77).
- Trades: «Ссылка для обмена» (t.me/...?start=tr_<id>) opens the room for both at once, no Telegram ID needed; step-by-step «Как обменяться» on the trades tab. Halloween menu button only from the event start (18.10).
- Halloween event «Haunted Ice: Туман над ареной» (18.10–02.11): 3 acts with a server-wide boss (illustrated: ghost goalie, witch trio, headless rider; final night Fog King), boss fights vs a boss team (no rating, candles x2, 10/day), candles track, daily chest, act rewards as single cards, 31.10 damage leaderboard (top 10 — Hellebuyck 79). Collection Haunted Ice (6 NHL + 6 KHL players, one per position in each league) + legend Hellebuyck; no duplicates, no trading until 02.11. Migration 0017 (event_damage). Menu button «Хэллоуин» replaces NHL vs KHL from 16.10.
- Event collections: TRADE_LOCKED_UNTIL (no trading until the event ends, e.g. Haunted Ice until 02.11) and NO_DUPLICATE_COLLECTIONS (card rewards never repeat an owned card; fully collected → 3-card pack).
- NHL vs KHL result rewards raised: winners 10 single cards + 1000 coins, other league 5 single cards + 500; 1000+ points bonus (First Line + 1000 / card + 500); top 3 of each league a TOTW card + 1000 coins.
- Team of the Week cards in coin packs: 3 % per card (not the guaranteed one), ~8.7 % per 3-card pack.
- Paid Cap Hit pack (250 ₽, on sale 19.10–02.11, «Доступно позже» until payments): 5 cards, guaranteed Cap Hit + TOTW/default/extra Cap Hit; admin /give_pack. NHL Make cards now say «MADE BY FUCKPHYSICS».
- Collections NHL Make (McKenna, Maggio, OVR 78; referral pass) and Cap Hit (14 top-paid NHL/KHL players, OVR 74–79, falling-money card; trophy «Золотой контракт» 0.3 %).

- NHL Pass (free) and NHL Pass+ tracks, season 1 «Первый лёд» with 12 exclusive OVR 76 cards (migration 0004); NHL+ subscription perks implemented, purchase shows «Доступно позже» (1000 ₽); admin /give_plus. Catalog is upserted on every start.

- Prediction Pass (free): real NHL/KHL games synced every 10 minutes (NHL API, Flashscore for KHL), club logos as custom emoji on buttons (set nhlrevival_clubs_by_nhlplay_bot), +2/-3 scoring, 5 pass levels, admin /real_open and /real_result. Migration 0003.
- Daily trophies for the first 6 wins of the day with rarities up to First Line and Team of the Week cards.
- Team of the Week: weekly top 3 by ranked wins receive a TOTW card. Every collection can now be earned in game (docs/ECONOMY.md).

- Economy v2 (docs/ECONOMY.md): lower match coins, card XP gate for upgrades (migration 0002), daily x2 bonus for the first 15 matches, no hard daily cap, single-card purchase (380) next to the 3-card pack (1000), every 9th pack card guaranteed 70+ for the weakest slot, upgrade costs 400–2500. Product prices now follow economy.py on every start.

- New monochrome screen design: images are covers with the key numbers (menu, profile, rating, history, event, rules, packs, challenge, match board, card, lineup), Inter typeface, no accent colour; caption keeps the full text.

- Fix missing renders on collection pages, player selection, start/menu and pack inventory; collection shows six card images per page.

- Optional closed-test allowlist checked before user creation for all commands and callbacks.

- Dynamic lineup, card, pack-opening, profile, event, leaderboard, history and match images.
- Compact assets reuse existing NHL/KHL cards at the owned upgrade level; missing files use a placeholder.
- Renders live in memory only, are released after upload (also on failure), and fall back to text.
- Short Russian messages and plain keyboard labels; historical match boards remain intact.


## 0.1.0 — 2026-10-04 (MVP)

### Added

- Telegram bot (aiogram 3.31) with Russian interface: `/start`, side choice NHL/KHL, free starter
  line of 6 cards, lineup editing, collection, card upgrades and quick sell, packs.
- PvP matches of about 2 minutes: 4 segments, hidden simultaneous tactics, timeout fallback,
  one live board message per player; random queue and friend challenge links.
- Deterministic match simulator with penalties, power play, empty net, 3-on-3 overtime and
  shootout; CLI for single matches, statistics and replays.
- Coins, Elo rating, leaderboard, match history, launch event "First Line: NHL vs KHL" with
  personal tasks and side score, free standard pack after 3 finished matches.
- Admin commands: user info, give card/coins, set balance, stop/start matchmaking, cancel match,
  replay, broadcast, error journal.
- PostgreSQL schema with Alembic migration 0001, idempotent rewards and purchases, restart recovery.
- Card catalog: 192 NHL + 132 KHL Default cards and 30 First Line / TOTW / Prediction Pass cards.
- Dockerfile and Railway configuration; structured JSON logs without secrets.

### Security

- Secrets only in environment variables; tokens and DB passwords are masked in logs.
