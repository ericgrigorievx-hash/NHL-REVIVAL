# Architecture

## Purpose

Text Telegram bot for collecting real NHL/KHL hockey cards and playing ~2-minute PvP matches
with hidden tactic choices. Out of scope for the MVP: Mini App and payments.

## Components and call direction

```
Telegram ──► bot/ (aiogram handlers, keyboards, texts, notifier)
                 │ calls
                 ▼
             game/ (services: users, cards, packs, matchmaking, matches, rewards, events,
                    admin, stats; MatchRunner background loop)
                 │ uses                      │ uses
                 ▼                           ▼
             db/ (SQLAlchemy models)      sim/ (pure simulator, no I/O)
                 │
                 ▼
             PostgreSQL (schema via migrations/ — Alembic)
```

- `sim/` never imports `game/`, `db/` or `bot/`. It runs standalone (`python -m hockey_bot.sim`).
- `game/` never imports aiogram. It talks to Telegram only through the `Notifier` protocol
  implemented by `bot/notifier.py`.
- `bot/` contains no business rules: it parses input, calls a service, renders the result.

Entry points: `python -m hockey_bot` (bot), `python -m hockey_bot.tools.sync` (catalog),
`alembic upgrade head` (schema), `python -m hockey_bot.sim` (simulator CLI).

## Card authoring tool

`card-studio/` is a standalone local-first browser application for composing and exporting
NHL/KHL card artwork. Its distributable files live in `card-studio/dist/` and require no build
step, backend, database or secrets. The editor is not imported by the bot and is not part of
the Railway runtime; its output can be prepared separately for catalog and render-asset flows.

## Statistics API (read-only)

Personal «Год на льду» opens on 12 December 2026 at 00:00 MSK, lives at `/year/2026` and reads `/api/year/2026` via POST. The server
verifies Telegram Mini App `initData` against `BOT_TOKEN`, resolves the requesting user and
returns only that user's recap. `game/wrapped.py` computes it from finished match rows using
Moscow calendar-year boundaries; current profile totals are not annual totals. Cancelled
matches are excluded. The recap includes first match, top opponents and peak month from the
stored finish times. The profile button uses `PUBLIC_URL` and is absent when it is unset.
No annual data is persisted or granted as a reward. The earlier game databases are separate
and are not queried by this feature.

The bot's web server (`bot/web.py`, port `PORT`) serves `/api/admin/report` (GET, `since` in
MSK as for `/ad`, optional `cost`: the `/stats` day report and the `/ad` report as JSON) and
`/api/admin/sql` (POST `{"sql": "..."}`), only when `STATS_API_TOKEN` is set and only with
`Authorization: Bearer <token>` (anything else gets 404). SQL runs through
`game/stats.readonly_sql`: one statement, a `READ ONLY` transaction that is always rolled back,
a 15 s timeout, at most 1000 rows. It is for the owner's tools (and an assistant with the token
in its environment); rotate the token in the Railway variables to cut access.

## Seasonal interface dressing

`game/themes.seasonal_theme` defines the public New Year window (12 December 2026 through
7 January 2027, Moscow dates). `bot/rendering.theme` applies that dressing before the stored
`users.theme` choice, so every player sees it during the event without changing theme ownership
or stored preferences. `bot/rendering._dress_newyear` draws its ornaments directly on screen
images; loading frames use the same effective theme. On 8 January the stored choice becomes
visible again automatically. Theme previews and tests can explicitly override the effective theme.
The holiday treatment is predominantly white snow with red Santa hats and one decorated tree;
its drawing is masked to the empty screen background so it does not cover UI text or cards.

## Match lifecycle

Each match row stores `phase` (`decide` → `playback` → `decide` … → `done`), `stage`
(increments on every new decision phase) and `phase_deadline`.

1. `decide`: both players press a tactic button. Callback data = `match_id:stage:tactic`.
   The server checks participant, `status`, `phase`, `stage`; the decision is inserted with
   primary key `(match_id, segment_index, side)`, so a second press is rejected.
   When both decided, the deadline is set to now.
2. When the deadline passes, the runner locks the row (`FOR UPDATE SKIP LOCKED`), fills
   missing decisions with the previous tactic (or balance), simulates the segment with
   `seed`, stores `match_segments` and switches to `playback`.
3. `playback`: events are revealed gradually until the end of the ~30 s slot
   (board edited every 5 s). Then the next `decide` starts or the match is finalized.
4. Finalization (same transaction): stats, Elo, coins, event points, tasks, free pack.

Timers live only in PostgreSQL, so after a restart the runner simply continues overdue matches.
Matches older than 15 minutes are cancelled automatically (no rewards).

## Simulator

`sim/engine.py`, version `ENGINE_VERSION`. 15 one-minute ticks per segment. Per tick:
penalties, then both teams attack in random order (Poisson shots, goal probability from
attack/defense ratio, shooter, goalie, tactic matrix, manpower), fatigue, penalty expiry.
Tactic matrix is a rock-paper-scissors cycle (pressure > balance > defense > pressure).
RNG per segment = SHA-256(engine version, seed, segment index), so any match is reproducible
from `seed + lineups + tactics` (`/replay`, `python -m hockey_bot.sim replay`).
Changing balance constants must bump `ENGINE_VERSION`.

## Data

Main tables: `users`, `card_templates` (catalog), `user_cards`, `lineup_slots`,
`coin_ledger`, `reward_grants`, `packs`, `mm_queue`, `challenges`, `matches`,
`match_decisions`, `match_segments`, `game_events`, `event_points`, `event_task_progress`,
`app_settings`, `admin_actions`, `error_log`, `broadcasts`; prepared for week 2: `products`,
`purchases`, `subscriptions`, `totw_weeks`.

