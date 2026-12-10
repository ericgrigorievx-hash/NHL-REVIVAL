"""Prepare a clean Railway upload including Git-ignored card assets, never secrets."""

import argparse
import json
import shutil
from pathlib import Path

from hockey_bot.bot.rendering import asset_name
from hockey_bot.paths import project_root

# not used by the bot: work in progress, and the source photos the card scripts draw from (the
# drawn cards are in season_cards)
SKIP_DATA = {"season_cards_new", "special_photos"}
# Railway refuses an upload over 200 MiB (413 from its edge). Keep a margin under it.
UPLOAD_LIMIT = 200 * 1024 * 1024
UPLOAD_BUDGET = 190 * 1024 * 1024
# The staged copies of the card images are saved again at this JPEG quality (the originals in
# the repository are not touched). Telegram recompresses photos too; this keeps the upload below
# Railway's hard limit even after the New Year cards and miniapp source are added.
STAGED_CARD_QUALITY = 80


def shrink_cards(folder: Path) -> int:
    """Re-save every JPEG in `folder` at STAGED_CARD_QUALITY when that is smaller. Bytes saved."""
    from io import BytesIO

    from PIL import Image

    saved = 0
    for path in sorted(folder.glob("*.jpg")):
        raw = path.read_bytes()
        with Image.open(BytesIO(raw)) as image:
            out = BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=STAGED_CARD_QUALITY, optimize=True)
        if len(out.getvalue()) < len(raw):
            path.write_bytes(out.getvalue())
            saved += len(raw) - len(out.getvalue())
    return saved


def upload_size(folder: Path) -> int:
    """Size of the folder as a .tar.gz, like the archive `railway up` sends."""
    import tarfile

    class Counter:
        n = 0

        def write(self, data) -> int:
            self.n += len(data)
            return len(data)

    counter = Counter()
    with tarfile.open(fileobj=counter, mode="w|gz") as tar:
        tar.add(folder, arcname=".")
    return counter.n


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path, help="New directory for this release")
    args = parser.parse_args()
    root = project_root()
    cards = json.loads((root / "data/catalog.json").read_text(encoding="utf-8"))["cards"]
    expected = [asset_name(card["id"], level) for card in cards for level in range(6)]
    missing = [
        name
        for name in expected
        if not (root / "data/render_cards" / name).is_file()
        and not (root / "data/season_cards" / name).is_file()
    ]
    if missing:
        raise SystemExit(f"Missing {len(missing)} card assets. Run prepare_render_assets.py first.")
    args.destination.mkdir(parents=True, exist_ok=False)
    for name in ["pyproject.toml", "README.md", "Dockerfile", "railway.json", "alembic.ini"]:
        shutil.copyfile(root / name, args.destination / name)
    for name in ["src/hockey_bot", "migrations"]:
        shutil.copytree(
            root / name,
            args.destination / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    shutil.copytree(
        root / "year-studio",
        args.destination / "year-studio",
        ignore=shutil.ignore_patterns("node_modules", "dist", "public"),
    )
    # every data folder and file the bot reads (achievements.json, announce, partner, ...);
    # a missing one broke match results in production, so nothing is listed by hand any more
    (args.destination / "data").mkdir(exist_ok=True)
    for item in sorted((root / "data").iterdir()):
        if item.name in SKIP_DATA or item.name.startswith("."):
            continue
        if item.is_dir():
            shutil.copytree(item, args.destination / "data" / item.name)
        else:
            shutil.copyfile(item, args.destination / "data" / item.name)
    # images no card of the catalog uses are left out; the rest are re-saved smaller
    keep = set(expected)
    saved = 0
    for name in ("season_cards", "render_cards"):
        folder = args.destination / "data" / name
        for path in folder.glob("*.jpg"):
            if path.name not in keep:
                saved += path.stat().st_size
                path.unlink()
        saved += shrink_cards(folder)
    size = upload_size(args.destination)
    mib = size / 1024 / 1024
    print(f"Card images re-saved at quality {STAGED_CARD_QUALITY}: -{saved / 1024 / 1024:.1f} MiB")
    if size > UPLOAD_BUDGET:
        raise SystemExit(
            f"Release is {mib:.1f} MiB, over the {UPLOAD_BUDGET // 1024 // 1024} MiB budget "
            f"(Railway refuses uploads over {UPLOAD_LIMIT // 1024 // 1024} MiB). "
            "Move media out of the release or shrink it before deploying."
        )
    print(f"Release ready: {args.destination}; {len(expected)} card assets; {mib:.1f} MiB")


if __name__ == "__main__":
    main()
