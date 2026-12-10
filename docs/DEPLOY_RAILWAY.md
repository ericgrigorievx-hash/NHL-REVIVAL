# Деплой на Railway — пошагово

Итог: один сервис-воркер с ботом (long polling, домен не нужен) и одна база PostgreSQL.
Миграции и загрузка каталога карточек запускаются автоматически перед каждым деплоем
(`preDeployCommand` в `railway.json` → `python -m hockey_bot.tools.predeploy`).

## 0. Что понадобится

| Что | Где взять |
|---|---|
| Токен бота | @BotFather → `/newbot` (или `/token` для существующего бота) |
| Ваш Telegram ID для админки | @userinfobot → число `Id` |
| Приватный репозиторий GitHub | например `NHL-REVIVAL` |
| Аккаунт Railway | railway.com, тариф Hobby ($5 в месяц, в него входит $5 использования) |

> Платёжные шаги в Railway делайте вместе с родителями: оплата и подписки — их решение.

## 1. Залить код в GitHub

В папке проекта на компьютере (PowerShell):

```powershell
cd "C:\Users\Eric\Workspace\Projects\NHL-REVIVAL"
git remote add origin https://github.com/<ваш-логин>/NHL-REVIVAL.git
git push -u origin main
```

Если репозиторий на GitHub уже не пустой (например, в нём есть README из Codespace), сначала:
`git pull origin main --allow-unrelated-histories`, разрешите конфликты, затем `git push`.
Никогда не коммитьте `.env`.

## 2. Создать проект Railway

1. Railway → **New Project** → **Deploy from GitHub repo** → выберите `NHL-REVIVAL`.
   Railway сам найдёт `railway.json` и соберёт `Dockerfile`.
2. В том же проекте: **+ Create** (или **New**) → **Database** → **PostgreSQL**.
   Сервис базы будет называться `Postgres`.

## 3. Переменные сервиса бота

Сервис бота → **Variables** → добавьте:

| Переменная | Значение |
|---|---|
| `BOT_TOKEN` | токен от @BotFather |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (ссылка на переменную базы, вводится как есть) |
| `ADMIN_IDS` | ваш Telegram ID (несколько — через запятую) |
| `APP_ENV` | `production` |
| `LOG_LEVEL` | `INFO` |

Остальные переменные из `.env.example` необязательны: значения по умолчанию рассчитаны
на матч около 2 минут.

## 4. Настройки сервиса

- **Networking**: публичный домен не нужен (бот сам ходит в Telegram).
- **Replicas**: 1.
- **Healthcheck**: не задавайте (у воркера нет HTTP).
- Restart policy уже задан в `railway.json`: `ON_FAILURE`, до 10 попыток.

## 5. Деплой и проверка

1. Нажмите **Deploy** (или он начнётся сам после сохранения переменных).
2. В логах pre-deploy должно быть: `Running upgrade -> 0001` и `catalog synced: 354 cards`.
3. В логах деплоя: JSON-строка `"msg": "bot started"`.
4. В Telegram: `/start` → выбрать сторону → `/lineup` → `/admin` (видна только админам).
5. Для проверки матча нужен второй аккаунт: оба нажимают «Найти соперника», либо
   один отправляет второму ссылку «Вызвать друга».

## 6. Бюджет $5

- В Hobby входит $5 использования в месяц; перерасход оплачивается отдельно.
- Ориентир для MVP: бот ~100–150 МБ RAM и почти без CPU, PostgreSQL примерно столько же.
  Точная сумма зависит от нагрузки — смотрите **Usage** первые дни.
- Поставьте лимит: **Workspace Settings → Usage → Usage limit** (жёсткий лимит), чтобы
  не было неожиданных списаний.

## 7. Обновления и откат

- Обновление: `git push` в `main` → Railway пересобирает и деплоит; миграции применяются
  перед стартом новой версии.
- Откат кода: **Deployments** → предыдущий успешный деплой → **Redeploy**.
  Миграция 0001 только создаёт таблицы; будущие миграции делайте совместимыми с прошлой
  версией кода (сначала добавлять, удалять — отдельным релизом).