Idempotency (protection from double rewards/charges):

| What | Guard |
|---|---|
| coins | `coin_ledger UNIQUE(user_id, source_key)` + user row lock + `CHECK coins >= 0` |
| one-time rewards | `reward_grants UNIQUE(user_id, source_key)` (`starter_line`, `match:N`, tasks) |
| packs | `packs UNIQUE(user_id, source_key)`; opening under row lock, status check |
| purchases | `purchases UNIQUE(idempotency_key)` from a one-time key in the button |
| event points | `event_points UNIQUE(event_code, user_id, source_key)` |
| decisions | `match_decisions PRIMARY KEY(match_id, segment_index, side)` |

Card catalog: `data/catalog.json` is generated by `python -m hockey_bot.catalog.build` from
the original Hockey Card Studio exports (read-only). NHL from the main Default archive, KHL
only from the updated KHL archive, First Line / TOTW / Prediction Pass from the events archive.

Personal data: Telegram user id and first name (for the board and leaderboard). Logs contain
only internal ids; tokens and DB passwords are masked (`logging_setup.redact`).
Backups: Railway PostgreSQL backups (enable in the Railway dashboard).

## External services

| Service | Purpose | Variables | Cost | On failure |
|---|---|---|---|---|
| Telegram Bot API | interface | `BOT_TOKEN` | free | polling retries automatically |
| Railway | hosting + PostgreSQL | `DATABASE_URL` | Hobby: $5/month incl. $5 usage | restart policy ON_FAILURE |

## Key decisions (2026-10-04)

- Long polling instead of webhooks: no domain/HTTPS needed, one worker on Railway.
- Timers in the database instead of in-memory tasks: restart-safe, multi-process-safe.
- Segment-level simulation with hidden simultaneous tactics: fits 2 minutes and Telegram limits.
- Fixed 30 s slots: the match lasts about 2 minutes even if both players choose instantly.
- Friendly matches give no rating and half coins; daily caps limit farming.

## Risks and limitations

- One bot process assumed for the in-memory callback throttle.
- Telegram edit limits: ~1 edit per 5 s per chat per match; many parallel matches are fine,
  but a broadcast during peak load can hit global limits (broadcast sends ~20 msg/s).
- Event points rely on users' honesty in friendly matches (caps reduce abuse).
- Balance constants are tuned on synthetic and catalog lineups; real player behaviour may differ.

## Telegram presentation

`bot/rendering.py` uses Pillow to render current service results. `bot/presentation.py`
handles photo/text navigation, captions and native inline keyboards. The notifier edits
one live photo board per participant, using only the already revealed match text.
Two worker threads at most render concurrently; the event loop keeps handling decisions.
Images are JPEG bytes in memory, never temporary disk files or a persistent render cache.
Upload buffers are cleared in `finally`, including rejected/cancelled sends. Saved card
thumbnails and fonts are permanent source assets, not temporary renders.

`scripts/prepare_render_assets.py <session-assets-directory>` reads the catalog's archive
references and produces `data/render_cards/` (ignored by Git, included in Docker uploads).
All six levels are copied from existing exports, resized proportionally; missing assets
use a minimal name/OVR placeholder. No schema, simulation or economy changes.
Pillow is the only new runtime dependency. Inter (SIL OFL 1.1) is bundled for Latin and Cyrillic text; Termina Black is used only for large numerals. Covers are monochrome (no accent colour) and show the key numbers of a screen; the caption keeps the full text.

Telegram photo captions are capped at 1024 UTF-16 units. Normal screens preserve their
full plain text; oversized captions retain the title and latest decisions/rewards. Full
screen text is still drawn in the image. Images cannot follow device Dynamic Type.
Photo-to-text navigation removes the obsolete photo after sending the new screen;
final match boards are deliberately preserved. Telegram-hosted sent images are not
deleted by server-buffer cleanup. Existing text boards are upgraded by editMessageMedia.

## Closed testing

`ALLOWED_TG_IDS` limits private-message and callback access before loading/creating users.
Admins do not bypass the list. An empty explicit value denies everyone; deleting the
variable reopens access. Invalid values fail startup. No user rows are banned or deleted.

Collection commands, pagination and post-sale returns all pass the current six-card page to the renderer. Player replacement candidates, welcome, starter lineup, main menu and pack inventory also render through the shared presentation layer.

Shared `show()` now renders by default so new game screens cannot silently remain text-only. Explicit `visual=None` is reserved for intentional text-only messages; render failures still retain the text fallback. Rules, matchmaking and challenge screens use this path too.

## Official creators

Bloggers with a channel apply from the hub (menu → «Креаторы»): a channel link and a few words.
Every admin gets the application as a picture with «Одобрить» / «Отклонить»; the row is locked,
so the first decision wins. Services: `game/creators.py` (applications, support, month results),
`game/tournaments.py`, `game/giveaways.py`; screens: `bot/handlers/creators.py`,
`bot/creator_texts.py`, `bot/creator_keyboards.py`, covers in `bot/rendering_creators.py`.

- Tournaments: single elimination for 8/16/32, free entry, prizes paid by the game
  (`economy.TOURNAMENT_PRIZES`, by the number of players who really started). Check-in
  15 minutes before the start freezes each line (`tournament_entries.lineup`); seeding by hidden
  rating, byes for the top seeds. Games are normal matches of mode `tournament` (rating, card
  points, coins, quests like the ladder). `MatchRunner.process_creators` (once a second) moves
  tournaments through check-in and start and starts ready games; a player busy elsewhere for
  5 minutes loses by walkover. `rewards.finalize_match` advances the bracket in the same
  transaction, before any player row is locked (tournament row first, then players — the same
  order as the runner, so no deadlock). A stuck match is replayed once, then the higher seed wins.
