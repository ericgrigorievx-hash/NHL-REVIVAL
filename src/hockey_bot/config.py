"""Environment-based settings. Secrets come only from environment variables."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from os import getenv


def _bool(name: str, default: bool = False) -> bool:
    value = getenv(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _float(name: str, default: float) -> float:
    value = getenv(name)
    return float(value) if value not in (None, "") else default


def _int(name: str, default: int) -> int:
    value = getenv(name)
    return int(value) if value not in (None, "") else default


def normalize_database_url(url: str) -> str:
    """Railway gives postgresql://...; SQLAlchemy async needs postgresql+asyncpg://..."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


@dataclass(frozen=True, slots=True)
class Settings:
    app_env: str = "development"
    log_level: str = "INFO"
    bot_token: str = field(default="", repr=False)
    database_url: str = field(default="", repr=False)
    admin_ids: frozenset[int] = frozenset()
    # All★Star: moderators of «Переезд из ICE» claims (besides the admins)
    migration_mod_ids: frozenset[int] = frozenset()

    # None means public access; an explicit set limits all commands and callbacks.
    # With a launch time set, the list is not used: everyone waits for the launch.
    allowed_tg_ids: frozenset[int] | None = None
    # Before this moment only admins can play; others see a countdown. None = no gate.
    launch_at: datetime | None = None

    # Match timing (seconds). 4 tactic pauses (decision_seconds at most, a click ends it), then
    # live events one by one every playback_tick_seconds (~4 events per segment).
    # halved on 12.10 (about a minute per match); the number of tactic choices stays 4
    segment_seconds: float = 15.0
    decision_seconds: float = 8.0
    playback_tick_seconds: float = 0.75
    min_playback_seconds: float = 1.5
    runner_poll_seconds: float = 0.5
    callback_throttle_seconds: float = 0.4

    matchmaking_timeout_seconds: float = 90.0
    public_url: str = ""  # site with documents, e.g. https://faceoff.up.railway.app
    web_port: int = 0  # 0 = no web server
    bot_after_seconds: float = 20.0  # a bot opponent joins after 20–32 s; 0 = off
    challenge_ttl_minutes: int = 30

    # Anti-abuse for rewards
    daily_rewarded_matches: int = 0  # 0 = no hard cap
    same_opponent_daily_rewarded: int = 3

    # Features prepared for later releases (disabled at launch)
    feature_stars_payments: bool = False
    feature_premium: bool = False
    feature_totw: bool = True
    feature_prediction_pass: bool = True
    real_sync_minutes: float = 5.0  # NHL/KHL schedule and results for predictions

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


def _ids(name: str) -> frozenset[int]:
    raw = getenv(name, "")
    return frozenset(int(x) for x in raw.replace(";", ",").split(",") if x.strip())


def load_settings() -> Settings:
    admin_raw = getenv("ADMIN_IDS", "")
    admin_ids = frozenset(int(x) for x in admin_raw.replace(";", ",").split(",") if x.strip())
    allowed_raw = getenv("ALLOWED_TG_IDS")
    allowed_ids = (
        None
        if allowed_raw is None
        else frozenset(
            int(x.strip()) for x in allowed_raw.replace(";", ",").split(",") if x.strip()
        )
    )
    from hockey_bot.game import economy

    launch_raw = getenv("LAUNCH_AT", economy.LAUNCH_AT).strip()
    launch_at = (
        None if launch_raw.lower() in {"", "off", "none"} else datetime.fromisoformat(launch_raw)
    )
    return Settings(
        launch_at=launch_at,
        allowed_tg_ids=None if launch_at is not None else allowed_ids,
        app_env=getenv("APP_ENV", "development"),
        log_level=getenv("LOG_LEVEL", "INFO"),
        bot_token=getenv("BOT_TOKEN", ""),
        database_url=normalize_database_url(getenv("DATABASE_URL", "")),
        admin_ids=admin_ids,
        migration_mod_ids=_ids("MIGRATION_MOD_IDS"),
        segment_seconds=_float("MATCH_SEGMENT_SECONDS", 15.0),
        decision_seconds=_float("MATCH_DECISION_SECONDS", 8.0),
        playback_tick_seconds=_float("MATCH_PLAYBACK_TICK_SECONDS", 0.75),
        min_playback_seconds=_float("MATCH_MIN_PLAYBACK_SECONDS", 1.5),
        runner_poll_seconds=_float("RUNNER_POLL_SECONDS", 0.5),
        callback_throttle_seconds=_float("CALLBACK_THROTTLE_SECONDS", 0.4),
        matchmaking_timeout_seconds=_float("MATCHMAKING_TIMEOUT_SECONDS", 90.0),
        bot_after_seconds=_float("BOT_AFTER_SECONDS", 20.0),
        public_url=getenv("PUBLIC_URL", "").strip(),
        web_port=_int("PORT", 0),
        challenge_ttl_minutes=_int("CHALLENGE_TTL_MINUTES", 30),
        daily_rewarded_matches=_int("DAILY_REWARDED_MATCHES", 0),
        same_opponent_daily_rewarded=_int("SAME_OPPONENT_DAILY_REWARDED", 3),
        feature_stars_payments=_bool("FEATURE_STARS_PAYMENTS"),
        feature_premium=_bool("FEATURE_PREMIUM"),
        feature_totw=_bool("FEATURE_TOTW", True),
        feature_prediction_pass=_bool("FEATURE_PREDICTION_PASS", True),
        real_sync_minutes=_float("REAL_SYNC_MINUTES", 5.0),
    )
