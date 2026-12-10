"""Build three player-authored MAKE collections with verified catalog stats and Studio art.

Run without arguments to update catalog and render 54 images through Card Studio.
``--catalog-only`` updates catalog without rendering for review.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_season_cards import import_png  # noqa: E402

STATS = ("SKT", "SHT", "PAS", "HND", "DEF", "PHY")
# Source card, theme, target OVR, existing portrait. No invented player/club/stat data.
SPECS = (
    ("cap_hit:NHL_VEGAS_9_EICHEL", "make_darkside", 80, "EICHEL"),
    ("cap_hit:NHL_MINNESOTA_97_KAPRIZOV", "make_darkside", 81, "KAPRIZOV"),
    ("career:NHL_WASHINGTON_8_OVECHKIN", "make_darkside", 82, "OVECHKIN"),
    ("live:NHL_SAN_JOSE_71_CELEBRINI", "make_iceos", 77, "CELEBRINI"),
    ("live:NHL_CHICAGO_98_BEDARD", "make_iceos", 78, "BEDARD"),
    ("elite_pick:NHL_MINNESOTA_43_HUGHES", "make_iceos", 79, "HUGHES"),
    ("totw:KHL_TRAKTOR_LEGARE_W06", "make_snowglobe", 78, "LEGARE"),
    ("totw:KHL_SOCHI_GUSEV_W06", "make_snowglobe", 79, "GUSEV"),
    ("live:KHL_SKA_87_GOLDOBIN", "make_snowglobe", 80, "GOLDOBIN"),
)
AUTHORS = {
    "make_darkside": "@allnw9",
    "make_iceos": "naice",
    "make_snowglobe": "legare29",
}


def build_entries(catalog: dict) -> list[dict]:
    by_id = {card["id"]: card for card in catalog["cards"]}
    entries = []
    for source_id, collection, ovr, photo in SPECS:
        source = by_id[source_id]
        club = source["club"].replace(" ", "_")
        slug = f"{source['league']}_{club}_{source.get('number') or 0}_{source['last_name']}"
        card = {
            key: source[key]
            for key in (
                "league",
                "club",
                "club_ru",
                "first_name",
                "last_name",
                "number",
                "position",
            )
        }
        difference = ovr - source["base_ovr"]
        card.update(
            id=f"{collection}:{slug}",
            collection=collection,
            base_ovr=ovr,
            stats={key: max(40, min(99, source["stats"][key] + difference)) for key in STATS},
            has_photo=True,
            photo_key=photo,
            maker=AUTHORS[collection],
            accent={
                "make_darkside": "#ff6060",
                "make_iceos": "#2e62cf",
                "make_snowglobe": "#d9b577",
            }[collection],
            images={"archive": "season_cards", "files": []},
        )
        entries.append(card)
    return entries


def photo_path(key: str) -> Path:
    if key == "CELEBRINI":
        return ROOT / "card-studio/dist/player-photos/macklin-celebrini.png"
    return ROOT / "data/special_photos" / f"{key}.png"


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text("utf-8"))
    entries = build_entries(catalog)
    collections = set(AUTHORS)
    catalog["cards"] = [
        card for card in catalog["cards"] if card["collection"] not in collections
    ] + entries
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"catalog: {len(entries)} MAKE cards")
    if "--catalog-only" in sys.argv:
        return
    jobs = []
    for card in entries:
        photo = photo_path(card["photo_key"])
        if not photo.is_file():
            raise FileNotFoundError(photo)
        jobs.append(
            {
                "id": card["id"],
                "collection": card["collection"],
                "firstName": card["first_name"],
                "lastName": card["last_name"],
                "league": card["league"],
                "position": card["position"],
                "number": card["number"],
                "club": card["club"].replace("_", " "),
                "ovr": card["base_ovr"],
                "stats": [card["stats"][key] for key in STATS],
                "accent": card["accent"],
                "photo": str(photo),
            }
        )
    with tempfile.TemporaryDirectory() as tmp:
        jobs_file = Path(tmp) / "jobs.json"
        jobs_file.write_text(json.dumps(jobs), encoding="utf-8")
        out = Path(tmp) / "png"
        subprocess.run(
            ["node", str(ROOT / "scripts/render_staff_cards.cjs"), str(jobs_file), str(out)],
            check=True,
        )
        import_png(out)


if __name__ == "__main__":
    main()