- Giveaways: a prize from `economy.GIVEAWAY_PRIZES` (paid by the game) or the creator's own
  coins / tradable cards. Own prizes are taken at creation: coins with `change_coins`
  (`gw:<id>:hold`), cards moved to a hidden escrow bot account (`giveaways.ESCROW_TG_ID`, below
  the boss ids so never an opponent), like a trade (points reset, open trades cancelled). Winners
  are drawn with `secrets.SystemRandom` when the giveaway ends and paid at once (`gw:<id>`);
  what nobody won goes back to the creator (only what the ledger shows as held). The creator
  never takes part in his own giveaway.
- «Поддержи креатора»: rewarded ranked/tournament matches of a supporter add `creator_points`
  for the Moscow month; on the 1st the runner pays the top 3 creators and the winner's most
  active fans once (`app_settings` marker `creators:settled:<month>`).
- Notices: background results (check-in, next game, elimination, prizes, decisions) are rows of
  `notices` written in the transaction that made them and sent by the runner
  (`TelegramNotifier.send_notices`), so a restart loses none.
- The creator card is a `creator` collection card (Card Studio template «Creators · Green»,
  `card-studio/dist/creator.js`, logo `brand/creator_mark.svg`), bound by `/creator_card`,
  which gives it to the creator himself once. It is never a prize and cannot be traded or put
  into a giveaway. Creators also get the interface theme «Креатор» (art from
  `scripts/render_creator_theme.py`).

## «Топ дня» по матчам