- Резервные копии: сервис `Postgres` → **Backups** (если доступно на тарифе) или
  `pg_dump` по `DATABASE_URL` перед крупными изменениями.

## 8. Частые проблемы

| Симптом | Причина и решение |
|---|---|
| `BOT_TOKEN is not set` | не задана переменная в сервисе бота |
| `DATABASE_URL is not set` | нет `${{Postgres.DATABASE_URL}}` или база названа иначе — поправьте имя |
| `TelegramConflictError` | этот же токен запущен где-то ещё (локально или второй репликой) |
| бот молчит | проверьте логи деплоя и `/errors` в боте |
| матч завис | `/cancel_match <id>` (id в `/history` или `/user`) |

## Uploads with rendered card assets

The current service uses CLI uploads. `data/render_cards/` is deliberately Git-ignored.
A plain `railway up` from the checkout will omit these assets. Prepare a clean release:

```powershell
python scripts/prepare_render_assets.py <directory-with-the-three-original-card-archives>
python scripts/stage_deploy.py <new-release-directory>
railway up <new-release-directory> --path-as-root --project 741df132-1007-47c4-9fe4-646c4e896628 --service bot --environment production --detach
```

The staging script copies the Remotion miniapp source, verifies every catalog card image and
compresses staged JPEG copies to fit Railway's upload limit. Originals remain unchanged.
It excludes `.env`, Git metadata, caches, tests and original archives. Save the previous
successful deployment ID before uploading. Inspect deployment status and startup logs;
if startup fails, redeploy that previous successful deployment from Railway.


## GitHub continuous deployment

Private repository: https://github.com/ericgrigorievx-hash/NHL-REVIVAL.
The Quality and deploy workflow runs Ruff and pytest against disposable PostgreSQL.
Only successful main-branch runs deploy; pull requests only run checks. Deployments
are serialized. The job downloads the private release described in
`data/render_assets_release.json`, verifies SHA-256 and every catalog image name,
stages an allowlisted build and uploads it using Railway CLI. It waits for this exact
commit's deployment to succeed. Source archives and generated images stay outside Git.

GitHub repository secret `RAILWAY_TOKEN` is scoped to nhl-revival / production.
It is never written to source or docs. Card downloads use the short-lived GITHUB_TOKEN.
Railway remains configured for CLI uploads: do not also enable native GitHub autodeploy,
which would duplicate deploys and omit private card assets.

Closed-test access is set through Railway `ALLOWED_TG_IDS`, not GitHub or source.
Keep it until the owner explicitly requests reopening. Delete the variable (do not
set it empty) and redeploy to reopen. Administrative permissions remain separate.

Repository variable `RAILWAY_AUTO_DEPLOY=true` enables the deployment job after owner authorization. Without it, GitHub runs tests only.

## Backups

`.github/workflows/backup.yml` dumps the production database every night at 03:07 MSK
(`pg_dump --format=custom`), checks that the archive lists the tables, encrypts it with
AES-256 (`openssl enc -pbkdf2`) and keeps it as a workflow artifact for 30 days. It can also
be started by hand: Actions → Database backup → Run workflow.

Setup, once (GitHub → Settings → Secrets and variables → Actions → Secrets):

- `BACKUP_DATABASE_URL` — Railway → Postgres service → Variables → `DATABASE_PUBLIC_URL`
  (the internal `DATABASE_URL` is not reachable from GitHub);
- `BACKUP_PASSPHRASE` — a long random passphrase. Keep a copy outside GitHub: without it the
  backups cannot be opened.

Restore (into an empty database; test on a copy first):

```
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in nhl-db-YYYY-MM-DD.pgc.enc -out dump.pgc
pg_restore --no-owner --no-acl --dbname "$TARGET_DATABASE_URL" dump.pgc
```

The archives contain personal data (Telegram ids, names): download them only to trusted
machines and delete local copies after use.
