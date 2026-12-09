"""Build January Clan Cup prizes using the existing Elite Card Studio layout."""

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
SPECS = (
    ("valhalla:NHL_TAMPA_BAY_77_HEDMAN", 87, "HEDMAN", "CLAN CUP · 1"),
    ("totw:NHL_NEW_JERSEY_BRATT_W06", 86, "BRATT", "CLAN CUP · 2–3"),
    ("staff:KHL_AVANGARD_22_POTURALSKI", 85, "POTURALSKI", "CLAN CUP · 4–10"),
)


def build_entries(catalog: dict) -> list[dict]:
    by_id = {card["id"]: card for card in catalog["cards"]}
    entries = []
    for source_id, ovr, photo, label in SPECS:
        source = by_id[source_id]
        slug = (
            f"{source['league']}_{source['club'].replace(' ', '_')}_"
            f"{source.get('number') or 0}_{source['last_name']}"
        )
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
            id=f"elite:{slug}_CLAN_2027",
            collection="elite",
            base_ovr=ovr,
            stats={key: max(40, min(99, source["stats"][key] + difference)) for key in STATS},
            has_photo=True,
            photo_key=photo,
            accent="#ff4fa3",
            images={"archive": "season_cards", "files": []},
            _label=label,
        )
        entries.append(card)
    return entries


def main() -> None:
    path = ROOT / "data/catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    entries = build_entries(catalog)
    labels = {card["id"]: card.pop("_label") for card in entries}
    catalog["cards"] = [
        card
        for card in catalog["cards"]
        if card["collection"] not in {"clan_silver", "clan_patch", "clan_rink"}
        and not card["id"].endswith("_CLAN_2027")
    ] + entries
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if "--catalog-only" in sys.argv:
        return
    jobs = []
    for card in entries:
        photo = ROOT / "data/special_photos" / f"{card['photo_key']}.png"
        if not photo.is_file():
            raise FileNotFoundError(photo)
        jobs.append(
            {
                "id": card["id"],
                "collection": "pink1",
                "firstName": card["first_name"],
                "lastName": card["last_name"],
                "league": card["league"],
                "position": card["position"],
                "number": card["number"],
                "club": card["club"].replace("_", " "),
                "ovr": card["base_ovr"],
                "stats": [card["stats"][key] for key in STATS],
                "accent": card["accent"],
                "role": labels[card["id"]],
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