`game/dayrace.py` counts matches per Moscow day in `daily_matches` (day, user_id, matches,
reached_at). `rewards.finalize_match` calls `dayrace.on_match` for a granted (rewarded),
non-friendly match that lasted `economy.RACE_MIN_MATCH_SECONDS`. A transaction-level advisory
lock per day (`pg_advisory_xact_lock(7_700_000_000 + day ordinal)`) serialises the counter and
the leader check; ties go to the earlier `reached_at`. A new leader is stored in `app_settings`
(`race:leader:<day>`) and written to `race_events` (user ids without foreign keys: no row locks
on other players inside finalize, so no deadlock with the players' row locks).
`bot/dayrace.py` `RaceSync` (every 15 s) posts the current leader to `RACE_CHAT` at most once per
`RACE_CHAT_COOLDOWN_MINUTES` (30) and sends personal notices to the top-`RACE_DM_TOP` (5) with at
least `economy.RACE_MIN_MATCHES` (`users.race_notify`, `users.race_notified_at` cooldown
`RACE_DM_COOLDOWN_MINUTES` (60), at most `RACE_DM_DAILY` (3) a day per player counted in
`app_settings` `race:dms:<day>`, a pause between messages, 403 skipped). Neither the post nor the
notices go out in the quiet hours `RACE_QUIET_FROM_MSK`–`RACE_QUIET_TO_MSK`; admins are never the
announced leader. `dayrace.on_match` runs last in `finalize_match`, after every other row lock. `ChatTopSync` pays the top-3 by matches at 00:00 MSK through
`dayrace.finish` (same `chattop_done:<day>` marker, paid once). The old message top and the
message events stay in the code behind `economy.CHAT_MESSAGE_TOP` / `CHAT_MESSAGE_EVENTS`.

## Main menu

`keyboards.main_menu` keeps nine buttons: play, the line, the collection, «Задания», the shop, one
event (`keyboards._event_buttons`: running events first, Halloween first among them, NHL vs KHL last), «Играть ещё»,
the ratings and «Ещё…». The sections (`play_more`, `tasks_menu`, `more_menu`, MenuCb actions
`play_more` / `tasks` / `more`, handler `common.on_section`) and the bottom rows of the shop hold
every other screen; their callbacks did not change. `game/nextstep.hint` picks the one line
«Сейчас: …» of the menu (empty slot → card to choose → daily gift → daily quests → a match); it only
reads.

## Sales by hand

Until the payment provider is on, fixed-content offers are sold by one seller
(`economy.BS_BUNDLE_SELLER`): «Купить» is a URL button to his chat with
`economy.SELLER_TEXTS[code]` typed in (`keyboards.seller_url_for`), and the seller or an admin gives
the goods with a command (`build_giver_router`, filtered by `BS_BUNDLE_GIVER_TG_ID`, is included
before the admin router): `/bs_bundle`, `/hw_bundle`, `/give_pass`, `/starter`. Each goes through
`game/admin.py` with an audit row and is idempotent (`grant_once`). FACEOFF Pass+ bought alone is
the grant `passplus:<season>`; `nhlpass.paid_track` opens the paid track for it or for FACEOFF+,
and `pending`, `claim` and `view` use it. The paid track gives no coins.

«Пак Global Series» (`game/gseries.py`) sells the three exclusive cards of the `global_series`
collection (`economy.GS_CARDS`, built by `scripts/build_global_series_cards.py`) by hand: the seller's
/gs_pack (and the admin's) calls `admin.give_gs_pack`, which locks the user and gives one random card
the player lacks under the key `gspack:<card>` (in `PAID_GRANT_PREFIXES`), so no card is given twice;
with all three it raises GameError. `shop._offers_for` shows the offer and the offer screen re-checks
it while a card is missing. The notice `gs_pack` is the card picture with a caption
(`TelegramNotifier._staff_card` with its own text).

«Стартовый набор» (`game/starter.py`) is for the first purchase only: `bought_before` looks for a
grant under `economy.PAID_GRANT_PREFIXES` (bundles, Pass+, the set itself) or a paid purchase.
`shop.view` puts the offer first while the player is a first buyer; the offer screen re-checks it
on every press and `admin.give_starter` refuses an account that bought before. Under /admin a
button asks for the player with a ForceReply; the reply to that exact message gives the set (no
stored state). The set's Elite pack is opened at once through `coinpacks.open_pack(free=True)`. Its exclusive card
(collection `tots_exclusive`) is drawn by `scripts/render_tots_exclusive.py` from the levels of a
TOTS Rebirth card, since the template itself is not in the repository.
## Packs with chances and the daily cup

`game/coinpacks.py` opens a pack for coins in one transaction under the player's row lock: the
price is charged with the button's one-time key (`cpack:<user>:<key>`), each card is a roll of
the tier by `economy.COIN_PACKS[kind]["odds"]`, then a card of `economy.PACK_TIERS[tier]`;
`users.pack_pity` makes the PACK_PITY_EVERY-th pack without an elite card elite. Screen and
purchase: `bot/handlers/coinpacks.py` (`CPackCb`).

The daily FACEOFF cup is a `tournaments` row of kind `daily` without a creator (migration 0029:
`creator_id` nullable, `kind`, `reminded_at`, a partial unique index on `starts_at` for daily
cups). `tournaments.tick` calls `ensure_daily` (insert … on conflict do nothing) and sends
`t_remind` to unconfirmed entrants DAILY_TOURNAMENT_REMIND_MINUTES before the start; `_finish`
pays `DAILY_TOURNAMENT_PRIZES` by the number of players who started (`prize_table(players, "daily")`)
and skips the host reward and report.

`game/hunt.py` («Охота за элитой»): tokens in `hunt_tokens` (one row per player, upserted), every
grant keyed with grant_once `hunt:<source>:<id>` (ranked win in `rewards.finalize_match`, the
daily cup start and win in `tournaments`); steps are claimed once (`hunt:step:<n>`, free packs via
`coinpacks.open_pack(..., free=True)`); `hunt.finish` (runner, after the end) rewards the top once
behind the `hunt:finished` marker. Screen: `bot/handlers/hunt.py`.

## LIVE cards

`game/live.py`, collection `live` (trade-locked), listed in `economy.LIVE_CARDS` with the player's
id at the source. The level of a LIVE card is the real player's form: points in his last
`LIVE_FORM_GAMES` (5) games, wins for a goalie, up to `LIVE_MAX_FORM` (+5); it goes up and down by
itself, coins and card XP never upgrade it (`cards.upgrade_card` refuses). `bot/realsync.py`
fetches the sources at most every `LIVE_SYNC_MINUTES` (network stays out of `game/`): the NHL game
log (`api-web.nhle.com/v1/player/<id>/game-log/now`) and the KHL mobile API by team
(`khl.api.webcaster.pro`, season totals only). `live.update_form` stores the form in AppSetting
`live:form`, for KHL players also snapshots «games -> points» (the form is the difference to the
snapshot 5 games ago, the season average until it exists), and sets `user_cards.level` of every
copy of the card. A source that fails keeps the old form. Every player takes `LIVE_FREE` (the
weakest card) once in the shop (`grant_once("live:take")`). `cards.add_card` gives every new LIVE
card the current form, whatever the source: «LIVE-карта дня» (`live.daily`/`live.buy_daily`, key
`shop:<day>:live`), the `live` tier of `COIN_PACKS` and the weekly SBC `live`; `LIVE_FREE` is left
out of pack pools and choices. Pictures: one per
form level 0..5 (Card Studio `live8`, «Live Red · Scoreboard»).

## HYPER cards

`game/hyper.py`, collection `hyper` (trade-locked), listed in `economy.HYPER_CARDS`. Every player
takes the exclusive card once for free in the shop (`grant_once("hyper:take:<template>")`). Its
level grows with the owner's matches since he took it: `hyper.on_match` runs in
`rewards.finalize_match` right after `matches_played += 1` and raises the level to
the number of `HYPER_LEVEL_MATCHES` thresholds reached by `matches_played - acquired_matches`
(+1 every 25 matches up to +5, then every 100), at most `HYPER_MAX_LEVEL` (+10).
Coins and card XP never upgrade it (`cards.upgrade_card` refuses). At +10 the owner buys HYPER
(`hyper.hypercharge`, ledger key `hyper:<card id>`): the level jumps to `HYPER_LEVEL` (+12, so +2 OVR)
and the ability turns on. Migration 0030 widens `user_cards.level_range` to 0..12. Pictures are
one per level (0..10 exclusive with orange fire, 12 HYPER in violet; Card Studio «Гиперзаряд»).

The ability is a button in the match, once per match: `OwnedCard.ability` puts a `code:tier` on
the player (`PlayerCard.gear`, like the Steampunk gear), so the stored lineup knows it. On the
tactic screen `matches.ability_of` offers it (`TacticCb` tactic `x`); `matches.use_ability`
re-checks the owner, the stage and that it was not used, and writes `matches.abilities`
(side -> segment index, migration 0031). `_resolve_segment` passes the sides that switched it on
for that segment to `simulate_segment(abilities=...)`; the export for `/replay` adds them as the
third item of each segment. «Железный капитан» (`iron_captain`) for that segment: fatigue grows
half as fast and the opponent's power-play goal chance is 25 % lower (about +2.5 % wins when used
early, +4 OVR on one card). Without a switch nothing changes (no RNG draw added, same lineup
shape), so `ENGINE_VERSION` stays and old matches replay unchanged.

## Partner contest

`game/contest.py` with `economy.CONTEST`. The bot checks the subscriptions with `getChatMember`
(`bot/handlers/contest.py`; the bot must be an admin of every channel), then `contest.join`
records a one-time grant `contest:<code>` whose payload keeps the player's `matches_played`;
tickets are counted from the matches played since. `contest.finish` runs in the runner's creators
tick: after the end an `app_settings` marker makes the draw happen once, winners are drawn by
tickets without repeats (`random.SystemRandom`), each gets the prize card under the grant
`contest:<code>:win` and a `contest_win` notice. No table of its own.

## Trick or Treating

`game/trick.py` with `economy.TRICK_*`, one day inside Halloween (31.10 MSK). Every player walks his
own street of `TRICK_DOORS` houses (`trick_players`, one row per player, migration 0032). Knocks
come from rewarded matches (`trick.on_match` from `rewards.finalize_match`: a person +2/+1, a bot
or boss +1, friendly none). What is behind a door is `door_kind(user, street, door)` — a hash, so
a repeated press changes nothing: treat (candies), trick (a match of mode `trick` against the
boss account «Призраки улицы», `bots.fixed_lineup` by street; no rating and no daily limit, like a
boss fight), surprise (candies + a pack); the last house is haunted. The trick door stays
`pending` until its match ends, then `on_match` pays and opens the next door; a street walked to
the end opens a stronger one, the first gives a pack once (`grant_once`). Candies are
`event_points` under `TRICK_CODE` (seeded `game_events` row), unique source keys per door and per
match; «Ведьмин час» doubles them. `trick.finish` (runner creators tick) pays the places once after
the end (AppSetting marker): 1st — `TRICK_KING` (collection `halloween_king`, Card Studio «King of
Halloween», `scripts/build_king_card.py`), then Haunted Ice cards and coins. `bot/tricksync.py`
posts the start, the witching hours, the hourly top and the results to our chat, each slot once
and never more than `trick.CHAT_WINDOW` late. Screens: `bot/handlers/trick.py`, `/trick`,
`?start=trick`; the main menu event button is Trick or Treating during the day.

## Bear giveaway

`game/bears.py` with `economy.BEARS`: no sign-up, `entrants` are people with a finished match in the
window; `bears.finish` (runner creators tick) draws the winners once after the end behind the
AppSetting `bears_2026:winners` (admins and banned accounts left out) and pushes `bear_win` notices;
`TrickSync.bears_results` posts them to our channel and sends the admins the Telegram ids, once.

## FACEOFF Pass seasons with rules, «Кузня»

`economy.NHL_PASS_SEASONS` lists the seasons; a season listed in `economy.PASS_RULES` (season 2
«Вальхалла» on) has its own rules in `game/nhlpass.py`: an XP curve per level (`costs`,
`progress`), bonus levels after 30 without a limit, `first_win_bonus` (once a Moscow day,
grant_once `pass_first_win:<season>:<date>`, called from `rewards.py`), the last week multiplier
in `add_xp`, and the rewards of a level as a list (`economy.pass_rewards(track, level, season)`;
kinds: coins, pack, card, template, theme, runes, lineup_xp). Runes live in
`pass_progress.runes` (migration 0034, ≥ 0) of their season, so they burn when it ends.
`game/forge.py` sells `economy.FORGE_ITEMS` for runes or coins: the player row is locked, the
price is taken first (a conditional UPDATE of the runes, or `change_coins`), then a grant
`forge:<season>:<good>:<n>` limits the good a season and makes a repeated press harmless.
`nhlpass.boost` («Рывок», `/pass_boost` for the seller) opens Pass+ and adds the XP of the next
10 levels once a season. Cards: `scripts/build_valhalla_cards.py` (catalog entries + Card Studio
template `valhalla.js`), interface theme art: `scripts/render_valhalla_theme.py`.

## FACEOFF MAKE

Design contests of the players: `economy.MAKE_CONTESTS` (one at a time: key, task, prize, dates,
the template under `data/make/`), service `game/make.py`, screens `bot/handlers/make.py` (`/make`,
`?start=make`, «Ещё…», «Играть ещё» while a contest is open). A work is a row of `make_entries`
(migration 0033): `photo_id` is the Telegram photo the bot shows, `file_id` the original (a
picture sent as a file is downloaded and re-sent once as a photo; the file stays for full
quality). After «Отправить работу» the pictures are works (AppSetting `make:input:<user>`,
`MAKE_INPUT_MINUTES`, renewed after each) up to `MAKE_MAX_WORKS` per player, counted under the
player's row lock. Statuses: active, winner, removed (by an admin; keeps its place, so the limit
cannot be got round), deleted (by the author in «Мои работы» while works are taken; frees the
place). Every work goes to the admins with «Победитель» / «Снять работу» (re-checked against
`ADMIN_IDS`; also `/make_entries`, `/make_win`, `/make_del`): the winner gets a notice and the
admin the original file; both are audited. The prize card is drawn by hand.
A contest may set `participation_coins`: after its end the runner's creators tick calls
`make.pay_participants`, which pays every player with a work still in the gallery once
(coin ledger key `make:<contest>:part`) and pushes a `make_part` notice. Admins get every work of
the current contest in one ZIP with `/make_zip` (`bot/make_zip.py`).

## FACEOFF team cards

`game/staff.py`, collection `staff` (trade-locked, never sold or in packs), listed in
`economy.STAFF_CARDS` as template id -> (role, Telegram id). Roles are `economy.STAFF_ROLES`
(Owner, Head Admin, Admin, Recruiter, Tester). The OVR is not set by hand: it is the best base
OVR of every other collection in `data/catalog.json` minus the role's `below` (`staff.rating`;
the Owner card is the maximum), the stats are the OVR plus the role's shape (`staff.stats`).
`scripts/build_staff_cards.py` writes both into the catalog and renders the six levels with the
Card Studio page in Chromium (`scripts/render_staff_cards.cjs`, template «Staff · Seraph», the
role on the scroll, photos in `data/special_photos/`) into `data/season_cards/`; `rendered_ovr`
marks what the pictures show. `tests/test_staff.py` fails when a stronger card joins the catalog
without a rebuild, so every owner's card follows the top on the next deploy (the catalog sync
updates `card_templates.base_ovr`). The runner's creators tick calls `staff.grant_due` every
`STAFF_GRANT_EVERY_MINUTES`: an account with a bound Telegram id gets its card once
(`grant_once("staff:<template>")`) at the role's level (Owner +5) and a `staff_card` notice.
Every bound member also gets the interface theme `staff` («Команда FACEOFF», art:
`scripts/render_staff_theme.py`) once, switched on.

## Team of the Week and Team of the Month cards

From Week 05 the weekly TOTW cards and the monthly Team of the Month cards (collection `totm`,
OVR 81–83, id suffix the month: `_OCT`) are listed in `scripts/build_totw_cards.py`, which writes
the catalog entries and renders them with the Card Studio looks of `card-studio/dist/tm.js`
(`tw2` «Holo» for the week, `totm2` «Platinum» for the month; the week or month is the header
pill) through `scripts/render_staff_cards.cjs`. Weeks 01–04 keep their old images. Channel posters
come from `scripts/render_totw_post.py --week NN | --month OCT`.
Coin promos are `economy.promos()` (`TOTW_PROMO`, `TOTM_PROMO`): `packs.promo_for(kind)` finds the
promo of a choice, `_check_promo` checks its dates and per-player limit under the player's row
lock; a choice of a TOTW week that is no longer on sale is refused. Team of the Month also comes
from the monthly SBC «Команда месяца» (`repeat="monthly"`, key `sbc:totm:m<YYYY-MM>`), the Elite
pack tier `totm` (0.5 %) and `totw.award_past_month`: the top `TOTM_TOP_PLAYERS` of the past
calendar month (MSK) by ranked wins against people (at least `TOTM_MIN_WINS`) get a TOTM choice
once (`grant_once("totm:<YYYY-MM>")`), checked on every real-sync tick next to the weekly award.

## Chat event card for writers only

The `community_card` reward of a chat event step (`economy.COMMUNITY_EVENTS[...]["card"]`) goes
only to players whose Telegram id has counted messages in `chat_activity` within the event days
(`community._give_card`, its own source key `<step key>:card`). `community.late_cards` gives it to
those who first wrote after the step; `bot/community_sync.py` runs it on every loop pass while the
event is visible and sends them a short message.

## «Альбом» (permanent)

`game/album.py` builds the pages on every view from `card_templates` and the player's `user_cards`:
a page per club of the usual cards (sections «Клубы НХЛ» / «Клубы КХЛ», 6 cards each) and per
collection in `economy.ALBUM_COLLECTIONS`. Nothing is stored except the rewards: a full page is
paid once through `grant_once` under `album:<page code>` (`club:<league>:<club>`, `col:<collection>`)
and every club of a league once more under `album:league:<league>`. A page that later gets a new
card is open again, but its key is never paid twice. Screens: `bot/handlers/album.py` (`/album`,
«Задания» → «Альбом»); the profile shows «Альбом: N из M страниц».

## Screen sending

A screen edit goes out in two steps (`bot/presentation.py`): the loading screen («Загружаю
экран», `rendering.placeholder`, a known file_id per theme) with the new caption and buttons at
once (`presentation.loading`), then the picture from a per-message queue (`_picture`) that uploads only
the latest wanted screen of that message, so a slow Telegram upload never lands over a newer one.
A picture Telegram already has (file_id cache) is still sent in one step. A new screen message
(`presentation.send_fast`, also the match board) goes out with the theme's loading screen (file_id in
AppSetting `screen:frames:v2`, uploaded once per theme) and gets its picture from the same queue.
Callback answers go through the Bot API request middleware `AnswerInBackground`: a handler never
waits for them.

## «Элита FACEOFF»

72 hours (`economy.ELITE_START`–`ELITE_END`) of the pink avatar of the community: service
`game/elite.py`, screens `bot/handlers/elite.py` (`/elite`, `?start=elite`, the main menu event
button while it runs), table `elite_members` (migration 0035: 🩷 balance `hearts`, `earned` for the
top, the last check `pink`/`checked_at`, `daily_on`). The bot layer downloads the player's current
profile photo (`getUserProfilePhotos`, the 160 px size, never stored) and `elite.is_pink` judges it
(pure Pillow: the share of pink pixels — hue 285°–359°, a pale one near red, never crimson or skin; `ELITE_PINK_SHARE` 12 %). The first pink check
joins the elite and gives the start card (`grant_once("elite:join")`); `/elite_ok` lets an admin
confirm an avatar hidden by privacy. 🩷 come from rewarded matches (`elite.on_match` from
`rewards.finalize_match`, key `elite:match:<id>`) and «Отметиться» once a Moscow day
(`elite:daily:<date>`), only while the last check is pink. Every purchase of `ELITE_SHOP` and every
goal claim needs a pink check younger than `elite.CHECK_FRESH` (else the handler checks again):
the purchase is `elite:shop:<code>:<n>` (the limit counts these), the balance is taken by a
conditional UPDATE, the reward has its own key `elite:got:<code>:<n>`. Shared goals
(`ELITE_GOALS`) count the members whose last check is pink; a reached goal is latched in AppSetting
`elite:goal:<n>` (it never goes back), every pink member gets an `elite_goal` notice and claims it
on the screen (`elite:goal:<n>` + `elite:goalgot:<n>`). The shop and the claims stay open
`ELITE_SHOP_GRACE_HOURS` after the end; the runner's creators tick calls `elite.finish` once
(AppSetting `elite:finished`) for the top by `earned` (`ELITE_TOP`). Cards (collections `elite`,
`elite_pick`, `elite_gold`, `elite_crown`, untradable): `scripts/build_elite_cards.py` (Card Studio
`pink1` «Pink Elite · Duotone», `card-studio/dist/pink.js`); interface theme `elite`:
`scripts/render_elite_theme.py`; poster `data/announce/elite.jpg`: `scripts/render_elite_post.py`. The premium 🩷 (`texts.heart`) is a
one-emoji custom set «faceoff_elite_by_<bot>» the bot creates itself at start
(`bot/elite_emoji.py`, owner: the first admin who started the bot) and registers as the icon «heart»
(`realsources.register_ui_emoji`); the interface set cannot hold it, Telegram recolours that one.

## FACEOFF frames in group chats

Only in groups, never in the private chat and never touching the game: `bot/chatframes.py` is an
outer middleware right after logging (the game middlewares drop group updates), so it sees group
messages and the presses of its own button `cframe:add`; group messages go on to the chat counter
afterwards. A photo or an image file with the bot's @mention in the caption, or a text with the
mention in reply to a photo, is drawn into the FACEOFF frame (`bot/rendering_frame.py`, Pillow:
the photo fills the window in proportion, the text below, the first line big) and answered with
«В мой стикерпак». Sticker packs are made in Telegram for the person (`createNewStickerSet` with his
id: he must have started the bot): «/newpack Название» in reply to a frame, the title gets
« (@bot)», the name `fo<tg_id>_<n>_by_<bot>` (`game/chatframes.py`, at most 5 packs). The bot
keeps only the person's packs and the current one (AppSetting `cframe:packs:<id>`,
`cframe:pack:<id>`) and the frames already added (`cframe:add:…`, claimed before the Telegram call
and released if it fails, so a repeated press never adds twice). «/mypacks», «/usepack N».
The bot needs to see group messages (privacy mode off, or an admin of the group).

## The opponent's line before a match

`bot/notifier.match_started` first sends every person the line of his opponent as a picture
(`show_rivals`: `game/matches.rival_line` reads the frozen match lineup, `rendering` kind `rival` —
the line screen titled «Состав соперника», the opponent's name and rating as the eyebrow), then the
first board. A failed picture is logged and never holds the match. The frozen lineup keeps each
card's `template` and `level` (`sim/types.PlayerCard`, omitted when empty, so old matches keep
their shape): a bot's cards exist only in the match, and the simulation never reads these fields,
so `ENGINE_VERSION` stays. Lines frozen before that look the template up by the card id.

## The live feed of a match

`bot/notifier._feed`: the shown events of a segment (broadcast lines, saves, penalties) go into one
silent «Эфир» message per player and segment, edited in place as the playback reveals them (the
last `texts.LIVE_FEED_LINES`); a goal is sent as a message of its own (it rings) and the feed goes on
in a new message under it. The feed message is kept in memory (`_live`), so after a restart the
next lines start a new one.


## Clans

Released with the New Year update: `clans.is_open` / `album.is_open` (economy.CLANS_OPEN_AT,
ALBUM_OPEN_AT) hide both sections until then. `bot/soon.py` `gate` registers the first handlers of
their routers: while closed they take every command and button of the section and answer when it
opens; the menus, the profile line and the invite link check the same dates. Migration 0038 removed
the clans made before the release and refunded their price through the ledger (`clan:refund:…`).

`game/clans.py` with `economy.CLAN_*`, screens `bot/handlers/clans.py` (`/clan`, «Играть ещё» →
«Кланы», `?start=cl_<invite>`), tables of migration 0036: `clans` (unique `lower(name)`, the invite
code), `clan_members` (one row per player: one clan at most, role owner | member) and `clan_points`
(season, clan, player → points); `users.clan_left_at` holds the pause before the next clan.
Creating takes `CLAN_CREATE_PRICE` coins under the ledger key `clan:create:<user>:<message id>`
(the reply to the bot's ForceReply question carries the name, no stored state) inside a
transaction-level advisory lock, so two equal names never both pass the check. Joining locks the
player, then the clan row (members are counted under it): an open clan from «Найти клан», any clan
with its invite code; `CLAN_REJOIN_HOURS` after leaving and the last `CLAN_FREEZE_HOURS` of a season
nobody joins. The owner hands the role over, removes a member (a `clan_kicked` notice), closes the
clan and changes the link; the owner alone leaving dissolves it (its rows cascade). Every button is
re-checked in the service (owner, membership), so a repeated press is refused.

`clans.on_match` runs in `rewards.finalize_match` inside the paid-once block (`grant_once
match:<id>`) for ranked and tournament matches: `CLAN_POINTS` by the result and whether the opponent
is a person, nothing against a member of the same clan, an upsert of the player's own row (no lock
on other players or the clan row, so no deadlock with the match locks). A clan's score is the sum of
its rows, so a player who leaves takes nothing away. The runner's creators tick calls
`clans.finish`: after the end of a season of `CLAN_SEASONS` the AppSetting marker
`clans:settled:<season>` lets it run once; members still in a placed clan with at least
`CLAN_MIN_POINTS` of their own get `CLAN_PRIZES` through `loot.grant` under `clan:<season>:<n>` and
a `clan_result` notice. Admin `/clan_rename <id> <name>` (audited) renames an offensive clan.

## «Neon Coast: Большой куш»

A week of the wanted level (`economy.NEON_*`): service `game/neon.py`, screens
`bot/handlers/neon.py` (`/neon`, `?start=neon`, the main menu event button while it is open), table
`neon_players` (migration 0037: stars, `dirty` / `clean` / `laundered` cash, arrests, today's
contracts and their total). `neon.on_match` runs in `rewards.finalize_match` inside the paid-once
block for ranked and tournament matches, keyed `grant_once("neon:match:<id>")` on top of it, and
touches only the player's own row (locked after his user row). A win adds `NEON_WIN_CASH[stars]`
dirty cash and a star (bots lift them to `NEON_BOT_MAX_STARS`), a loss with `NEON_ARREST_STARS`+
burns half the dirty cash, a smaller loss resets the stars; the day's three contracts
(`contracts_of(day)` rotates `NEON_CONTRACTS` by the date, the same for everyone) pay clean cash
at once. `launder` moves dirty cash to `clean` and `laundered` under the player's row lock. The
shop takes clean cash and records `neon:shop:<good>:<n>` (the limit counts these), the reward
goes through `elite._give` under its own key. The shared goal sums `laundered` of people; a reached
step is latched in AppSetting `neon:goal:<need>` (never back) with a `neon_goal` notice to every
participant (`NEON_MIN_LAUNDERED`), who claims it on the screen once. The Mission Map card is
claimed once for `NEON_MAP_CONTRACTS` contracts. The runner's creators tick calls `neon.finish`
once after the end (AppSetting `neon:finished`): what is dirty is laundered, the top by `laundered`
(ties by `reached_at`) is paid (`neon:top:<place>`) with a `neon_top` notice. Nothing is random.
Cards: `scripts/build_neon_cards.py` (twelve, collections `neon_crown`, `neon_wanted`, `neon_map`,
`neon_loading`, `neon_drive`, `neon_sunset`, untradable, OVR 81–82 — below the best Team of the
Month card) in the Card Studio template «Neon Coast» (`card-studio/dist/nc.js`); photos are NHL
headshots and the Sochi players from hcsochi.ru in `data/special_photos/`.

## The greeting of our chat

`bot/chatwelcome.ChatWelcome`, an outer message middleware next to the chat frames: on the «new
members» service message of our chat (`economy.SOCIAL_CARDS["chat"]`) it posts one greeting for
the people (not bots) who joined, with a URL button into the bot, and deletes the previous greeting
(the message id is kept in memory). The message always goes on to the chat counter.

## Free rewards of the shop

Opening the shop (`bot/handlers/collection._shop`) first calls `game/shop.collect_free`: every free
reward the shop view offers (gift of the day, gift week, Transfers gift, free HYPER and LIVE cards,
FACEOFF+ bonus) is taken in its own savepoint with its usual idempotent grant, so a failing one or
one taken a moment ago on another device never blocks the rest or pays twice. The screen shows what
was taken in one «Собрано автоматически» block; a failure of the whole step is logged and the shop
opens as before.


### Animated calendar recap frontend

`year-studio/` contains the React + Remotion Player frontend for `/year/2026`. Remotion is used for frame-based animations; Vite builds browser assets in a Node Docker stage. The Python runtime serves the packaged `bot/year_ui` bundle and the existing signed Telegram API; no Node process is required in production. Run `npm ci && npm run build` in `year-studio` for frontend validation. For local Python serving, copy the build into `src/hockey_bot/bot/year_ui`; a missing bundle produces HTTP 503. Local preview data belongs only in ignored `year-studio/public/preview.json`; production builds disable the public directory entirely. The recap covers the Moscow calendar year, all completed matches including bots, and marks an unfinished year provisional. Legacy Railway data is not included.

### New Year work in progress
All New Year features open on 12 December 2026 at 00:00 MSK. The 21 Moscow calendar days run through 1 January; the Polar Night pass runs through 2 January, the first clan season through 12 January, and the one-time New Year card can be claimed through 7 January. The 2026 recap is provisional until the Moscow calendar year ends.
The Clan Cup extends the existing `elite` collection and its Card Studio `pink1` layout. `scripts/build_clan_cards.py` derives three January 2027 player cards from the catalog and renders six upgrade levels. Clan season settlement grants one fixed, idempotent exclusive card (87/86/85 base OVR by prize range) in addition to the existing prizes. The `elite` collection is outside the album's required collection pages.
`bot/handlers/advent.py` exposes `/advent` and a menu button only during the event. The claim runs inside a transaction, locks the player, checks two finished matches inside the current Moscow day, then records `advent:2026:<day>` and uses `loot.grant`. The configured MAKE collection IDs are a release dependency: the collections and rendered cards must exist in the catalog before this branch is deployed.
`game/advent.py` defines the 21 Moscow calendar days, completed-match eligibility and stable grant keys. The album final milestone ignores paid Pass+ collection pages while retaining them as individual pages.
The calendar offers exactly three choices from IceOS and three from Snowglobe; the pass does not offer extra MAKE choices. Already owned MAKE cards are excluded from later choices, so the six new designs cannot repeat in a player's collection. The paid pass still grants three distinct Darkside cards at levels 1, 12 and 30.

Season s3 «Полярная ночь» reuses the 30-level pass claim and paid-track entitlement. Three MAKE collections and their rendered card images are present in the catalog. Paid MAKE pages remain visible in the album but are optional for its final milestone.

The three MAKE collections use newly generated clean backgrounds based on the submitted designs (`card-studio/dist/assets/make/*-clean.jpg`); the submitted JPGs remain alongside them as untouched references. The backgrounds have empty field surfaces, so no baked-in sample lettering needs to be hidden. `make_art_data.js` embeds the generated backgrounds as data URLs so local canvas exports remain readable. `themeKit()` selects each field layout inside `drawCard()`; `make_2027.js` places portraits and editable Studio state in the intended OVR, name and stat regions. `scripts/build_make_2027_cards.py` copies verified player fields/stats from existing catalog entries, renders six levels per card through `render_staff_cards.cjs`, and imports the resulting images into `data/season_cards`. The New Year gift is a separate `ny3` Card Studio render built by `scripts/build_newyear_gift.py`.
